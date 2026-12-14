from dataclasses import replace
from pathlib import Path
import json
import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from audio_engine import Settings,render,file_hash
from studio_history import export_with_undo
from test_creative import studio,clip


def test_enter_generate_undo_and_exact_loaded_names(studio,clip):
    w,settle=studio
    assert w.output_name.text()==clip.path.stem
    w.output_name.setText('whistle follow 2');w.update_replace()
    assert not w.replace_button.isEnabled()
    w.output_name.setFocus();QTest.keyClick(w.output_name,Qt.Key.Key_Return);settle()
    path=w.target.folder/'whistle follow 2.wav';assert path.exists() and w.replace_button.isEnabled()
    QTest.keyClick(w.windowHandle(),Qt.Key.Key_Z,Qt.KeyboardModifier.ControlModifier);settle()
    assert not path.exists() and not path.with_suffix('.recipe.json').exists()
    assert not w.replace_button.isEnabled() and clip.path.exists()
    w.generate();settle();w.load(path);settle()
    assert w.output_name.text()=='whistle follow 2' and w.replace_button.isEnabled()


def test_replace_repeated_loaded_mix_and_undo_restores_exact_pair(studio):
    w,settle=studio;w.output_name.setText('replace me');w.generate();settle()
    path=w.target.folder/'replace me 1.wav';recipe=path.with_suffix('.recipe.json')
    original=(path.read_bytes(),recipe.read_bytes())
    w.load(path);settle();w.controls['gain_db'].set_value(-6);settle()
    w.replace_button.click();settle();first=(path.read_bytes(),recipe.read_bytes())
    assert first[0]!=original[0] and not (w.target.folder/'replace me_002.wav').exists()
    w.controls['gain_db'].set_value(-12);settle();w.replace_button.click();settle()
    assert path.read_bytes()!=first[0]
    w.undo_change();settle();assert (path.read_bytes(),recipe.read_bytes())==first
    w.undo_change();settle();assert w.current_settings().gain_db==-6
    w.undo_change();settle();assert (path.read_bytes(),recipe.read_bytes())==original


def test_replace_after_legacy_refresh_initializes_save_history(studio):
    # The first in-place update executes the OLD refresh function. It installs
    # the new class/layout without running the new constructor/finally block.
    w,settle=studio;w.output_name.setText('legacy');w.generate();settle()
    path=w.target.folder/'legacy 1.wav';before=path.read_bytes()
    w.history.timer.stop();w.history.timer.deleteLater();del w.history
    w.replace_timer.stop();w.replace_timer.deleteLater();del w.replace_timer
    w.controls['gain_db'].set_value(-6);settle()
    w.generate(replace_existing=True);settle()
    assert path.read_bytes()!=before and w.history.entries[-1]['files']
    assert w.replace_timer.isActive()
    w.undo_change();settle();assert path.read_bytes()==before


def test_replace_two_pitch_curves_and_reload_saved_samples(studio):
    import soundfile as sf
    w,settle=studio;w.output_name.setText('pitched');w.generate();settle()
    path=w.target.folder/'pitched 1.wav';w.load(path);settle()
    previous=path.read_bytes()
    for semitones,bend in ((2.,0.),(-2.,2.)):
        points=((0.,0.),(.25,0.),(.5,semitones),(.75,0.),(1.,0.))
        w.creative.envelope_changed('pitch_curve',points)
        w.creative.bend_changed('pitch',2,bend*4)
        # Click immediately, without waiting for the pitch preview to finish.
        w.replace_button.click();settle()
        assert path.read_bytes()!=previous
        previous=path.read_bytes()
        saved,rate=sf.read(path,always_2d=True,dtype='float32')
        expected=w.result[0].copy()
        assert rate==w.result[1] and np.max(np.abs(saved-expected))<2/32768
        recipe=json.loads(path.with_suffix('.recipe.json').read_text(encoding='utf-8'))
        assert recipe['settings']['pitch_curve'][2][1]==semitones
        assert recipe['output_sha256']==file_hash(path)
    w.load(path);settle()
    assert np.array_equal(w.audio.samples,saved)
    assert all(point[1]==0 for point in w.current_settings().pitch_curve)
    assert not (w.target.folder/'pitched_002.wav').exists()


