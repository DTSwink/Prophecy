"""Clean preset integration, caching, cancellation and UI controls."""
from dataclasses import replace
import json
import time
import threading
import numpy as np
import pytest
import soundfile as sf
import audio_engine as engine
from audio_engine import Settings,RenderCache,render,check_cancel,Cancelled,file_hash
from clean_audio import level_match,clean_source
from test_creative import clip,studio


def test_clean_blend_is_exact_and_source_cache_survives_other_edits(clip,monkeypatch):
    calls=[]
    def cleaner(samples,rate,cancel=None,progress=None):
        calls.append((samples.shape,rate));return samples*.4,['Clear strong test result']
    monkeypatch.setattr(engine,'clean_source',cleaner)
    cache=RenderCache();base=Settings(subtype='FLOAT',clean_mode='voice')
    assert np.array_equal(render(clip,base,cache=cache)[0],clip.samples) and not calls
    assert np.array_equal(render(clip,replace(base,clean=True,clean_amount=0),cache=cache)[0],clip.samples) and not calls
    full=render(clip,replace(base,clean=True),cache=cache)[0]
    half=render(clip,replace(base,clean=True,clean_amount=.5),cache=cache)[0]
    assert np.array_equal(full,clip.samples*.4)
    assert np.allclose(half,clip.samples*.7,atol=1e-8)
    render(clip,replace(base,clean=True,clean_amount=.75,eq=(0,-5,0,0,0)),cache=cache)
    wrapped=render(clip,replace(base,clean=True,start=.8,end=.2),cache=cache)[0]
    assert np.array_equal(wrapped,np.r_[full[round(.8*clip.rate):],full[:round(.2*clip.rate)]])
    assert calls==[(clip.samples.shape,clip.rate)]
    assert file_hash(clip.path)==clip.sha256
    other=replace(clip,samples=clip.samples.copy());render(other,replace(base,clean=True),cache=cache)
    assert len(calls)==2
    for amount in (-.1,1.1,float('nan')):
        with pytest.raises(ValueError):render(clip,replace(base,clean_amount=amount))


def test_clean_level_match_silence_and_cancel():
    t=np.arange(48000)/48000;dry=(.2*np.sin(t*2*np.pi*440))[:,None].astype(np.float32)
    matched,gain=level_match(dry,dry*.5,48000)
    assert gain==pytest.approx(2) and np.array_equal(matched,dry)
    short=np.ones((1,1),np.float32)*.1
    assert np.allclose(level_match(short,short*.5,48000)[0],short)
    silent=np.zeros((48,1),np.float32)
    assert np.array_equal(clean_source(silent,48000)[0],silent)
    cancel=threading.Event();cancel.set()
    with pytest.raises(Cancelled):clean_source(silent,48000,cancel)


