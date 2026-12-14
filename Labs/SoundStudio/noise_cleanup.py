"""Profiled broadband denoising and linked, look-ahead silence gating for SFX."""
import numpy as np


def block_levels(samples,rate):
    hop=max(1,round(rate*.01))
    starts=np.arange(0,len(samples),hop)
    power=np.square(samples,dtype=np.float64)
    levels=np.sqrt(np.max(np.add.reduceat(power,starts,axis=0)/
                          np.minimum(hop,len(samples)-starts)[:,None],axis=1))
    return levels,hop


def noise_profile(samples,rate):
    levels,hop=block_levels(samples,rate)
    width=min(len(levels),50)
    average=np.convolve(levels**2,np.ones(width)/width,mode='valid')
    # Pure digital silence cannot describe the spectrum of audible background hiss.
    valid=average>1e-14
    if not valid.any():return samples[:min(len(samples),rate//2)],False
    index=int(np.argmin(np.where(valid,average,np.inf)))
    profile=samples[index*hop:min(len(samples),(index+width)*hop)]
    floor=np.sqrt(average[index])
    contrast=20*np.log10(max(np.percentile(levels,90),1e-12)/max(floor,1e-12))
    return profile,bool(contrast>=10 and len(samples)>=rate*.2)


def silence_envelope(samples,rate,profile,*,gate_db=0.,diagnostics=None):
    levels,hop=block_levels(samples,rate)
    noise,_=block_levels(profile,rate)
    adjustment=10**(gate_db/20)
    threshold=max(float(np.percentile(noise,95))*1.5,1e-8)*adjustment
    # RMS alone dilutes very short impacts across the 10 ms block. Compare
    # linked sample peaks against the learned noise's block peaks as well.
    peaks=np.max(np.maximum.reduceat(np.abs(samples),np.arange(0,len(samples),hop),axis=0),axis=1)
    noise_peaks=np.max(np.maximum.reduceat(np.abs(profile),np.arange(0,len(profile),hop),axis=0),axis=1)
    peak_threshold=max(float(np.percentile(noise_peaks,99))*1.5,1e-8)*adjustment
    active=(levels>threshold)|(peaks>peak_threshold)
    bypassed=not np.any(active)
    if diagnostics is not None:
        diagnostics.update(peak_threshold=peak_threshold,bypassed=bypassed)
    # A manual reference can be too loud, contaminated, or indistinguishable
    # from the wanted sound. Keep spectral cleanup, never gate the whole clip.
    if bypassed:return np.ones(len(samples),np.float32),threshold
    # Expand around wanted events, then smooth only their edges. The gate is
    # fully open before an attack, holds through brief gaps, and has finite-zero
    # release so quiet intervals really reach digital silence at 100% strength.
    from scipy.ndimage import maximum_filter1d
    active=maximum_filter1d(active,size=11,origin=5,mode='constant')
    changes=np.diff(np.r_[False,active,False].astype(np.int8))
    gain=np.zeros(len(samples),np.float32)
    attack=max(1,round(rate*.015));release=max(1,round(rate*.080))
    for a,b in zip(np.flatnonzero(changes==1),np.flatnonzero(changes==-1)):
        a=a*hop;b=min(len(samples),b*hop)
        left=max(0,a-attack);right=min(len(samples),b+release)
        gain[a:b]=1
        if a>left:
            t=(np.arange(left,a,dtype=np.float32)-(a-attack))/attack
            gain[left:a]=np.maximum(gain[left:a],t*t*(3-2*t))
        t=1-np.arange(right-b,dtype=np.float32)/release
        gain[b:right]=np.maximum(gain[b:right],t*t*(3-2*t))
    return gain,threshold


def clean_noise(samples,rate,cancel=None,progress=lambda message:None,profile=None,gaps=True,gate_db=0.,cache=None,cache_key=None):
    from audio_engine import check_cancel,ffmpeg_filter
    check_cancel(cancel)
    if not np.any(samples):return samples.copy(),['Noise clean: silent source.']
    manual=profile is not None
    if not manual:
        profile,confident=noise_profile(samples,rate)
        if not confident:
            return samples.copy(),['Noise clean: no reliable quiet gap found. Select noise alone and click Learn noise.']
    if len(profile)<round(rate*.1):raise ValueError('Learn noise needs at least 0.1 seconds containing only background noise.')
    progress('Cleaning hiss from noise profile…')
    # Prepend the profile so the native FFT denoiser learns BEFORE the real clip.
    # Its 2-hop delay (25 ms) and flush padding are removed exactly afterwards.
    # RenderCache is bound to the source by the caller; changing the gate does
    # not require another FFT denoise pass over the full recording.
    spectral_key=('noise-spectrum-v1',cache_key)
    cached=cache.get(spectral_key) if cache is not None else None
    if cached is not None:output=cached[0]
    else:
        learn=min(len(profile),rate*3)
        prefix=np.concatenate((profile[:learn],np.zeros((round(rate*.05),samples.shape[1]),np.float32)))
        padded=np.concatenate((prefix,samples,np.zeros((round(rate*.1),samples.shape[1]),np.float32)))
        stop=max(.05,learn/rate-.025)
        floor=float(20*np.log10(max(np.sqrt(np.mean(profile.astype(np.float64)**2)),1e-12)))
        offset=len(prefix)+2*int(rate*.0125)
        filters=['asendcmd=0.0 afftdn sn start',f'asendcmd={stop:.9f} afftdn sn stop',
                 f'afftdn=nr=24:nf={np.clip(floor,-80,-20):.3f}:tn=0:gs=5:nl=min',
                 f'atrim=start_sample={offset}:end_sample={offset+len(samples)}','asetpts=PTS-STARTPTS']
        output,out_rate=ffmpeg_filter(padded,rate,filters,cancel)
        if out_rate!=rate or output.shape!=samples.shape or not np.isfinite(output).all():
            raise RuntimeError('Noise cleanup did not preserve the source timing.')
        if cache is not None:cache.put(spectral_key,output,())
    notes=[f'Profiled hiss reduction: 24 dB; {"selected" if manual else "automatic"} noise profile; no makeup gain.']
    if gaps:
        check_cancel(cancel);progress('Cleaning quiet gaps…')
        details={}
        envelope,threshold=silence_envelope(samples,rate,profile,gate_db=gate_db,diagnostics=details)
        output*=envelope[:,None]
        if details['bypassed']:
            notes.append('Noise clean: silence gate bypassed because no sound stood clearly above the learned noise. Hiss reduction remains active; use a quieter noise-only selection.')
        else:
            notes.append(f'Quiet gaps muted; linked RMS gate {20*np.log10(threshold):.1f} dBFS / peak gate {20*np.log10(details["peak_threshold"]):.1f} dBFS, 15 ms look-ahead / 100 ms hold / 80 ms release.')
    return np.ascontiguousarray(output),notes
