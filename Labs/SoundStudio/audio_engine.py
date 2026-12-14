"""Local, non-destructive WAV processing for Prophecy Sound Studio."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly, sosfilt
from scipy.fft import rfft, irfft, rfftfreq, next_fast_len
from pedalboard import Pedalboard, Reverb, Compressor, LowShelfFilter, HighShelfFilter, PeakFilter, time_stretch
from creative_audio import (trim_samples,validate_curve,volume_envelope,pitch_envelope,granular_synthesis)
from clean_audio import clean_source
from noise_cleanup import clean_noise
from beautify_audio import beautify

HERE = Path(__file__).resolve().parent
APP_ID = 'Prophecy.SoundStudio.Desktop.1'
DEFAULT_SOURCE = Path.home() / 'Documents' / 'Sounds'
DEFAULT_TARGET = Path.home() / 'Documents' / 'Sounds Mixed'
DATA_DIR = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'ProphecySoundStudio'
EQ_FREQUENCIES = (80, 250, 1000, 4000, 12000)
EQ_CUT = -61.0  # finite UI/recipe sentinel for zero linear gain (−infinity dB)
REVERB_END_BLEND_MS = 20.0  # Smooth the ending over an audible window, not just its final sample.


class RenderCache:
    """Worker-owned intermediate audio, bounded to 128 MiB per studio."""
    def __init__(self, max_bytes=128*1024*1024):
        self.max_bytes = max_bytes
        self.audio = None
        self.entries = OrderedDict()
        self.bytes = 0

    def bind(self,audio):
        if self.audio is not audio:
            self.audio = audio
            self.entries.clear()
            self.bytes = 0

    def get(self,key):
        value = self.entries.get(key)
        if value is None:
            return None
        self.entries.move_to_end(key)
        return value[0].copy(),list(value[1])

    def put(self,key,samples,notes):
        if samples.nbytes > self.max_bytes:
            return
        previous = self.entries.pop(key,None)
        if previous is not None:
            self.bytes -= previous[0].nbytes
        while self.entries and self.bytes+samples.nbytes > self.max_bytes:
            _,value = self.entries.popitem(last=False)
            self.bytes -= value[0].nbytes
        self.entries[key] = samples.copy(),tuple(notes)
        self.bytes += samples.nbytes


def peaking_sos(frequency,gain,q,rate):
    """Normalized RBJ bell / full-cut coefficients shared with the graph."""
    w = 2*np.pi*min(frequency,rate*.45)/rate
    a = 10**((EQ_CUT+.1 if gain <= EQ_CUT else gain)/40)
    alpha = np.sin(w)/(2*q)
    # CUT places zeros at the band centre, keeping the deepest finite bell's
    # poles/width so the last slider step does not jump to a narrower notch.
    numerator_alpha = 0. if gain <= EQ_CUT else alpha*a
    coefficients = np.array([1+numerator_alpha,-2*np.cos(w),1-numerator_alpha,
                             1+alpha/a,-2*np.cos(w),1-alpha/a],dtype=np.float64)
    return coefficients/coefficients[3]


def apply_tone_eq(samples,rate,settings):
    sections = []
    if settings.highpass:
        # FFmpeg's previous default width is exactly Q=0.707, not sqrt(0.5).
        w = 2*np.pi*settings.highpass/rate
        cosine = np.cos(w)
        alpha = np.sin(w)/(2*.707)
        highpass = np.array([(1+cosine)/2,-1-cosine,(1+cosine)/2,
                             1+alpha,-2*cosine,1-alpha])
        sections.append(highpass/highpass[3])
    for f,g,q in zip(settings.eq_frequencies[1:4],settings.eq[1:4],settings.eq_q[1:4]):
        if g:
            sections.append(peaking_sos(f,g,q,rate))
    if not sections:
        return samples
    return sosfilt(np.asarray(sections),samples,axis=0).astype(np.float32)


def apply_compression(samples,rate,amount):
    """One-knob downward compression with linked stereo and exact off bypass."""
    if not amount:
        return samples
    detector = np.max(np.abs(samples),axis=1)
    peak = float(np.max(detector,initial=0))
    if peak == 0:
        return samples
    # Normalize only the detector: the threshold follows the clip's level, so
    # quiet assets respond too. The audio never receives automatic makeup gain.
    detector /= peak
    compressor = Compressor(threshold_db=-30*amount,ratio=1+7*amount,
                            attack_ms=10,release_ms=120)
    compressed = compressor(detector,rate)
    gain = np.divide(compressed,detector,out=np.ones_like(detector),where=detector>0)
    np.clip(gain,0,1,out=gain)
    return samples*gain[:,None]


def edge_eq_response(settings, rate, frequencies):
    """Outer handles hold their gain all the way to DC / Nyquist.

    Transition toward the centre only, with a smooth log-frequency shoulder.
    This exact response is shared by processing and the displayed EQ curve.
    """
    response = np.ones_like(frequencies, dtype=np.float64)
    for index in (0, 4):
        gain = settings.eq[index]
        if gain == 0:
            continue
        frequency = min(settings.eq_frequencies[index], rate*.45)
        width = np.clip(.85/settings.eq_q[index], .25, 2.)
        distance = np.log2(np.maximum(frequencies, 1e-20)/frequency)
        if index == 4:
            distance = -distance
        t = np.clip(distance/width, 0, 1)
        # Quintic smoothstep: no overshoot, with flat first/second derivatives.
        shoulder = t*t*t*(t*(6*t-15)+10)
        floor = 0. if gain <= EQ_CUT else 10**(gain/20)
        response *= floor + (1-floor)*shoulder
    return response


def apply_edge_eq(samples, rate, settings, cancel=None):
    if settings.eq[0] == 0 and settings.eq[4] == 0:
        return samples
    # Silence padding prevents treating the clip end/start as a joined loop.
    # Process channels independently to bound memory; preserve sample alignment.
    padding = 2*rate
    size = next_fast_len(len(samples)+2*padding, real=True)
    response = edge_eq_response(settings,rate,rfftfreq(size,1/rate)).astype(np.float32)
    output = np.empty_like(samples)
    for channel in range(samples.shape[1]):
        check_cancel(cancel)
        padded = np.zeros(size,dtype=np.float32)
        padded[padding:padding+len(samples)] = samples[:,channel]
        spectrum = rfft(padded,workers=1,overwrite_x=True)
        spectrum *= response
        filtered = irfft(spectrum,n=size,workers=1,overwrite_x=True)
        output[:,channel] = filtered[padding:padding+len(samples)]
    return output


class Cancelled(Exception):
    pass


def check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise Cancelled('Cancelled. No source files were changed.')


def file_hash(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


@dataclass(frozen=True)
class Settings:
    start: float = 0.0
    end: float | None = None  # None means full source; zero is an actual wrap endpoint
    fade_in_ms: float = 0.0
    fade_out_ms: float = 0.0
    pitch: float = 0.0
    speed: float = 1.0
    eq: tuple = (0.0, 0.0, 0.0, 0.0, 0.0)
    eq_frequencies: tuple = EQ_FREQUENCIES
    eq_q: tuple = (.85, .85, .85, .85, .85)
    highpass: float = 0.0
    reverb: float = 0.0
    room: float = 0.35
    polish: float = 0.0
    compression: float = 0.0
    beautify: float = 0.0
    clean: bool = False
    clean_amount: float = 1.0
    clean_mode: str = 'hiss'
    clean_profile: tuple | None = None
    clean_gate_db: float = 0.0
    volume_curve: tuple = ((0.,1.),(.25,1.),(.5,1.),(.75,1.),(1.,1.))
    pitch_curve: tuple = ((0.,0.),(.25,0.),(.5,0.),(.75,0.),(1.,0.))
    volume_bend: tuple = (0.,0.,0.,0.,0.)
    pitch_bend: tuple = (0.,0.,0.,0.,0.)
    granular: bool = False
    grain_ms: float = 80.0
    grain_density: float = 4.0
    grain_position: float = 0.0
    grain_scatter: float = .25
    grain_pitch: float = 0.0
    grain_width: float = 0.0
    grain_reverse: float = 0.0
    grain_length: float = 1.0
    grain_freeze: bool = False
    grain_seed: int = 1
    denoise: float = 0.0
    noise_floor: float = -60.0
    gain_db: float = 0.0
    normalize: bool = False
    normalize_db: float = -3.0
    protect: bool = False
    auto_protect: bool = False  # Studio output safety; leave sub-full-scale material alone.
    sample_rate: int = 0  # zero means source rate
    subtype: str = 'SOURCE'
    channels: str = 'Keep source'
    reverse: bool = False
    formants: bool = False


@dataclass
class Audio:
    path: Path
    samples: np.ndarray  # frames, channels; float32
    rate: int
    subtype: str
    sha256: str
    sources: tuple = ()
    assembly: dict | None = None

    @property
    def duration(self):
        return len(self.samples) / self.rate


def load_audio(path, cancel=None):
    path = Path(path).resolve()
    if path.suffix.lower() != '.wav':
        raise ValueError('Choose a .wav file.')
    before = path.stat()
    info = sf.info(path)
    if info.channels not in (1, 2):
        raise ValueError('This studio supports mono and stereo WAVs. Split surround files into stems first.')
    if info.frames < 1:
        raise ValueError('This WAV contains no audio samples.')
    if info.samplerate < 8000 or info.samplerate > 192000:
        raise ValueError('Supported source sample rates are 8–192 kHz.')
    if info.frames * info.channels * 4 > 256 * 1024 * 1024:
        raise ValueError('This file exceeds the studio’s 256 MB decoded-audio limit. Split it into smaller clips.')
    check_cancel(cancel)
    samples, rate = sf.read(path, dtype='float32', always_2d=True)
    if not np.isfinite(samples).all():
        raise ValueError('The WAV contains invalid floating-point samples (NaN or infinity).')
    digest = file_hash(path)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('The source changed while loading. Please select it again.')
    check_cancel(cancel)
    return Audio(path, samples, rate, info.subtype, digest)


def ffmpeg_path():
    config = HERE / 'runtime.json'
    if config.exists():
        candidate = json.loads(config.read_text(encoding='utf-8')).get('ffmpeg')
        if candidate and Path(candidate).is_file():
            return candidate
    candidate = shutil.which('ffmpeg')
    if not candidate:
        raise RuntimeError('FFmpeg is missing. Run install.ps1 to repair the local installation.')
    return candidate


def ffmpeg_filter(samples, rate, filters, cancel=None, output_rate=None):
    check_cancel(cancel)
    with tempfile.TemporaryDirectory(prefix='prophecy-sound-') as work:
        src, dst = Path(work) / 'input.wav', Path(work) / 'output.wav'
        sf.write(src, samples, rate, subtype='FLOAT')
        command = [ffmpeg_path(), '-hide_banner', '-loglevel', 'error', '-nostdin',
                   '-i', str(src), '-vn', '-af', ','.join(filters), '-c:a', 'pcm_f32le']
        if output_rate:
            command += ['-ar', str(output_rate)]
        command += ['-y', str(dst)]
        with open(Path(work) / 'error.txt', 'w+b') as errors:
            process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=errors,
                                       cwd=work,
                                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            started = time.monotonic()
            try:
                while process.poll() is None:
                    check_cancel(cancel)
                    if time.monotonic() - started > 600:
                        raise RuntimeError('Processing exceeded ten minutes. Try a shorter clip.')
                    time.sleep(0.05)
            except BaseException:
                process.kill()
                process.wait()
                raise
            if process.returncode:
                errors.seek(0)
                raise RuntimeError('Audio processing failed:\n' + errors.read().decode('utf-8', 'replace')[-3000:])
        result, result_rate = sf.read(dst, dtype='float32', always_2d=True)
    check_cancel(cancel)
    return result, result_rate


def db(value):
    return 20 * math.log10(max(float(value), 1e-12))


def true_peak(samples):
    """4x polyphase estimate, chunked with overlap to bound working memory."""
    peak = float(np.max(np.abs(samples), initial=0))
    block = 131072
    for start in range(0, len(samples), block):
        a, b = max(0, start - 64), min(len(samples), start + block + 64)
        high = resample_poly(samples[a:b], 4, 1, axis=0)
        valid = high[(start-a)*4:(min(len(samples), start+block)-a)*4]
        peak = max(peak, float(np.max(np.abs(valid), initial=0)))
    return peak


def statistics(samples, rate):
    rms = math.sqrt(float(np.mean(np.square(samples, dtype=np.float64))))
    return {'duration': len(samples) / rate, 'frames': len(samples),
            'sample_rate': rate, 'channels': samples.shape[1],
            'peak_dbfs': db(np.max(np.abs(samples), initial=0)), 'rms_dbfs': db(rms),
            'estimated_true_peak_dbtp': db(true_peak(samples))}


def validate(settings, audio):
    s = settings
    scalars = [s.start, audio.duration if s.end is None else s.end, s.fade_in_ms, s.fade_out_ms, s.pitch, s.speed, *s.eq, *s.eq_frequencies, *s.eq_q,
               s.highpass, s.reverb, s.room, s.polish, s.compression, s.beautify, s.clean_amount, s.denoise, s.noise_floor, s.gain_db, s.normalize_db]
    if not all(math.isfinite(float(x)) for x in scalars):
        raise ValueError('All audio controls must be finite numbers.')
    if not (0<=s.start<=audio.duration+1e-6 and (s.end is None or 0<=s.end<=audio.duration+1e-6)):
        raise ValueError('Trim handles must stay inside the source.')
    validate_curve(s.volume_curve,0,2)
    validate_curve(s.pitch_curve,-24,24)
    for bend in (s.volume_bend,s.pitch_bend):
        if len(bend)!=5 or any(not math.isfinite(v) or not -4<=v<=4 for v in bend):
            raise ValueError('Envelope curvature must be between -4 and 4.')
    grain_ranges=((s.grain_ms,10,250),(s.grain_density,1,12),(s.grain_position,0,1),
                  (s.grain_scatter,0,1),(s.grain_pitch,0,12),(s.grain_width,0,1),
                  (s.grain_reverse,0,1),(s.grain_length,.25,4))
    if any(not math.isfinite(x) or not low<=x<=high for x,low,high in grain_ranges):
        raise ValueError('Invalid granular settings.')
    if not isinstance(s.grain_seed,int) or not 0<=s.grain_seed<2**31:
        raise ValueError('Invalid grain seed.')
    if not (-12 <= s.pitch <= 12 and .5 <= s.speed <= 2):
        raise ValueError('Pitch must be within ±12 semitones; speed within 50–200%.')
    if len(s.eq) != 5 or any(not EQ_CUT <= x <= 12 for x in s.eq):
        raise ValueError('All EQ bands allow CUT through +12 dB.')
    if len(s.eq_frequencies) != 5 or any(not 20 <= x <= 20000 for x in s.eq_frequencies):
        raise ValueError('EQ frequencies must be between 20 Hz and 20 kHz.')
    if len(s.eq_q) != 5 or any(not .2 <= x <= 8 for x in s.eq_q):
        raise ValueError('EQ width Q must be between 0.2 and 8.')
    if not (0 <= s.reverb <= .5 and 0 <= s.room <= 1 and 0 <= s.polish <= 1):
        raise ValueError('Invalid reverb or polish amount.')
    if not 0 <= s.compression <= 1:
        raise ValueError('Compression must be between 0 and 100%.')
    if not 0 <= s.beautify <= 1:
        raise ValueError('Beautify must be between 0 and 100%.')
    if not 0 <= s.clean_amount <= 1:
        raise ValueError('Clean amount must be between 0 and 100%.')
    if not math.isfinite(s.clean_gate_db) or not -24<=s.clean_gate_db<=24:
        raise ValueError('Clean gate threshold adjustment must be between -24 and +24 dB.')
    if s.clean_mode not in ('hiss','spectral','voice'):
        raise ValueError('Unknown Clean mode.')
    if s.clean_profile is not None and (len(s.clean_profile)!=2 or
            any(not math.isfinite(v) or not 0<=v<=audio.duration+1e-6 for v in s.clean_profile)):
        raise ValueError('Noise profile bounds must stay inside the source.')
    if not (0 <= s.denoise <= 12 and -80 <= s.noise_floor <= -20):
        raise ValueError('Invalid noise reduction setting.')
    if not (0 <= s.fade_in_ms <= 10000 and 0 <= s.fade_out_ms <= 10000 and 0 <= s.highpass <= 500):
        raise ValueError('Invalid fade or high-pass setting.')
    if not (-24 <= s.gain_db <= 18 and -24 <= s.normalize_db <= -1):
        raise ValueError('Invalid output level setting.')
    if s.sample_rate not in (0, 44100, 48000, 96000):
        raise ValueError('Unsupported export sample rate.')
    if s.subtype not in ('SOURCE', 'PCM_16', 'PCM_24', 'FLOAT') or s.channels not in ('Keep source', 'Mono', 'Stereo'):
        raise ValueError('Unsupported WAV format or channel mode.')


def render(audio, settings, cancel=None, progress=lambda text: None, allow_clipping_preview=False, cache=None):
    validate(settings, audio)
    s = settings
    check_cancel(cancel)
    progress('Trimming and preparing audio…')
    prefix_key = ('prepared-clean-v5',s.start,s.end,s.reverse,s.channels,s.pitch,s.speed,s.formants,s.denoise,s.noise_floor,
                  s.clean,s.clean_amount if s.clean else 0,s.clean_mode,tuple(s.clean_profile) if s.clean_profile is not None else None,
                  s.clean_gate_db,
                  s.granular,s.grain_ms,s.grain_density,s.grain_position,s.grain_scatter,s.grain_pitch,
                  s.grain_width,s.grain_reverse,s.grain_length,s.grain_freeze,s.grain_seed)
    wet_key = ('wet-reverb-edge-v3',prefix_key,s.highpass,tuple(s.eq),tuple(s.eq_frequencies),tuple(s.eq_q),
               s.polish,s.fade_in_ms,s.fade_out_ms,s.reverb,s.room)
    if cache is not None:
        cache.bind(audio)
    cached_wet = cache.get(wet_key) if cache is not None else None
    rate = audio.rate
    if cached_wet is not None:
        x,notes = cached_wet
    else:
        cached_prepared = cache.get(prefix_key) if cache is not None else None
        if cached_prepared is not None:
            x,notes = cached_prepared
        else:
            x = trim_samples(audio,s)
            rate = audio.rate
            notes = []
            if s.clean and s.clean_amount:
                profile_key=tuple(s.clean_profile) if s.clean_profile is not None else None
                clean_key=('clean-v5',s.clean_mode,profile_key,s.clean_gate_db if s.clean_mode=='hiss' else 0)
                cleaned=cache.get(clean_key) if cache is not None else None
                if cleaned is None:
                    if s.clean_mode=='voice':
                        progress('Cleaning with Clear strong…')
                        cleaned=clean_source(audio.samples,audio.rate,cancel,progress=progress)
                    else:
                        profile=trim_samples(audio,Settings(start=s.clean_profile[0],end=s.clean_profile[1])) if s.clean_profile is not None else None
                        cleaned=clean_noise(audio.samples,audio.rate,cancel,progress,profile=profile,gaps=s.clean_mode=='hiss',
                                            gate_db=s.clean_gate_db,cache=cache,cache_key=profile_key)
                    if cache is not None:cache.put(clean_key,*cleaned)
                wet=trim_samples(replace(audio,samples=cleaned[0]),s)
                x=wet if s.clean_amount==1 else x+np.float32(s.clean_amount)*(wet-x)
                notes.extend(cleaned[1]);notes.append(f'Clean blend: {s.clean_amount*100:g}%.')
            if s.reverse:
                x = x[::-1].copy()
            if s.channels == 'Mono' and x.shape[1] == 2:
                x = np.mean(x, axis=1, keepdims=True)
                notes.append('Stereo averaged to mono; check phase cancellation by ear.')
            elif s.channels == 'Stereo' and x.shape[1] == 1:
                x = np.repeat(x, 2, axis=1)
            if s.granular:
                progress('Building the grain cloud…')
                x=granular_synthesis(x,rate,s,cancel)
                notes.append(f'Granular: {s.grain_ms:g} ms Hann grains, {s.grain_density:g}× density, seed {s.grain_seed}.')
            filters = []
            if s.pitch or s.speed != 1:
                progress('Changing pitch / speed with offline Rubber Band R3…')
                # Two-pass offline processing retains the complete clip and exact intended duration.
                x = time_stretch(np.ascontiguousarray(x.T), rate, stretch_factor=s.speed,
                                 pitch_shift_in_semitones=s.pitch, high_quality=True,
                                 preserve_formants=s.formants).T.copy()
                check_cancel(cancel)
            if s.denoise:
                # afftdn's 3-hop overlap-add window delays audio by 2 hops and does not
                # flush its own tail. Feed silence, then compensate in samples (not ms).
                # This is essential for clicks/impacts and clips shorter than 25 ms.
                hop = rate // 80
                filters += [f'apad=pad_len={3*hop}',
                            f'afftdn=nr={s.denoise}:nf={s.noise_floor}:tn=0:gs=5:nl=min',
                            f'atrim=start_sample={2*hop}:end_sample={2*hop+len(x)}', 'asetpts=PTS-STARTPTS']
                notes.append('Noise reduction is optional; compare transients and quiet tails with the original.')
            if filters:
                x, rate = ffmpeg_filter(x, rate, filters, cancel)
            if cache is not None:
                cache.put(prefix_key,x,notes)
        check_cancel(cancel)
        x = apply_tone_eq(x, rate, s)
        x = apply_edge_eq(x, rate, s, cancel)
        if not len(x):
            raise ValueError('This combination produced no audio. Use a longer trim.')
        if s.polish:
            progress('Applying gentle polish…')
            amount = s.polish
            board = Pedalboard([
                LowShelfFilter(cutoff_frequency_hz=140, gain_db=-.7*amount),
                PeakFilter(cutoff_frequency_hz=320, gain_db=-1.5*amount, q=.8),
                HighShelfFilter(cutoff_frequency_hz=min(6500, rate*.35), gain_db=1.5*amount),
                Compressor(threshold_db=-18, ratio=1+.8*amount, attack_ms=25, release_ms=140),
            ])
            x = board(np.ascontiguousarray(x.T), rate).T.copy()
            notes.append('Polish: gentle low-mid cut, air shelf and slow-attack compression; no AI or automatic loudness boost.')
        check_cancel(cancel)
        # Times are in output milliseconds, independent of speed. Overlap is allowed.
        # Appending silence for reverb exposes a non-zero dry cut as a step,
        # even if the Volume envelope fades the much later end of the wet tail.
        # Smooth that cut before feeding the reverb; retain longer user fades.
        fade_out_ms=max(s.fade_out_ms,REVERB_END_BLEND_MS) if s.reverb else s.fade_out_ms
        for fade_ms, at_end in ((s.fade_in_ms, False), (fade_out_ms, True)):
            n = min(len(x), round(fade_ms * rate / 1000))
            if n:
                ramp = np.sin(np.linspace(0, math.pi/2, n, dtype=np.float32)) ** 2
                if at_end:
                    x[-n:] *= ramp[::-1, None]
                else:
                    x[:n] *= ramp[:, None]
        if s.reverb:
            progress('Rendering reverb and its tail…')
            if s.fade_out_ms<REVERB_END_BLEND_MS:
                notes.append('Reverb: 20 ms dry-end blend smooths the transition into the tail.')
            # Freeverb is offline, stereo-linked; append silence to flush internal delay lines.
            tail = int(rate * (2 + 8*s.room))
            padded = np.pad(x, ((0, tail), (0, 0)))
            board = Pedalboard([Reverb(room_size=.15+.7*s.room, damping=.55, wet_level=s.reverb,
                                      dry_level=1-s.reverb, width=1, freeze_mode=0)])
            x = board(np.ascontiguousarray(padded.T), rate).T.copy()
            active = np.flatnonzero(np.max(np.abs(x), axis=1) > 1e-5)
            end = min(len(x), max(len(padded)-tail, (int(active[-1])+int(.04*rate)) if len(active) else 0))
            x = x[:end]
            n = min(len(x), max(2, round(.01*rate)))
            x[-n:] *= np.linspace(1, 0, n, dtype=np.float32)[:, None]
            notes.append('Reverb tail retained after the trimmed clip; fades shape the dry clip before reverb.')
        if cache is not None:
            cache.put(wet_key,x,notes)
    check_cancel(cancel)
    if any(point[1]!=0 for point in s.pitch_curve):
        key=('pitch-envelope',wet_key,tuple(tuple(p) for p in s.pitch_curve),tuple(s.pitch_bend),s.formants)
        automated=cache.get(key) if cache is not None else None
        if automated is not None:x,notes=automated
        else:
            progress('Rendering the pitch envelope…')
            x=pitch_envelope(x,rate,s.pitch_curve,s.formants,cancel,bend=s.pitch_bend)
            notes.append('Pitch envelope: continuous linked-channel Rubber Band R3, fixed duration.')
            if cache is not None:cache.put(key,x,notes)
    # Outside the wet cache: compression drags reuse pitch, EQ, polish and reverb.
    if s.compression:
        progress('Applying compression…')
        x = apply_compression(x,rate,s.compression)
        notes.append(f'Compression {s.compression:.0%}: linked channels, '
                     f'{1+7*s.compression:.2f}:1 ratio, threshold {30*s.compression:.1f} dB below clip peak, '
                     '10 ms attack / 120 ms release; no makeup gain.')
    check_cancel(cancel)
    if s.beautify:
        key=('beautify-v1',wet_key,tuple(tuple(p) for p in s.pitch_curve),tuple(s.pitch_bend),s.formants,s.compression)
        polished=cache.get(key) if cache is not None else None
        if polished is None:
            progress('Applying local Beautify…')
            polished=beautify(x,rate,cancel)
            if cache is not None:cache.put(key,*polished)
        x=x+np.float32(s.beautify)*(polished[0]-x)
        notes.extend(polished[1]);notes.append(f'Beautify blend: {s.beautify:.0%}.')
    x=volume_envelope(x,s.volume_curve,s.volume_bend)
    x *= np.float32(10 ** (s.gain_db / 20))
    final_rate = s.sample_rate or rate
    if final_rate != rate:
        progress('Resampling with high-precision SoX…')
        x, rate = ffmpeg_filter(x, rate, [f'aresample={final_rate}:resampler=soxr:precision=28'], cancel, final_rate)
    if not np.isfinite(x).all():
        raise ValueError('Processing produced invalid samples. No output was saved.')
    peak = float(np.max(np.abs(x), initial=0))
    if s.normalize and peak > 1e-10:
        change = min(10 ** (s.normalize_db / 20) / peak, 10 ** (24/20))
        x *= np.float32(change)
        notes.append(f'Peak normalization applied {db(change):+.2f} dB (boost capped at +24 dB).')
    check_cancel(cancel)
    progress('Checking peaks and preparing WAV…')
    reduction = 0.0
    if s.protect or s.auto_protect:
        peak = true_peak(x)
        # 0.05 dB margin for dither/quantization and estimator rounding.
        ceiling = 10 ** (-1.05/20)
        if peak > ceiling and (s.protect or peak >= 1):
            reduction = db(ceiling / peak)
            x *= np.float32(ceiling / peak)
            notes.append(f'Peak protection applied {reduction:.2f} dB globally to preserve dynamics.')
    export_blocked = None
    subtype = output_subtype(audio, s)
    unchanged = rate == audio.rate and subtype == audio.subtype and np.array_equal(x, trim_samples(audio,s))
    if subtype.startswith('PCM_') and not unchanged:
        bits = {'PCM_U8':8, 'PCM_16':16, 'PCM_24':24, 'PCM_32':32}[subtype]
        scale = 2 ** (bits-1)
        if np.max(np.abs(x), initial=0) >= 1:
            export_blocked = 'The integer WAV would clip. Enable peak protection or reduce gain.'
            if not allow_clipping_preview:
                raise ValueError(export_blocked)
        else:
            # Reproducible TPDF dither: preview and export have exactly the same samples.
            rng = np.random.default_rng(0x50524F50)
            silent=np.all(x==0,axis=1) if s.clean and s.clean_mode=='hiss' and s.clean_amount==1 else None
            out = x.astype(np.float64)
            out += (rng.random(x.shape) - rng.random(x.shape)) / scale
            out = np.rint(out * scale)
            x = (np.clip(out, -scale, scale-1) / scale).astype(np.float32)
            if silent is not None:x[silent]=0  # Do not refill deliberately muted gaps with dither.
    metrics = statistics(x, rate)
    metrics['protection_gain_db'] = reduction
    metrics['automatic_protection'] = bool(reduction and s.auto_protect and not s.protect)
    metrics['notes'] = notes
    metrics['export_blocked'] = export_blocked
    check_cancel(cancel)
    return x, rate, metrics


def output_subtype(audio, settings):
    if settings.subtype != 'SOURCE':
        return settings.subtype
    return audio.subtype if audio.subtype in ('PCM_U8','PCM_16','PCM_24','PCM_32','FLOAT','DOUBLE') else 'FLOAT'


def output_stem(name):
    name = str(name).strip()
    if name.lower().endswith('.wav'):
        name = name[:-4]
    name = name.rstrip(' .')
    if not name or len(name) > 150 or re.search(r'[<>:"/\\|?*\x00-\x1f]', name):
        raise ValueError('Use a filename of 1–150 characters without / \\ : * ? " < > |.')
    if name.split('.')[0].upper() in {'CON', 'PRN', 'AUX', 'NUL', *[f'{p}{n}' for p in ('COM', 'LPT') for n in range(1, 10)]}:
        raise ValueError('That filename is reserved by Windows. Choose another name.')
    return name


def generation_stem(name):
    stem=output_stem(name)
    return stem if re.search(r'[0-9]+$',stem) else output_stem(stem+' 1')


def save_render(audio, settings, result, target, name, cancel=None, source_versions=None):
    """Unique filenames, atomic WAV publication, and a recipe beside each output."""
    stem = output_stem(name)
    numbered = re.fullmatch(r'(.*?)([0-9]+)',stem)
    target = Path(target).resolve()
    if not target.is_dir():
        raise ValueError('The target folder is unavailable. Choose an existing folder.')
    check_cancel(cancel)
    sources=audio.sources or ((str(audio.path),audio.sha256),)
    for path,digest in sources:
        expected=(source_versions or {}).get(str(Path(path).resolve()),digest)
        if not Path(path).exists() or file_hash(path)!=expected:
            raise ValueError('The source file changed or moved after loading. Select it again before generating.')
    x, rate, metrics = result
    if metrics.get('export_blocked'):
        raise ValueError(metrics['export_blocked'])
    temp = target / ('.soundstudio-' + uuid.uuid4().hex + '.tmp')
    destination = None
    try:
        sf.write(temp, x, rate, subtype=output_subtype(audio, settings), format='WAV')
        check_cancel(cancel)
        for number in range(1, 100000):
            check_cancel(cancel)
            if number==1:
                candidate_stem=stem
            elif numbered:
                prefix,digits=numbered.groups()
                value=str(int(digits)+number-1)
                candidate_stem=prefix+(value.zfill(len(digits)) if digits.startswith('0') else value)
            else:
                candidate_stem=stem+f'_{number:03d}'
            candidate = target / (candidate_stem + '.wav')
            recipe_path = candidate.with_suffix('.recipe.json')
            if candidate.exists() or recipe_path.exists() or candidate == audio.path:
                continue
            try:
                # Windows rename refuses to overwrite an existing file.
                if os.name == 'nt':
                    os.rename(temp, candidate)
                else:
                    os.link(temp, candidate)
                    temp.unlink()
                destination = candidate
                break
            except FileExistsError:
                continue
        if destination is None:
            raise RuntimeError('Too many files with this name. Choose another name.')
        recipe = {'studio_version': 2, 'created_utc': datetime.now(timezone.utc).isoformat(),
                  'source': str(audio.path), 'source_sha256': audio.sha256,
                  'source_sample_rate': audio.rate, 'source_subtype': audio.subtype,
                  'settings': asdict(settings), 'output': destination.name,
                  'output_sha256': file_hash(destination), 'metrics': metrics}
        if audio.assembly:
            recipe['assembly']=audio.assembly
            recipe['sources']=list(sources)
        try:
            atomic_json(destination.with_suffix('.recipe.json'), recipe)
        except Exception:
            destination.unlink(missing_ok=True)
            raise
        return destination
    finally:
        temp.unlink(missing_ok=True)