def test_clean_ui_default_strength_center_playback_export_and_reset(studio,clip,monkeypatch):
    from PySide6.QtCore import QPoint,Qt
    from PySide6.QtTest import QTest
    w,settle=studio;w.clean_mode.setCurrentIndex(w.clean_mode.findData('voice'));calls=[]
    monkeypatch.setattr(engine,'clean_source',lambda samples,rate,cancel=None,progress=None:(calls.append(rate) or samples*.4,['Clear strong']))
    settle();baseline=w.result[0].copy();source_hash=file_hash(clip.path)
    assert not w.clean_button.isChecked() and w.clean_spin.value()==100 and not w.clean_controls.isVisible()
    for width,height in ((1520,970),(1280,800)):
        w.resize(width,height);QTest.qWait(30)
        # Equal-width left/right title columns keep the button at the centre.
        center=w.clean_button.mapTo(w.wave_panel,QPoint(w.clean_button.width()//2,0)).x()
        assert abs(center-w.wave_panel.width()/2)<=2
    w.player.volume=0;w.play_button.click();QTest.qWait(120);stream=w.player.stream
    w.clean_button.click();settle();QTest.qWait(100)
    assert w.current_settings().clean and w.current_settings().clean_amount==1 and w.clean_controls.isVisible()
    assert w.player.stream is stream and not w.player.paused and np.max(abs(w.result[0]))<np.max(abs(baseline))*.5
    w.clean_amount.setValue(50);settle();QTest.qWait(100)
    assert w.current_settings().clean_amount==.5 and len(calls)==1 and w.player.stream is stream
    w.clean_amount.setValue(0);settle();assert np.array_equal(w.result[0],baseline)
    w.clean_reset.click();settle();assert w.clean_spin.value()==100 and len(calls)==1
    w.clean_amount.setFocus();QTest.keyClick(w.clean_amount,Qt.Key.Key_Space)
    assert w.player.paused and w.clean_spin.value()==100
    w.output_name.setText('cleaned');w.generate();settle()
    recipe=json.loads((w.target.folder/'cleaned.recipe.json').read_text(encoding='utf-8'))
    assert recipe['settings']['clean'] and recipe['settings']['clean_amount']==1
    saved,rate=sf.read(w.target.folder/'cleaned.wav',dtype='float32',always_2d=True)
    assert rate==48000 and np.array_equal(saved,w.result[0])
    w.reset_button.click();settle()
    assert not w.clean_button.isChecked() and not w.clean_controls.isVisible() and w.clean_spin.value()==100
    assert np.array_equal(w.result[0],baseline) and file_hash(clip.path)==source_hash


def test_clean_refresh_restores_amount_and_new_sound_clears_it(studio,clip,tmp_path,monkeypatch):
    from PySide6.QtWidgets import QApplication
    from app import Studio
    w,settle=studio
    w.clean_mode.setCurrentIndex(w.clean_mode.findData('voice'))
    monkeypatch.setattr(engine,'clean_source',lambda samples,rate,cancel=None,progress=None:(samples*.4,['Clear strong']))
    w.clean_button.click();w.clean_spin.setValue(37);settle();expected=w.current_settings()
    w.refresh_app();settle();session=json.loads(w.refresh_session_path.read_text(encoding='utf-8'))
    assert w.isVisible() and w.restart_session is None
    restored=Studio(tmp_path/'clean-restored',tmp_path,w.target.folder);restored.show();errors=[];restored.show_error=errors.append
    def wait():
        deadline=time.monotonic()+30
        while restored.busy or restored.live_worker or restored.live_timer.isActive():
            QApplication.instance().processEvents();time.sleep(.002);assert time.monotonic()<deadline
        assert not errors,errors
    try:
        restored.load(clip.path,session);wait()
        assert restored.current_settings()==expected and restored.clean_controls.isVisible() and restored.clean_spin.value()==37
        restored.load(clip.path);wait()
        assert not restored.clean_button.isChecked() and restored.clean_spin.value()==100
    finally:restored.close();wait()


def test_clean_off_cancels_work_and_missing_plugin_keeps_bypass_usable(studio,monkeypatch):
    from PySide6.QtWidgets import QApplication
    from app import Studio
    w,settle=studio;w.clean_mode.setCurrentIndex(w.clean_mode.findData('voice'));started=threading.Event();cancelled=threading.Event()
    def waiting(samples,rate,cancel=None,progress=None):
        started.set()
        try:
            while True:check_cancel(cancel);time.sleep(.01)
        except Cancelled:cancelled.set();raise
    monkeypatch.setattr(engine,'clean_source',waiting)
    w.clean_button.click();deadline=time.monotonic()+5
    while not started.is_set():
        QApplication.instance().processEvents();time.sleep(.005);assert time.monotonic()<deadline
    w.clean_button.click();settle()
    assert cancelled.is_set() and not w.result_settings.clean
    def missing(*args,**kwargs):raise RuntimeError('Clear installation missing')
    monkeypatch.setattr(engine,'clean_source',missing)
    w.clean_button.click();settle();assert 'Clear installation missing' in w.status.text()
    w.clean_button.click();settle();assert w.result is not None and not w.status.problem


def test_disk_cache_reuses_exact_result_and_invalidates_changed_audio_and_plugin(tmp_path,monkeypatch):
    import clean_audio as c
    monkeypatch.setenv('PROPHECY_CLEAN_CACHE_DIR',str(tmp_path/'cache'))
    plugin=tmp_path/'Clear.vst3';plugin.write_bytes(b'plugin version one')
    monkeypatch.setattr(c,'plugin_path',lambda:plugin)
    samples=np.ones((480,2),np.float32)*.1
    path=c.cached_path(samples,48000,plugin)
    expected=samples*.4;notes=['matched']
    c.write_cache(path,expected,notes)
    monkeypatch.setattr(c,'CleanupWorker',lambda *a:pytest.fail('Cache hit must not start Clear'))
    output,actual=c.clean_source(samples,48000)
    assert np.array_equal(output,expected) and actual==notes
    assert c.cached_path(samples*2,48000,plugin)!=path
    assert c.cached_path(samples,44100,plugin)!=path
    plugin.write_bytes(b'plugin version two changed')
    assert c.cached_path(samples,48000,plugin)!=path
    path.write_bytes(b'incomplete cache')
    assert c.read_cache(path,samples.shape) is None


def test_cache_limit_and_unavailable_cache_do_not_block_audio(tmp_path,monkeypatch):
    import clean_audio as c
    monkeypatch.setattr(c,'CACHE_LIMIT',3000)
    x=np.ones((200,1),np.float32)
    for i in range(4):c.write_cache(tmp_path/(f'{i:064x}'+'.npz'),x,['ok'])
    assert sum(p.stat().st_size for p in tmp_path.glob('*.npz'))<=3000
    blocked=tmp_path/'file';blocked.write_text('not a directory')
    c.write_cache(blocked/'result.npz',x,['ok'])


@pytest.mark.skipif(__import__('os').name!='nt',reason='Windows venv launcher regression')
def test_cancelling_worker_kills_launcher_and_actual_child(tmp_path):
    import subprocess,sys,ctypes
    import clean_audio as c
    script=tmp_path/'child.py';pidfile=tmp_path/'pid.txt'
    script.write_text('import os,time,sys\nfrom pathlib import Path\nPath(sys.argv[1]).write_text(str(os.getpid()))\ntime.sleep(60)\n')
    process=subprocess.Popen([sys.executable,str(script),str(pidfile)],creationflags=subprocess.CREATE_NO_WINDOW)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.restype=ctypes.c_void_p
    kernel.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_ulong]
    kernel.CloseHandle.argtypes=[ctypes.c_void_p]
    handle=None
    try:
        deadline=time.monotonic()+10
        while not pidfile.exists():
            time.sleep(.02);assert time.monotonic()<deadline
        handle=kernel.OpenProcess(0x100000,False,int(pidfile.read_text()))
        assert handle
        c.stop_process(process)
        assert kernel.WaitForSingleObject(handle,2000)==0
        assert process.poll() is not None
    finally:
        if process.poll() is None:c.stop_process(process)
        if handle:kernel.CloseHandle(handle)


def test_clean_loading_ring_tracks_work_and_pressed_state(studio,monkeypatch):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QFontDatabase
    from PySide6.QtTest import QTest
    from pathlib import Path
    w,settle=studio;w.clean_mode.setCurrentIndex(w.clean_mode.findData('voice'));started=threading.Event();release=threading.Event()
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf')
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/seguisb.ttf')
    def slow(samples,rate,cancel=None,progress=lambda message:None):
        started.set();progress('Loading Clear')
        while not release.is_set():check_cancel(cancel);time.sleep(.01)
        return samples*.4,['Clear strong']
    monkeypatch.setattr(engine,'clean_source',slow)
    captures=Path(__file__).resolve().parents[2]/'Saved/Diagnostics/SoundStudio20261104/clean-speed'
    captures.mkdir(parents=True,exist_ok=True)
    w.resize(1520,970);QTest.qWait(40)
    w.grab().save(str(captures/'off.png'))
    assert w.clean_button.text()=='Clean' and not w.clean_spinner.timer.isActive()
    w.clean_button.click();deadline=time.monotonic()+5
    while not started.is_set():
        QApplication.instance().processEvents();time.sleep(.005);assert time.monotonic()<deadline
    QTest.qWait(100);angle=w.clean_spinner.angle;QTest.qWait(100)
    assert w.clean_spinner.timer.isActive() and w.clean_spinner.angle!=angle
    assert w.clean_button.isChecked() and w.clean_button.text()=='Clean ON'
    w.grab().save(str(captures/'loading.png'))
    release.set();settle()
    assert not w.clean_spinner.timer.isActive() and w.clean_button.isChecked()
    w.grab().save(str(captures/'ready.png'))
    w.clean_button.click();settle()
    assert w.clean_button.text()=='Clean' and not w.clean_spinner.timer.isActive()
