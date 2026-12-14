"""Conservative local SFX finishing; no model, plugin license or audio upload."""
import numpy as np
from scipy.signal import stft,istft,resample_poly,lfilter
from scipy.ndimage import uniform_filter1d
from pedalboard import Compressor


def smooth_power(samples,rate,milliseconds):
    power=np.max(np.square(samples,dtype=np.float64),axis=1)
    pole=np.exp(-1/(rate*milliseconds*.001))
    return lfilter([1-pole],[1,-pole],power)


def smooth_resonances(samples,rate,cancel=None):
    """Phase-preserving, shared spectral mask; bounded blocks with matching grids."""
    from audio_engine import check_cancel
    size=2**int(np.clip(round(np.log2(rate*.043)),8,13));hop=size//4
    block=hop*128;margin=size*2
    frequencies=np.fft.rfftfreq(size,1/rate)
    focus=np.clip((frequencies-1000)/1000,0,1)*np.clip((16000-frequencies)/4000,0,1)
    width=max(3,round(500*size/rate)|1)
    output=np.empty_like(samples)
    for start in range(0,len(samples),block):
        check_cancel(cancel)
        end=min(len(samples),start+block);a=max(0,start-margin);b=min(len(samples),end+margin)
        part=samples[a:b]
        part=np.pad(part,((0,max(0,size-len(part))),(0,0)))
        _,_,spectrum=stft(part.T,fs=rate,nperseg=size,noverlap=size-hop,boundary='zeros',padded=True)
        magnitude=np.max(abs(spectrum),axis=0)
        db=20*np.log10(np.maximum(magnitude,1e-12))
        surrounding=uniform_filter1d(db,width,axis=0,mode='nearest')
        # Narrow tonal recordings (whistles, sustained notes) must not be
        # mistaken for broadband recordings with unwanted ringing.
        power=magnitude**2
        concentration=np.max(power,axis=0)/(np.sum(power,axis=0)+1e-24)
        broadband=np.clip((.45-concentration)/.3,0,1)
        excess=np.maximum(0,db-surrounding-8)
        cut=np.minimum(excess*.25,3)*focus[:,None]*broadband[None,:]
        cut=uniform_filter1d(cut,5,axis=1,mode='nearest')
        spectrum*=10**(-cut[None,:,:]/20)
        _,reconstructed=istft(spectrum,fs=rate,nperseg=size,noverlap=size-hop,boundary=True)
        output[start:end]=reconstructed.T[start-a:end-a]
    return output


def warm_saturation(samples,rate,cancel=None):
    """8x oversampled harmonic residual, blended into the untouched signal."""
    from audio_engine import check_cancel
    peak=float(np.max(abs(samples),initial=0))
    if peak<1e-12:return samples.copy()
    output=np.empty_like(samples);block=65536;margin=64
    for start in range(0,len(samples),block):
        check_cancel(cancel)
        end=min(len(samples),start+block);a=max(0,start-margin);b=min(len(samples),end+margin)
        up=resample_poly(samples[a:b]/peak,8,1,axis=0)
        linked=np.max(abs(up),axis=1,keepdims=True)
        shape=np.divide(np.tanh(linked*1.6),linked*1.6,
                        out=np.ones_like(linked),where=linked>1e-12)
        residual=up*(shape-1)
        residual=resample_poly(residual,1,8,axis=0)
        output[start:end]=samples[start:end]+np.float32(.18*peak)*residual[start-a:end-a]
    return output


def active_rms(samples,active):
    # Avoid copying all active samples in a potentially large source.
    energy=np.mean(np.square(samples,dtype=np.float64),axis=1)
    return np.sqrt(np.sum(energy,where=active)/max(1,np.count_nonzero(active)))


def beautify(samples,rate,cancel=None):
    """Full-strength target. The UI blends this cached target at 0–100%."""
    from audio_engine import check_cancel
    check_cancel(cancel)
    peak=float(np.max(abs(samples),initial=0))
    if peak<1e-12:return samples.copy(),['Beautify: silent source unchanged.']
    wet=smooth_resonances(samples,rate,cancel)
    wet=warm_saturation(wet,rate,cancel)
    check_cancel(cancel)
    detector=np.max(abs(wet),axis=1);reference=max(float(detector.max()),1e-12)
    detector=detector/reference
    compressed=Compressor(threshold_db=-12,ratio=1.6,attack_ms=18,release_ms=120)(detector,rate)
    gain=np.divide(compressed,detector,out=np.ones_like(detector),where=detector>1e-12)
    # 35% parallel compression; at most 4dB reduction in the wet branch.
    wet*= (.65+.35*np.clip(gain,10**(-4/20),1))[:,None]
    fast=smooth_power(samples,rate,4);slow=smooth_power(samples,rate,40)
    attack_db=np.clip(10*np.log10((fast+1e-24)/(slow+1e-24))*.10,0,.75)
    wet*=np.power(10.,attack_db/20).astype(np.float32)[:,None]
    # Never put noise or filter ringing into deliberately silent source frames.
    silence=np.all(samples==0,axis=1);wet[silence]=0
    active=slow>max(float(slow.max())*10**(-45/10),1e-24)
    dry_rms=active_rms(samples,active);wet_rms=active_rms(wet,active)
    match=np.clip(dry_rms/max(wet_rms,1e-24),10**(-3/20),10**(3/20))
    # Preserve headroom even on isolated impulses. Existing export protection
    # remains responsible for the final true-peak ceiling.
    match=min(match,peak*10**(2/20)/max(float(np.max(abs(wet))),1e-24))
    wet*=np.float32(match)
    check_cancel(cancel)
    delta=20*np.log10(max(active_rms(wet,active),1e-24)/max(dry_rms,1e-24))
    return np.ascontiguousarray(wet,dtype=np.float32),[
        'Beautify: adaptive resonance smoothing (up to 3dB), 8x oversampled warmth, '
        '35% parallel compression and up to 0.75dB attack definition; stereo linked.',
        f'Active RMS level compensation: measured change {delta:+.2f}dB (not a LUFS match).']
