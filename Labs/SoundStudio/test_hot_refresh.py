"""In-place native refresh: identity, state, new code and failure recovery."""
from dataclasses import asdict
import os
from pathlib import Path
import sys
import time
import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from test_creative import clip


@pytest.fixture
def studio(clip,tmp_path):
    from app import Studio
    from hot_reload import MODULES,restore_modules
    previous={name:sys.modules.get(name) for name in MODULES}
    app=QApplication.instance() or QApplication([])
    w=Studio(tmp_path/'state',tmp_path,tmp_path/'out');w.show()
    def settle():
        deadline=time.monotonic()+30
        while w.busy or w.live_worker or w.live_timer.isActive() or w.refresh_pending:
            app.processEvents();time.sleep(.003)
            assert time.monotonic()<deadline,w.status.text()
        app.processEvents()
    w.load(clip.path);settle();w.player.volume=0
    yield w,settle
    w.close();settle();restore_modules(previous)


@pytest.mark.parametrize('mode',['stopped','paused','playing'])
def test_refresh_preserves_window_edit_transport_and_loads_new_classes(studio,mode):
    w,settle=studio
    w.controls['gain_db'].set_value(-4);w.wave_trim(.7,.2)
    w.output_name.setText('my next sound');w.creative.select_view('volume');settle()
    if mode!='stopped':w.start_selected(seconds=.1,paused=mode=='paused')
    w.wave.view_start=.6;w.wave.view_seconds=.3;w.wave.hold_view=True
    old_wave=type(w.wave);old_class=type(w);handle=int(w.winId());pid=os.getpid()
    audio=w.audio;settings=asdict(w.current_settings());expected=w.result[0].copy()
    geometry=w.geometry();w.source.search.setText('source')
    for _ in range(2):
        saved_position=w.player.position()
        w.refresh_app_button.click();settle()
        assert not w.status.problem,w.status.text()
        assert w.isVisible() and int(w.winId())==handle and os.getpid()==pid
        assert w.geometry()==geometry and w.audio is audio
        assert asdict(w.current_settings())==settings and w.output_name.text()=='my next sound'
        assert w.wave.view_seconds==.3 and w.wave.view_mode=='volume'
        assert w.source.search.text()=='source'
        assert np.array_equal(w.result[0],expected)
        assert w.restart_session is None and w.refresh_session_path.is_file()
        if mode=='stopped':assert w.play_mode is None and w.player.stream is None
        else:
            assert w.play_mode=='processed' and w.player.paused==(mode=='paused')
            if mode=='paused':assert w.player.position()==pytest.approx(saved_position,abs=1/48000)
        assert type(w) is not old_class and type(w.wave) is not old_wave
        # New native key handler and controls remain connected once, not twice.
        w.clean_button.setFocus();QTest.keyClick(w.windowHandle(),Qt.Key.Key_Space)
        assert not w.clean_button.isChecked()
        QTest.keyClick(w.windowHandle(),Qt.Key.Key_Space)
        if mode=='stopped':w.stop()


def test_reverb_update_refresh_discards_old_render_and_cache(studio,monkeypatch):
    import audio_engine
    w,settle=studio
    monkeypatch.setattr(audio_engine,'REVERB_END_BLEND_MS',3.)
    w.controls['fade_out_ms'].set_value(0);w.controls['reverb'].set_value(11)
    settle();old=w.result[0].copy();old_cache=w.render_cache
    monkeypatch.setattr(audio_engine,'REVERB_END_BLEND_MS',20.)
    expected=audio_engine.render(w.audio,w.current_settings())[0]
    assert not np.array_equal(old,expected)
    w.code_fingerprints['audio_engine']='previous 3ms implementation'
    w.refresh_app();settle()
    assert w.render_cache is not old_cache
    assert np.array_equal(w.result[0],expected)
    assert w.current_settings().fade_out_ms==0 and w.current_settings().reverb==.11


def test_legacy_refresh_bootstraps_new_history_from_layout(studio):
    import inspect
    import hot_reload
    w,settle=studio
    session=w.refresh_snapshot()
    w.history.timer.stop();w.history.timer.deleteLater();del w.history
    w.replace_timer.stop();w.replace_timer.deleteLater();del w.replace_timer
    # Reproduce the old function still executing while new modules are staged:
    # its finally block predates ensure_history entirely.
    source=inspect.getsource(hot_reload.apply_refresh)
    source=source.rsplit('    finally:',1)[0]+'    finally:\n        w.setUpdatesEnabled(True);w.update()\n'
    namespace=dict(hot_reload.__dict__)
    exec(compile(source,'<legacy-refresh>','exec'),namespace)
    namespace['apply_refresh'](w,session)
    settle()
    assert hasattr(w,'history') and w.replace_timer.isActive()
    w.controls['gain_db'].set_value(-4);settle();w.undo_change();settle()
    assert w.current_settings().gain_db==0


