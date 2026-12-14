from pathlib import Path
import os
import shutil
import uuid
import numpy as np
import pytest
import soundfile as sf
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from audio_engine import file_hash
from studio_history import recycle_with_undo,creation_time
from test_creative import studio,clip


@pytest.fixture
def fake_bin(tmp_path,monkeypatch):
    import studio_history
    folder=tmp_path/'bin';folder.mkdir();moved=[]
    def recycle(path):
        destination=folder/(str(len(moved))+'-'+Path(path).name)
        shutil.move(path,destination);moved.append(Path(path));return True,str(destination)
    monkeypatch.setattr(studio_history.QFile,'moveToTrash',recycle)
    return folder,moved


@pytest.mark.parametrize('pane_name',['source','target'])
def test_context_menu_recycles_clicked_sound_and_undo_restores(studio,clip,fake_bin,pane_name):
    w,settle=studio;pane=getattr(w,pane_name)
    path=clip.path if pane_name=='source' else w.target.folder/'saved 1.wav'
    if pane_name=='target':
        w.output_name.setText(path.stem);w.generate();settle()
    recipe=path.with_suffix('.recipe.json')
    if not recipe.exists():recipe.write_text('{"test":true}',encoding='utf-8')
    before=path.read_bytes(),recipe.read_bytes(),creation_time(path)
    w.loop.setChecked(False);w.load(path);settle()
    pane.refresh()
    for i in range(pane.list.count()):
        item=pane.list.item(i)
        if item.data(Qt.ItemDataRole.UserRole)==str(path):break
    pane.show_file_menu(pane.list.visualItemRect(item).center())
    menu=pane.context_menu
    assert menu.actions()[0].text()=='Delete → Recycle Bin'
    menu.actions()[0].trigger();menu.close();settle()
    assert not path.exists() and not recipe.exists() and fake_bin[1]==[path,recipe]
    assert w.audio is None and w.play_mode is None and not w.loop.isChecked()
    assert str(path) not in pane.list.paths()
    assert w.history.entries[-1]['label']=='deletion of '+path.name
    w.undo_change();settle()
    assert (path.read_bytes(),recipe.read_bytes(),creation_time(path))==before
    assert w.audio.path==path and str(path) in pane.list.paths() and not w.loop.isChecked()


def test_delete_unloaded_sound_keeps_playback(studio,fake_bin):
    w,settle=studio;w.player.volume=0;w.start_audition('processed')
    original=w.audio;stream=w.player.stream
    path=w.target.folder/'unused.wav';sf.write(path,np.zeros(100),48000)
    w.delete_sound(path);settle()
    assert not path.exists() and w.audio is original and w.player.stream is stream and not w.player.paused
    w.undo_change();settle();assert path.exists() and w.audio.samples is original.samples


def test_recycle_failure_rolls_back_partial_pair_and_refuses_overwrite(clip,tmp_path,monkeypatch):
    import studio_history
    recipe=clip.path.with_suffix('.recipe.json');recipe.write_text('{}',encoding='utf-8')
    before=clip.path.read_bytes();bin_path=tmp_path/'recycled.wav'
    def fail_second(path):
        if Path(path)==recipe:return False,''
        shutil.move(path,bin_path);return True,str(bin_path)
    monkeypatch.setattr(studio_history.QFile,'moveToTrash',fail_second)
    with pytest.raises(OSError,match='Recycle Bin'):
        recycle_with_undo(clip.path,tmp_path/'undo')
    assert clip.path.read_bytes()==before and recipe.read_text(encoding='utf-8')=='{}'
    monkeypatch.setattr(studio_history.QFile,'moveToTrash',lambda p:(False,''))
    with pytest.raises(OSError,match='No permanent delete'):
        recycle_with_undo(clip.path,tmp_path/'undo')
    assert clip.path.read_bytes()==before


def test_delete_undo_refuses_recreated_file(clip,tmp_path,fake_bin):
    change=recycle_with_undo(clip.path,tmp_path/'undo')
    clip.path.write_bytes(b'new file at old name')
    with pytest.raises(RuntimeError,match='changed outside'):change.restore_before()
    assert clip.path.read_bytes()==b'new file at old name'


@pytest.mark.skipif(os.name!='nt',reason='Windows Recycle Bin integration')
def test_native_windows_recycle_and_undo(studio):
    # One uniquely named tiny synthetic WAV, never user audio. Retained in Bin.
    w,settle=studio
    path=w.target.folder/('SoundStudio-delete-test-'+uuid.uuid4().hex+'.wav')
    sf.write(path,np.zeros(100),48000)
    before=file_hash(path);created=creation_time(path)
    w.delete_sound(path);settle()
    assert not path.exists()
    w.undo_change();settle()
    assert file_hash(path)==before and creation_time(path)==created
