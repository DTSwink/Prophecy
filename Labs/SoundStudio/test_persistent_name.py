import numpy as np
import soundfile as sf
import pytest
from test_creative import studio,clip


@pytest.mark.parametrize('title',['kick medium 4',''])
def test_switching_source_and_saved_sound_preserves_title_and_resets_effects(studio,clip,title):
    w,settle=studio;w.player.volume=0
    assert w.output_name.text()==clip.path.stem
    source=clip.path.parent/'different source.wav'
    saved=w.target.folder/'different saved 7.wav'
    for path in (source,saved):sf.write(path,np.zeros(4800),48000)
    w.output_name.setText(title)
    for path in (source,saved):
        w.controls['gain_db'].set_value(3);settle()
        w.load(path,autoplay=True);settle()
        assert w.audio.path==path and w.clip_title.text()==path.name
        assert w.output_name.text()==title and w.current_settings().gain_db==0
        assert w.current_settings().fade_in_ms==20
        w.stop()
    w.refresh_app();settle();assert w.output_name.text()==title


def test_generate_after_switch_uses_retained_name_and_undo_keeps_it(studio,clip):
    w,settle=studio;w.output_name.setText('kick medium')
    other=clip.path.parent/'unrelated.wav';sf.write(other,np.zeros(4800),48000)
    w.load(other);settle();w.generate();settle()
    assert (w.target.folder/'kick medium 1.wav').exists()
    assert w.output_name.text()=='kick medium 1'
    w.load(clip.path);settle();assert w.output_name.text()=='kick medium 1'
    w.undo_change();settle()
    assert w.audio.path==other and w.output_name.text()=='kick medium 1'
    w.reset_all();settle();assert w.output_name.text()==other.stem
