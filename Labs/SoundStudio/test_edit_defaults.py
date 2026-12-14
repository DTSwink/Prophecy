from pathlib import Path
import json
import pytest
from PySide6.QtCore import Qt,QPoint
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from test_creative import studio,clip
from saved_rename import perform_renames,adopt_renames
from studio_history import creation_time


def test_new_edit_and_resets_use_requested_defaults(studio):
    w,settle=studio;s=w.current_settings()
    assert s.fade_in_ms==s.fade_out_ms==20 and s.clean_mode=='voice' and not s.clean
    w.controls['fade_in_ms'].set_value(91);w.controls['fade_out_ms'].set_value(82)
    w.clean_mode.setCurrentIndex(w.clean_mode.findData('hiss'));settle()
    w.reset_all();settle();s=w.current_settings()
    assert s.fade_in_ms==s.fade_out_ms==20 and s.clean_mode=='voice'
    assert w.original_settings().fade_in_ms==w.original_settings().fade_out_ms==0


@pytest.mark.parametrize('field',['output_name','source_search','gain'])
def test_click_outside_entry_blurs_and_space_returns_to_transport(studio,field):
    w,settle=studio
    editor=w.output_name if field=='output_name' else w.source.search if field=='source_search' else w.controls['gain_db'].spin.lineEdit()
    editor.setFocus();editor.selectAll();QApplication.processEvents()
    QTest.mouseClick(w.clip_title,Qt.MouseButton.LeftButton)
    assert not editor.hasFocus() and not editor.hasSelectedText()
    calls=[];w.toggle_play=lambda:calls.append(True)
    QTest.keyClick(w.windowHandle(),Qt.Key.Key_Space)
    assert calls==[True]


def test_enter_commits_numeric_edit_and_releases_focus(studio):
    w,settle=studio;spin=w.controls['gain_db'].spin
    spin.setFocus();spin.lineEdit().selectAll();QTest.keyClicks(spin.lineEdit(),'3.5')
    QTest.keyClick(spin.lineEdit(),Qt.Key.Key_Return);settle()
    assert spin.value()==3.5 and not spin.hasFocus() and not spin.lineEdit().hasFocus()


def test_enter_generates_then_releases_name_focus(studio):
    w,settle=studio;w.output_name.setText('enter test');w.output_name.setFocus()
    QTest.keyClick(w.output_name,Qt.Key.Key_Return);settle()
    assert (w.target.folder/'enter test 1.wav').exists() and not w.output_name.hasFocus()


def test_batch_rename_refresh_adoption_and_undo(studio):
    w,settle=studio;w.output_name.setText('medium kick 1');w.generate();settle()
    old=w.target.folder/'medium kick 1.wav';new=w.target.folder/'kick medium 1.wav'
    recipe=old.with_suffix('.recipe.json');before=(old.read_bytes(),recipe.read_bytes(),creation_time(old))
    w.load(old);settle();w.history.flush()
    w.target.write_orders({w.target.order_key():[old.name]})
    change=perform_renames([(old,new)],w.state_dir)
    assert not old.exists() and new.read_bytes()==before[0] and creation_time(new)==before[2]
    assert json.loads(new.with_suffix('.recipe.json').read_text(encoding='utf-8'))['output']==new.name
    w.refresh_app();settle()
    assert w.audio.path==new and w.output_name.text()==new.stem and w.clip_title.text()==new.name
    assert not (w.state_dir/'external-rename.json').exists()
    w.undo_change();settle()
    assert (old.read_bytes(),recipe.read_bytes(),creation_time(old))==before and not new.exists()
    assert w.audio.path==old and w.output_name.text()==old.stem


def test_batch_conflict_moves_nothing(studio):
    w,settle=studio;w.output_name.setText('light hook 1');w.generate();settle()
    old=w.target.folder/'light hook 1.wav';new=w.target.folder/'hook light 1.wav'
    new.write_bytes(b'external existing sound');before=old.read_bytes()
    with pytest.raises(ValueError,match='occupied'):perform_renames([(old,new)],w.state_dir)
    assert old.read_bytes()==before and new.read_bytes()==b'external existing sound'
