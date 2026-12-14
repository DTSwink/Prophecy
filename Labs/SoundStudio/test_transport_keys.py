"""Space is transport even at the native-window dispatch layer."""
import pytest
from PySide6.QtCore import Qt,QEvent
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from test_creative import clip,studio


@pytest.mark.parametrize('native',[False,True])
def test_space_never_activates_clean_or_focused_controls(studio,native):
    w,settle=studio
    toggles=[];clicks=[];transport=[]
    # No cleanup plugin or exports may be launched by this regression test.
    w.clean_button.toggled.disconnect()
    w.clean_button.toggled.connect(toggles.append)
    w.clean_button.clicked.connect(lambda:clicks.append('clean'))
    w.generate_button.clicked.disconnect()
    w.generate_button.clicked.connect(lambda:clicks.append('generate'))
    w.reset_button.clicked.disconnect()
    w.reset_button.clicked.connect(lambda:clicks.append('reset'))
    w.toggle_play=lambda:transport.append('toggle')
    controls=[w.clean_button,w.generate_button,w.reset_button,
              w.eq_sliders[2],w.play_original_button,w.loop]
    for clean in (False,True):
        w.clean_button.setChecked(clean);toggles.clear()
        for control in controls:
            control.setFocus();QApplication.processEvents()
            before=w.current_settings();name=w.output_name.text();count=len(transport)
            target=w.windowHandle() if native else control
            QTest.keyClick(target,Qt.Key.Key_Space)
            assert len(transport)==count+1
            assert not toggles and not clicks
            assert w.current_settings()==before and w.output_name.text()==name
            # Holding Space and its synthetic repeat releases never toggle again.
            for kind in (QEvent.Type.KeyPress,QEvent.Type.KeyRelease):
                event=QKeyEvent(kind,Qt.Key.Key_Space,Qt.KeyboardModifier.NoModifier,' ',True,1)
                QApplication.sendEvent(target,event)
            assert len(transport)==count+1 and not toggles and not clicks
    w.details.show();w.controls['fade_in_ms'].spin.lineEdit().setFocus();QApplication.processEvents()
    count=len(transport)
    target=w.details.windowHandle() if native else w.controls['fade_in_ms'].spin.lineEdit()
    QTest.keyClick(target,Qt.Key.Key_Space)
    assert len(transport)==count and not toggles and not clicks
    w.details.hide()


def test_native_space_on_clean_runs_only_real_transport(studio,monkeypatch):
    import audio_engine
    w,settle=studio
    w.clean_mode.setCurrentIndex(w.clean_mode.findData('voice'));settle()
    cleanup=[]
    monkeypatch.setattr(audio_engine,'clean_source',lambda samples,rate,cancel=None,progress=None:
                        (cleanup.append(rate) or samples*.5,['Test cleanup']))
    w.player.volume=0
    w.clean_button.setFocus();QApplication.processEvents()
    settings=w.current_settings()
    QTest.keyClick(w.windowHandle(),Qt.Key.Key_Space);QTest.qWait(80)
    assert w.play_mode=='processed' and w.player.stream is not None and not w.player.paused
    assert w.current_settings()==settings and not cleanup and not w.clean_button.isChecked()
    QTest.keyClick(w.windowHandle(),Qt.Key.Key_Space)
    assert w.player.paused and w.player.stream is None
    assert w.current_settings()==settings and not cleanup
    # Explicitly enabling Clean is allowed; subsequent Space only resumes/pauses.
    w.clean_button.click();settle();assert len(cleanup)==1
    settings=w.current_settings()
    QTest.keyClick(w.windowHandle(),Qt.Key.Key_Space);QTest.qWait(40)
    assert not w.player.paused and w.current_settings()==settings and len(cleanup)==1
    QTest.keyClick(w.windowHandle(),Qt.Key.Key_Space)
    assert w.player.paused and w.clean_button.isChecked() and len(cleanup)==1


@pytest.mark.parametrize('start,end',[(.2,.7),(.8,.2),(.4,.4)])
def test_both_icon_buttons_toggle_and_original_obeys_live_trim(studio,start,end):
    import numpy as np
    from creative_audio import trim_samples
    w,settle=studio
    w.player.volume=0
    w.controls['start'].set_value(start);w.controls['end'].set_value(end);settle()
    expected=trim_samples(w.audio,w.original_settings())
    picture=w.wave.waveform_analysis()['peaks'].copy()
    w.play_original_button.click();QTest.qWait(75)
    assert np.array_equal(w.player.samples,expected)
    assert w.play_original_button.property('playing') and not w.play_button.property('playing')
    assert np.array_equal(w.wave.waveform_analysis()['peaks'],picture)
    w.play_original_button.click();assert w.player.paused and not w.play_original_button.property('playing')
    w.play_original_button.click();assert not w.player.paused
    w.controls['start'].set_value(.9);w.controls['end'].set_value(.1);settle();QTest.qWait(90)
    assert np.array_equal(w.player.samples,trim_samples(w.audio,w.original_settings()))
    assert w.player.timeline.start==.9 and w.player.timeline.end==.1
    w.playback_tick();assert w.wave.source_cursor>=.9 or w.wave.source_cursor<=.1
    w.wave.seek_source(.95);QTest.qWait(20)
    assert 0<=w.player.position()<.2
    w.play_button.click();QTest.qWait(70)
    assert w.play_mode=='processed' and len(w.player.samples)/w.player.rate==pytest.approx(.2,abs=.001)
    assert w.play_button.property('playing') and not w.play_original_button.property('playing')
    w.play_button.click();assert w.player.paused and not w.play_button.property('playing')
    w.play_button.click();assert not w.player.paused


@pytest.mark.parametrize('native',[False,True])
def test_typing_spaces_and_cursor_arrows_do_not_control_playback(studio,native):
    from PySide6.QtWidgets import QDialog,QVBoxLayout,QLineEdit
    w,settle=studio;transport=[]
    w.toggle_play=lambda:transport.append('play')
    w.seek_relative=lambda delta:transport.append(delta)
    for editor in (w.output_name,w.source.search,w.target.search):
        editor.setText('ab');editor.setFocus();editor.setCursorPosition(1);QApplication.processEvents()
        target=w.windowHandle() if native else editor
        QTest.keyClick(target,Qt.Key.Key_Space)
        assert editor.text()=='a b' and not transport
        QTest.keyClick(target,Qt.Key.Key_Left);assert editor.cursorPosition()==1 and not transport
        QTest.keyClick(target,Qt.Key.Key_Right);assert editor.cursorPosition()==2 and not transport
    # Owned rename-style dialogs must behave the same at the native QWindow layer.
    dialog=QDialog(w);layout=QVBoxLayout(dialog);editor=QLineEdit('rename',dialog);layout.addWidget(editor)
    dialog.show();editor.setFocus();editor.setCursorPosition(6);QApplication.processEvents()
    QTest.keyClick(dialog.windowHandle() if native else editor,Qt.Key.Key_Space)
    assert editor.text()=='rename ' and not transport
    dialog.close();w.activateWindow();w.play_button.setFocus();QApplication.processEvents()
    QTest.keyClick(w.windowHandle() if native else w.play_button,Qt.Key.Key_Space)
    assert transport==['play']
