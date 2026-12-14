"""An explicit Loop-on click starts/resumes; state restoration never does."""
import pytest
from test_creative import studio,clip


@pytest.mark.parametrize('mode',['original','processed'])
@pytest.mark.parametrize('paused',[False,True])
def test_loop_click_keeps_audition_and_resumes_without_restart(studio,mode,paused):
    w,settle=studio;w.player.volume=0;w.loop.setChecked(False)
    w.start_audition(mode);w.player.seek(.3)
    if paused:w.toggle_play()
    stream=w.player.stream
    w.loop.click()
    assert w.player.loop and w.play_mode==mode and not w.player.paused
    assert w.player.position()>=.299
    if not paused:assert w.player.stream is stream
    stream=w.player.stream
    w.loop.click()
    assert not w.player.loop and not w.player.paused and w.player.stream is stream
    w.stop()


def test_loop_click_starts_stopped_processed_audio(studio):
    w,settle=studio;w.player.volume=0;w.loop.setChecked(False)
    assert w.play_mode is None
    w.loop.click();settle()
    assert w.player.loop and w.play_mode=='processed' and not w.player.paused
    w.stop()


def test_loop_click_waits_for_pending_preview(studio):
    w,settle=studio;w.player.volume=0;w.loop.setChecked(False)
    w.controls['gain_db'].set_value(-3)
    assert w.result is None
    w.loop.click();settle()
    assert w.player.loop and w.play_mode=='processed' and not w.player.paused
    assert w.result_settings.gain_db==-3
    w.stop()


def test_programmatic_loop_restore_does_not_start_playback(studio):
    w,settle=studio;w.player.volume=0;w.loop.setChecked(False)
    w.loop.setChecked(True);settle()
    assert w.player.loop and w.play_mode is None
    w.refresh_app();settle()
    assert w.loop.isChecked() and w.play_mode is None
