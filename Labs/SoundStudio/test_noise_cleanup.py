"""Known-signal denoising, silence, timing, stereo and studio integration."""
from dataclasses import replace
import threading
import numpy as np
import pytest
from noise_cleanup import clean_noise,silence_envelope,block_levels
from audio_engine import Audio,Settings,RenderCache,render,load_audio,Cancelled
from test_creative import studio,clip
import soundfile as sf


@pytest.mark.parametrize('rate',[8000,44100,48000,96000])
def test_profiled_noise_preserves_tone_and_impulse_timing(rate):
    rng=np.random.default_rng(32);t=np.arange(rate*2)/rate
    noise=rng.normal(0,.0005,(len(t),2)).astype(np.float32)
    wanted=np.zeros_like(noise)
    active=(t>.5)&(t<1.1)
    wanted[active,0]=.1*np.sin(2*np.pi*1300*t[active]);wanted[:,1]=wanted[:,0]*.7
    wanted[round(1.5*rate)]=.7
    source=wanted+noise
    output,_=clean_noise(source,rate,profile=noise[:rate//3])
    assert output.shape==source.shape and np.isfinite(output).all()
    assert np.argmax(abs(output[:,0]))==round(1.5*rate)
    assert np.max(abs(output[round(.1*rate):round(.3*rate)]))==0
    a,b=round(.7*rate),round(.9*rate)
    error=np.sqrt(np.mean((output[a:b]-wanted[a:b])**2))
    assert error<np.sqrt(np.mean(noise[a:b]**2))*.6
    gain=np.linalg.norm(output[a:b])/np.linalg.norm(wanted[a:b])
    assert abs(20*np.log10(gain))<.15


def test_gate_is_linked_and_has_finite_smooth_edges():
    rate=48000;rng=np.random.default_rng(5)
    noise=rng.normal(0,.001,(rate,2)).astype(np.float32);source=noise.copy()
    source[rate//2:rate*6//10,1]+=.1
    gain,_=silence_envelope(source,rate,noise[:rate//5])
    assert gain[rate//2]==1 and gain[rate*6//10]==1
    assert gain[rate//4]==0 and gain[-1]==0
    assert np.max(abs(np.diff(gain)))<.003


@pytest.mark.parametrize('rate',[8000,44100,48000,96000])
def test_short_impacts_open_gate_even_when_all_rms_blocks_are_below_threshold(rate):
    rng=np.random.default_rng(51)
    noise=rng.normal(0,.001,(rate*2,2)).astype(np.float32)
    source=noise.copy();profile=noise[:rate]
    # Sparse, short impacts are obvious peaks but get diluted by RMS averaging.
    peaks=[round(rate*1.25),round(rate*1.65)]
    source[peaks,1]+=.014
    levels,_=block_levels(source,rate);reference,_=block_levels(profile,rate)
    old_threshold=np.percentile(reference,95)*2.5
    assert levels.max()<old_threshold
    details={};envelope,_=silence_envelope(source,rate,profile,diagnostics=details)
    assert not details['bypassed'] and np.all(envelope[peaks]==1)
    assert np.max(envelope[round(.1*rate):round(.8*rate)])==0
    output,_=clean_noise(source,rate,profile=profile)
    spectral,_=clean_noise(source,rate,profile=profile,gaps=False)
    # Noise reduction may attenuate an isolated click; gating must add no loss.
    assert np.array_equal(output[peaks],spectral[peaks]) and np.max(np.abs(output[peaks]))>0
    assert not output[round(.1*rate):round(.8*rate)].any()


def test_unseparable_manual_reference_bypasses_gate_with_warning():
    rate=48000;t=np.arange(rate)/rate
    source=(.02*np.sin(2*np.pi*440*t))[:,None].astype(np.float32)
    details={};gain,_=silence_envelope(source,rate,source[:rate//2],diagnostics=details)
    assert details['bypassed'] and np.all(gain==1)
    output,notes=clean_noise(source,rate,profile=source[:rate//2])
    spectral,_=clean_noise(source,rate,profile=source[:rate//2],gaps=False)
    assert np.array_equal(output,spectral) and np.max(np.abs(output))>0
    assert any('silence gate bypassed' in note for note in notes)


def test_no_quiet_reference_keeps_steady_sound_and_cancel_is_immediate():
    rate=48000;t=np.arange(rate)/rate
    source=(.1*np.sin(2*np.pi*1000*t))[:,None].astype(np.float32)
    output,notes=clean_noise(source,rate)
    assert np.array_equal(source,output) and 'no reliable quiet gap' in notes[0]
    cancel=threading.Event();cancel.set()
    with pytest.raises(Cancelled):clean_noise(source,rate,cancel)
    with pytest.raises(ValueError):clean_noise(source,rate,profile=source[:100])


def test_clean_blend_cache_and_export_preserve_muted_gaps(tmp_path):
    rate=48000;rng=np.random.default_rng(8);t=np.arange(rate*2)/rate
    samples=rng.normal(0,.0004,(len(t),1)).astype(np.float32)
    active=(t>.5)&(t<1.1);samples[active,0]+=.1*np.sin(2*np.pi*1500*t[active])
    path=tmp_path/'noisy.wav';sf.write(path,samples,rate,subtype='FLOAT');audio=load_audio(path)
    cache=RenderCache();settings=Settings(clean=True,clean_mode='hiss',clean_profile=(.1,.3),subtype='FLOAT')
    full=render(audio,settings,cache=cache)[0]
    half=render(audio,replace(settings,clean_amount=.5),cache=cache)[0]
    dry=render(audio,replace(settings,clean_amount=0),cache=cache)[0]
    assert np.array_equal(dry,samples)
    assert np.allclose(half,samples+.5*(full-samples),atol=1e-8)
    assert not full[4800:14400].any()
    pcm=render(audio,replace(settings,subtype='PCM_16'),cache=cache)[0]
    assert not pcm[4800:14400].any()
    wrapped=render(audio,replace(settings,start=1.5,end=.5),cache=cache)[0]
    assert np.array_equal(wrapped,np.r_[full[72000:],full[:24000]])


def test_threshold_adjustment_reuses_denoise_and_changes_gate(tmp_path,monkeypatch):
    import audio_engine
    rate=48000;rng=np.random.default_rng(18)
    samples=rng.normal(0,.0005,(rate*2,1)).astype(np.float32)
    samples[rate:rate+rate//4]+=.05
    path=tmp_path/'threshold.wav';sf.write(path,samples,rate,subtype='FLOAT');audio=load_audio(path)
    cache=RenderCache();calls=[];original=audio_engine.ffmpeg_filter
    def filtered(*args,**kwargs):
        if any('afftdn' in f for f in args[2]):calls.append(True)
        return original(*args,**kwargs)
    monkeypatch.setattr(audio_engine,'ffmpeg_filter',filtered)
    settings=Settings(clean=True,clean_profile=(0,.5),subtype='FLOAT')
    normal=render(audio,settings,cache=cache)[0]
    lower=render(audio,replace(settings,clean_gate_db=-12),cache=cache)[0]
    assert len(calls)==1 and not normal[:rate//2].any() and lower[:rate//2].any()
    restored=render(audio,settings,cache=cache)[0]
    assert np.array_equal(normal,restored)


def test_noise_controls_default_learn_refresh_and_reset(studio):
    from PySide6.QtWidgets import QApplication
    w,settle=studio
    assert w.current_settings().clean_mode=='voice' and w.clean_profile is None
    w.clean_mode.setCurrentIndex(w.clean_mode.findData('hiss'))
    w.clean_button.click();settle()
    assert w.clean_gate.isVisible()
    w.clean_gate_slider.setValue(-12);settle()
    assert w.current_settings().clean_gate_db==-6
    w.clean_gate_reset.click();settle()
    w.resize(1280,800);QApplication.processEvents()
    assert not w.clean_auto.isVisible()
    assert w.clean_mode.geometry().right()<w.clean_learn.geometry().left()
    assert w.clean_learn.geometry().right()<w.clean_amount.geometry().left()
    w.controls['start'].set_value(.2);w.controls['end'].set_value(.4);settle()
    w.clean_learn.click();settle()
    assert w.current_settings().clean_profile==(.2,.4) and w.clean_auto.isEnabled()
    assert 'silence gate bypassed' in w.status.problem
    w.clean_gate_slider.setValue(-12);settle()
    assert not w.clean_learn.isVisible() and w.clean_auto.isVisible()
    assert w.clean_mode.geometry().right()<w.clean_auto.geometry().left()
    w.controls['start'].set_value(0);w.controls['end'].set_value(1);settle()
    assert w.clean_profile==(.2,.4)
    w.refresh_app();settle()
    assert w.clean_profile==(.2,.4) and w.clean_mode.currentData()=='hiss'
    assert w.current_settings().clean_gate_db==-6
    w.clean_auto.click();settle();assert w.clean_profile is None
    w.clean_mode.setCurrentIndex(w.clean_mode.findData('spectral'));settle()
    assert not w.clean_gate.isVisible()
    w.reset_button.click();settle()
    assert w.clean_mode.currentData()=='voice' and not w.clean_button.isChecked() and w.clean_profile is None
    assert w.current_settings().clean_gate_db==0