def test_refresh_waits_for_pending_edit_and_retains_sequence(studio,clip):
    w,settle=studio;c=w.creative
    c.crossfade_button.click();settle();c.append(clip,w.current_settings());settle()
    c.append(clip,w.current_settings());settle()
    c.sequence.setCurrentRow(1);c.crossfade.setValue(130);settle()
    handle=int(w.winId());w.eq_spins[2].setValue(-9)
    expected=asdict(w.current_settings())
    w.refresh_app();settle()
    assert w.isVisible() and int(w.winId())==handle and not w.status.problem,w.status.text()
    assert len(w.creative.items)==2 and w.creative.mode=='stitch'
    assert w.creative.items[1]['fade']==130 and w.audio.assembly
    assert asdict(w.current_settings())==expected and asdict(w.result_settings)==expected
    w.creative.crossfade.setValue(150);settle()
    assert w.creative.items[1]['fade']==150


def test_broken_reload_keeps_working_window_and_edit(studio,monkeypatch):
    import hot_reload
    w,settle=studio;handle=int(w.winId());root=w.centralWidget()
    settings=asdict(w.current_settings());w.start_selected(seconds=.2,paused=True)
    def broken():raise SyntaxError('test broken update')
    monkeypatch.setattr(hot_reload,'stage_modules',broken)
    w.refresh_app();settle()
    assert w.centralWidget() is root and int(w.winId())==handle and w.isVisible()
    assert asdict(w.current_settings())==settings and w.player.paused and w.player.position()==.2
    assert 'test broken update' in w.status.text() and not w.refresh_pending
    w.controls['gain_db'].set_value(-2);settle()
    assert w.result_settings.gain_db==-2


def test_failed_ui_rebuild_rolls_back_modules_and_widgets(studio,monkeypatch):
    import hot_reload
    w,settle=studio;root=w.centralWidget();handle=int(w.winId());old=type(w)
    settings=asdict(w.current_settings());original=hot_reload.stage_modules
    def stage_broken_ui():
        modules,previous,hashes=original()
        def broken(*args):raise RuntimeError('test failed layout')
        modules['studio_layout'].build=broken
        return modules,previous,hashes
    monkeypatch.setattr(hot_reload,'stage_modules',stage_broken_ui)
    w.refresh_app();settle()
    assert w.centralWidget() is root and type(w) is old and int(w.winId())==handle
    assert w.isVisible() and asdict(w.current_settings())==settings and 'test failed layout' in w.status.text()
    w.controls['gain_db'].set_value(-2);settle();assert w.result_settings.gain_db==-2


def test_real_source_update_is_loaded_and_syntax_error_keeps_previous_version(studio,tmp_path,monkeypatch):
    import hot_reload
    w,settle=studio;sandbox=tmp_path/'updated-code';sandbox.mkdir()
    for name in hot_reload.MODULES:
        (sandbox/(name+'.py')).write_bytes((hot_reload.HERE/(name+'.py')).read_bytes())
    for name in ('runtime.json','icon.ico'):
        (sandbox/name).write_bytes((hot_reload.HERE/name).read_bytes())
    visual=sandbox/'visual_audio.py'
    visual.write_text(visual.read_text(encoding='utf-8').replace('TRIM_HANDLE_WIDTH=9.','TRIM_HANDLE_WIDTH=13.5'),encoding='utf-8')
    monkeypatch.setattr(hot_reload,'HERE',sandbox)
    handle=int(w.winId());w.refresh_app();settle()
    assert not w.status.problem,w.status.text()
    assert w.wave.TRIM_HANDLE_WIDTH==13.5 and int(w.winId())==handle
    root=w.centralWidget();visual.write_text('this is not valid python !!!',encoding='utf-8')
    w.refresh_app();settle()
    assert w.centralWidget() is root and w.wave.TRIM_HANDLE_WIDTH==13.5 and w.isVisible()
    assert w.status.problem and not w.refresh_pending


def test_refresh_waits_for_file_job_instead_of_cancelling_it(studio):
    import threading
    w,settle=studio;release=threading.Event();started=threading.Event();completed=[]
    def work(cancel,progress):
        started.set();release.wait(2)
        assert not cancel.is_set()
        return 'saved'
    w.job(work,completed.append,stop_playback=False)
    assert started.wait(2)
    w.refresh_app();QTest.qWait(80)
    assert w.refresh_pending and not completed
    release.set();settle()
    assert completed==['saved'] and w.isVisible() and not w.status.problem,w.status.text()


def test_refresh_preserves_original_audition_and_action_buttons(studio):
    w,settle=studio
    w.controls['gain_db'].set_value(-8);settle()
    w.play_original_button.click();QTest.qWait(70);w.toggle_play()
    assert w.play_mode=='original' and w.player.paused
    position=w.player.position();peaks=w.wave.waveform_analysis()['peaks'].copy()
    handle=int(w.winId());w.refresh_app();settle()
    assert w.play_mode=='original' and w.player.paused and int(w.winId())==handle
    assert w.player.position()==pytest.approx(position,abs=1/24000)
    assert np.array_equal(peaks,w.wave.waveform_analysis()['peaks'])
    assert not w.play_original_button.isCheckable()
    w.play_original_button.click();assert not w.player.paused
    w.play_button.click();QTest.qWait(100)
    from scipy.signal import resample_poly
    assert w.play_mode=='processed' and w.player.mode=='processed'
    assert np.allclose(w.player.samples,resample_poly(w.result[0],1,2,axis=0))