def test_undo_settings_reset_source_load_and_refresh(studio,clip,tmp_path):
    import soundfile as sf
    w,settle=studio;w.history.flush();w.history.entries.clear()
    w.controls['gain_db'].set_value(-3);w.controls['compression'].set_value(25);settle();w.history.flush()
    changed=w.current_settings()
    w.reset_button.click();settle();w.undo_change();settle()
    assert w.current_settings()==changed
    w.refresh_app();settle();w.undo_change();settle()
    assert w.current_settings().gain_db==0 and w.current_settings().compression==0
    other=tmp_path/'other.wav';sf.write(other,np.zeros((1000,1),np.float32),48000)
    w.load(other);settle();w.undo_change();settle()
    assert w.audio.path==clip.path and w.output_name.text()==clip.path.stem


def test_rename_is_undoable_with_metadata_and_name(studio,clip):
    w,settle=studio;w.history.flush()
    for i in range(w.source.list.count()):
        if w.source.list.item(i).data(Qt.ItemDataRole.UserRole)==str(clip.path):
            w.source.list.blockSignals(True);w.source.list.setCurrentRow(i);w.source.list.blockSignals(False);break
    w.creative.rename_selected(w.source,'renamed sound');settle()
    renamed=clip.path.with_name('renamed sound.wav')
    assert renamed.exists() and w.output_name.text()=='renamed sound'
    w.undo_change();settle()
    assert clip.path.exists() and not renamed.exists() and w.audio.path==clip.path
    assert w.clip_title.text()==clip.path.name and w.output_name.text()==clip.path.stem


def test_file_undo_refuses_external_changes_without_partial_deletion(clip,tmp_path):
    result=render(clip,Settings());path,change=export_with_undo(clip,Settings(),result,tmp_path,'generated',tmp_path/'backups')
    recipe=path.with_suffix('.recipe.json');original_recipe=recipe.read_bytes()
    path.write_bytes(b'changed externally')
    with pytest.raises(RuntimeError,match='changed outside'):change.restore_before()
    assert path.read_bytes()==b'changed externally' and recipe.read_bytes()==original_recipe


def test_failed_replace_rolls_back_wav_and_recipe(clip,tmp_path,monkeypatch):
    import studio_history
    settings=Settings();result=render(clip,settings)
    path,first=export_with_undo(clip,settings,result,tmp_path,'saved',tmp_path/'backups')
    before=(path.read_bytes(),path.with_suffix('.recipe.json').read_bytes())
    real=studio_history.os.replace;failed=[]
    def fail_recipe(src,dst):
        if Path(dst)==path.with_suffix('.recipe.json') and not failed:
            failed.append(True);raise OSError('simulated recipe failure')
        return real(src,dst)
    monkeypatch.setattr(studio_history.os,'replace',fail_recipe)
    settings=replace(settings,gain_db=-6)
    with pytest.raises(OSError,match='recipe failure'):
        export_with_undo(clip,settings,render(clip,settings),tmp_path,path.stem,tmp_path/'backups',replace_existing=True)
    assert (path.read_bytes(),path.with_suffix('.recipe.json').read_bytes())==before


def test_failed_generation_journal_leaves_no_untracked_output(clip,tmp_path,monkeypatch):
    from studio_history import FileChange
    def fail(self):raise OSError('journal write failed')
    monkeypatch.setattr(FileChange,'finish',fail)
    with pytest.raises(OSError,match='journal write'):
        export_with_undo(clip,Settings(),render(clip,Settings()),tmp_path,'new',tmp_path/'backups')
    assert not (tmp_path/'new 1.wav').exists() and not (tmp_path/'new 1.recipe.json').exists()


def test_ui_restore_failure_rolls_back_file_undo(clip,tmp_path):
    settings=Settings();result=render(clip,settings)
    path,change=export_with_undo(clip,settings,result,tmp_path,'new',tmp_path/'backups')
    before=(path.read_bytes(),path.with_suffix('.recipe.json').read_bytes())
    def fail():raise RuntimeError('UI restore failed')
    with pytest.raises(RuntimeError,match='UI restore'):
        change.restore_before(apply=fail)
    assert (path.read_bytes(),path.with_suffix('.recipe.json').read_bytes())==before


def test_sequence_and_queued_generation_undo(studio,clip):
    w,settle=studio;c=w.creative;w.history.flush()
    c.switch_mode(1);settle();w.history.flush()
    c.add_edit();settle();w.history.flush()
    c.append(clip,Settings());settle();w.history.flush()
    assert len(c.items)==2
    c.remove();settle();w.undo_change();settle()
    assert len(c.items)==2 and w.audio.assembly and len(w.audio.assembly['clips'])==2
    w.output_name.setText('queued');w.generate();w.undo_change();settle()
    assert not (w.target.folder/'queued 1.wav').exists() and not w.history.pending_undo
