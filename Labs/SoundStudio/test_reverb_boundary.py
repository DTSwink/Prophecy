"""Dry-to-tail boundary checks, using synthetic audio in temporary folders."""
from dataclasses import replace
import numpy as np
import pytest
import soundfile as sf
from audio_engine import Settings,load_audio,render,RenderCache


@pytest.mark.parametrize('rate,channels',[(8000,1),(48000,1),(44100,2)])
@pytest.mark.parametrize('fade_ms',[0.,.5,20.,60.])
def test_reverb_dry_boundary_has_no_step_even_with_late_volume_fade(tmp_path,rate,channels,fade_ms):
    # A non-zero cut sample exposes the dry signal dropping abruptly to silence.
    # The Volume envelope ends at the end of the tail, too late to fix that cut.
    data=np.full((rate*2,channels),.6,np.float32)
    if channels==2:data[:,1]*=-.5
    path=tmp_path/'cut.wav';sf.write(path,data,rate,subtype='FLOAT')
    audio=load_audio(path)
    settings=Settings(end=1.,fade_out_ms=fade_ms,reverb=.2,room=.35,subtype='FLOAT',
                      volume_curve=((0,1),(.25,1),(.5,1),(.96,1),(1,0)))
    cache=RenderCache();out,out_rate,_=render(audio,settings,cache=cache)
    assert out_rate==rate and len(out)>rate
    boundary=out[rate-1:rate+1]
    assert np.max(np.abs(np.diff(boundary,axis=0)))<.002
    # Fade the dry cut, but keep the audible wet decay beyond it.
    assert np.max(np.abs(out[rate:rate+int(.05*rate)]))>.001
    assert np.array_equal(out,render(audio,settings,cache=cache)[0])
    # An established user fade should not change when the guard is introduced.
    safe=render(audio,replace(settings,fade_out_ms=max(20.,fade_ms)))[0]
    assert out.shape==safe.shape and np.array_equal(out,safe)


def test_no_reverb_remains_sample_exact(tmp_path):
    data=np.full((1000,1),.6,np.float32)
    path=tmp_path/'dry.wav';sf.write(path,data,48000,subtype='FLOAT')
    audio=load_audio(path)
    assert np.array_equal(render(audio,Settings())[0],audio.samples)


def test_end_burst_is_smoothed_across_a_window_not_just_last_sample(tmp_path,monkeypatch):
    import audio_engine
    rate=48000;t=np.arange(rate)/rate
    samples=.1*np.sin(2*np.pi*1000*t)
    samples[-240:]*=8  # Loud burst over the last 5ms, not a single-sample step.
    path=tmp_path/'end-burst.wav';sf.write(path,samples,rate,subtype='FLOAT')
    audio=load_audio(path);s=Settings(reverb=.11,fade_in_ms=20,subtype='FLOAT')
    fixed=render(audio,s)[0]
    monkeypatch.setattr(audio_engine,'REVERB_END_BLEND_MS',3.)
    previous=render(audio,s)[0]
    end=slice(rate-240,rate)
    assert np.linalg.norm(fixed[end])<np.linalg.norm(previous[end])*.2
    assert np.array_equal(fixed[:rate-960],previous[:rate-960])
    assert np.max(abs(fixed[rate:]))>.0001  # Retain the actual reverb decay.
