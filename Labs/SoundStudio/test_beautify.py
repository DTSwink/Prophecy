"""Signal, cache and interactive contract for local Beautify."""
from dataclasses import replace
import json
import threading
import numpy as np
import pytest
import soundfile as sf
import audio_engine as engine
from audio_engine import Settings,RenderCache,render,Cancelled,file_hash
from beautify_audio import beautify,warm_saturation
from test_creative import studio,clip


@pytest.mark.parametrize('rate,channels',[(8000,1),(24000,2),(44100,1),(48000,2),(96000,2)])
def test_timing_level_stereo_and_silence(rate,channels):
    t=np.arange(round(rate*1.7))/rate
    source=(.12*np.sin(2*np.pi*731*t)+.015*np.sin(2*np.pi*3201*t)).astype(np.float32)
    source[:rate//5]=0;source[-rate//5:]=0
    samples=source[:,None] if channels==1 else np.stack((source,source*.5),axis=1)
    before=samples.copy();wet,notes=beautify(samples,rate)
    assert wet.shape==samples.shape and np.isfinite(wet).all() and np.array_equal(samples,before)
    assert not wet[:rate//5].any() and not wet[-rate//5:].any()
    change=20*np.log10(np.linalg.norm(wet)/np.linalg.norm(samples))
    assert abs(change)<.15
    assert np.max(abs(wet))<=np.max(abs(samples))*10**(2.01/20)
    if channels==2:assert np.allclose(wet[:,1],wet[:,0]*.5,atol=1e-7)
    # No splice spike where the spectral/saturation batches meet.
    error=wet-samples
    for boundary in (65536,131072):
        if boundary+10<len(wet):assert np.max(abs(np.diff(error[boundary-10:boundary+10],axis=0)))<.02


def test_oversampling_reduces_aliases():
    rate=24000;t=np.arange(rate)/rate
    source=(.8*np.sin(2*np.pi*9000*t))[:,None].astype(np.float32)
    wet=warm_saturation(source,rate)
    naive=source+.18*.8*(np.tanh(source/.8*1.6)/1.6-source/.8)
    def alias(x):return abs(np.fft.rfft(x[rate//4:3*rate//4,0]))[1500]
    assert alias(wet)<alias(naive)*.1


def test_silence_tiny_clips_and_cancel():
    for n in (1,10,48):
        source=np.full((n,1),.1,np.float32);result,_=beautify(source,48000)
        assert result.shape==source.shape and np.isfinite(result).all()
    silence=np.zeros((100,2),np.float32)
    assert np.array_equal(beautify(silence,48000)[0],silence)
    cancel=threading.Event();cancel.set()
    with pytest.raises(Cancelled):beautify(silence,48000,cancel)


def test_off_exact_blend_cached_and_gain_stays_independent(clip,monkeypatch):
    calls=[]
    def process(x,rate,cancel=None):calls.append(rate);return x*.8,['test']
    monkeypatch.setattr(engine,'beautify',process)
    cache=RenderCache();s=Settings(subtype='FLOAT')
    assert np.array_equal(render(clip,s,cache=cache)[0],clip.samples) and not calls
    wet=render(clip,replace(s,beautify=1),cache=cache)[0]
    half=render(clip,replace(s,beautify=.5),cache=cache)[0]
    gained=render(clip,replace(s,beautify=.5,gain_db=-6),cache=cache)[0]
    assert np.allclose(wet,clip.samples*.8) and np.allclose(half,clip.samples*.9)
    assert np.allclose(gained,half*10**(-6/20)) and len(calls)==1
    render(clip,replace(s,beautify=1,compression=.1),cache=cache)
    render(clip,replace(s,beautify=1,eq=(0,-2,0,0,0)),cache=cache)
    assert len(calls)==3
    for value in (-.1,1.1,float('nan')):
        with pytest.raises(ValueError):render(clip,replace(s,beautify=value))


def test_ui_live_preview_recipe_refresh_and_reset(studio,clip):
    from PySide6.QtTest import QTest
    from PySide6.QtCore import QPoint
    w,settle=studio;control=w.controls['beautify'];gain=w.controls['gain_db']
    assert control.spin.value()==0 and control.spin.specialValueText()=='Off'
    assert control.mapTo(w.editor,QPoint()).x()>gain.mapTo(w.editor,QPoint()).x()
    assert control.mapTo(w.editor,QPoint()).y()==gain.mapTo(w.editor,QPoint()).y()
    baseline=w.result[0].copy();source_hash=file_hash(clip.path)
    w.player.volume=0;w.play_button.click();QTest.qWait(80);stream=w.player.stream
    control.set_value(65);settle();QTest.qWait(80)
    assert w.player.stream is stream and not w.player.paused and w.result_settings.beautify==.65
    assert not np.array_equal(baseline,w.result[0]) and w.wave.processed_data[0] is w.result[0]
    w.play_original_button.click();QTest.qWait(80)
    original=w.player.samples.copy();control.set_value(80);settle();QTest.qWait(80)
    assert np.array_equal(w.player.samples,original)
    w.output_name.setText('beautified');w.generate();settle()
    recipe=json.loads((w.target.folder/'beautified.recipe.json').read_text(encoding='utf-8'))
    assert recipe['settings']['beautify']==.8
    saved,_=sf.read(w.target.folder/'beautified.wav',dtype='float32',always_2d=True)
    assert np.array_equal(saved,w.result[0])
    w.refresh_app();settle();assert w.controls['beautify'].spin.value()==80
    w.controls['beautify'].reset_button.click();settle()
    assert w.current_settings().beautify==0 and np.array_equal(w.result[0],baseline)
    w.controls['beautify'].set_value(40);settle();w.reset_button.click();settle()
    assert w.current_settings().beautify==0
    w.controls['beautify'].set_value(40);settle();w.load(clip.path);settle()
    assert w.current_settings().beautify==0 and file_hash(clip.path)==source_hash
