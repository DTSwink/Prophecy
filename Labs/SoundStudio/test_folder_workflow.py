from pathlib import Path
from dataclasses import replace
import os
import time
import numpy as np
import pytest
import soundfile as sf
from PySide6.QtCore import Qt,QModelIndex,QPoint,QPointF,QEvent
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from app import FolderPane
from audio_engine import Settings,render
from studio_history import export_with_undo,creation_time,restore_creation_time
from test_creative import studio,clip


def names(pane):return [p.name for p in pane.files]


def reorder(pane,source,destination):
    # Exercise Qt's actual InternalMove model and the drop completion signals.
    pane.list.orderAboutToChange.emit()
    assert pane.list.model().moveRows(QModelIndex(),source,1,QModelIndex(),destination)
    pane.list.orderChanged.emit()


def add_sounds(root):
    root.mkdir(exist_ok=True)
    for index,name in enumerate(('a.wav','hidden.wav','b.wav','c.wav')):
        path=root/name;sf.write(path,np.zeros(1000),48000)
        restore_creation_time(path,1_600_000_000_000_000_000+index*1_000_000_000)


def pointer_event(viewport,kind,point):
    release=kind==QEvent.Type.MouseButtonRelease
    event=QMouseEvent(kind,QPointF(point),QPointF(viewport.mapToGlobal(point)),
                      Qt.MouseButton.LeftButton if release else Qt.MouseButton.NoButton,
                      Qt.MouseButton.NoButton if release else Qt.MouseButton.LeftButton,
                      Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(viewport,event)


@pytest.mark.parametrize('destination',['above-window','below-window','beside-row'])
def test_captured_drag_accepts_window_overshoot_and_row_halves(tmp_path,destination):
    app=QApplication.instance() or QApplication([]);root=tmp_path/'sounds';add_sounds(root)
    pane=FolderPane('test',root,True,tmp_path/'order.json');pane.resize(400,600);pane.show();app.processEvents()
    sounds=pane.list;viewport=sounds.viewport();loaded=[];pane.chosen.connect(loaded.append)
    source=3 if destination=='above-window' else 0
    start=sounds.visualItemRect(sounds.item(source)).center()
    if destination=='above-window':end=QPoint(-1000,-1000);expected=['c.wav','a.wav','hidden.wav','b.wav']
    elif destination=='below-window':end=QPoint(2000,2000);expected=['hidden.wav','b.wav','c.wav','a.wav']
    else:
        end=QPoint(2000,sounds.visualItemRect(sounds.item(2)).bottom()-2)
        expected=['hidden.wav','b.wav','a.wav','c.wav']
    try:
        QTest.mousePress(viewport,Qt.MouseButton.LeftButton,pos=start)
        pointer_event(viewport,QEvent.Type.MouseMove,end)
        assert sounds.drag_active and sounds.drag_scroll.isActive() and sounds.drop_row is not None
        pointer_event(viewport,QEvent.Type.MouseButtonRelease,end)
        assert names(pane)==expected and not loaded
        assert not sounds.drag_active and not sounds.drag_scroll.isActive()
        pane.refresh();assert names(pane)==expected
    finally:pane.close();app.processEvents()


def test_drag_escape_cancels_and_edge_hover_scrolls(tmp_path):
    app=QApplication.instance() or QApplication([]);root=tmp_path/'sounds';root.mkdir()
    for i in range(60):sf.write(root/f'{i:02d}.wav',np.zeros(10),48000)
    pane=FolderPane('test',root,True,tmp_path/'order.json');pane.resize(400,600);pane.show();app.processEvents()
    sounds=pane.list;viewport=sounds.viewport();original=names(pane)
    try:
        QTest.mousePress(viewport,Qt.MouseButton.LeftButton,pos=sounds.visualItemRect(sounds.item(0)).center())
        end=QPoint(viewport.width()+300,viewport.height()-4)
        pointer_event(viewport,QEvent.Type.MouseMove,end)
        before=sounds.verticalScrollBar().value()
        for _ in range(6):sounds.scroll_drag()
        assert sounds.verticalScrollBar().value()>before
        QTest.keyClick(sounds,Qt.Key.Key_Escape)
        pointer_event(viewport,QEvent.Type.MouseButtonRelease,end)
        assert names(pane)==original and not sounds.drag_active and not sounds.drag_scroll.isActive()
        assert not (tmp_path/'order.json').exists()
    finally:pane.close();app.processEvents()


def test_manual_order_persists_filters_new_files_and_folder_scope(tmp_path):
    app=QApplication.instance() or QApplication([])
    root=tmp_path/'sounds';add_sounds(root)
    state=tmp_path/'order.json';pane=FolderPane('test',root,True,state)
    try:
        assert names(pane)==['a.wav','hidden.wav','b.wav','c.wav']
        reorder(pane,3,0)
        assert names(pane)==['c.wav','a.wav','hidden.wav','b.wav']
        pane.refresh();assert names(pane)[0]=='c.wav'
        second=FolderPane('test',root,True,state)
        assert names(second)==names(pane);second.close()
        pane.search.setText('a.wav');assert pane.list.count()==1
        pane.search.clear()
        # Filter out the middle entry, then move the last visible item first.
        pane.search.setText('');pane.list.takeItem(2)
        reorder(pane,2,0)
        pane.filter()
        assert names(pane)==['b.wav','c.wav','hidden.wav','a.wav']
        sf.write(root/'new.wav',np.zeros(1000),48000);pane.refresh()
        assert names(pane)[-1]=='new.wav'
        other=tmp_path/'other';add_sounds(other);pane.folder=other;pane.refresh()
        assert names(pane)==['a.wav','hidden.wav','b.wav','c.wav']
    finally:pane.close();app.processEvents()


@pytest.mark.skipif(os.name!='nt',reason='Windows creation time')
def test_replace_and_undo_keep_creation_time_and_order(clip,tmp_path):
    app=QApplication.instance() or QApplication([])
    target=tmp_path/'mixes';target.mkdir();s=Settings()
    path,first=export_with_undo(clip,s,render(clip,s),target,'first',tmp_path/'undo')
    second,_=export_with_undo(clip,s,render(clip,s),target,'second',tmp_path/'undo')
    restore_creation_time(path,1_600_000_000_000_000_000)
    restore_creation_time(second,1_600_000_001_000_000_000)
    before=creation_time(path);original=path.read_bytes()
    changed=replace(s,gain_db=-6)
    _,change=export_with_undo(clip,changed,render(clip,changed),target,path.stem,tmp_path/'undo',replace_existing=True)
    pane=FolderPane('mixes',target,True)
    try:
        assert creation_time(path)==before and path.read_bytes()!=original
        assert names(pane)==['first 1.wav','second 1.wav']
        change.restore_before();pane.refresh()
        assert creation_time(path)==before and path.read_bytes()==original
        assert names(pane)==['first 1.wav','second 1.wav']
    finally:pane.close();app.processEvents()


def test_drag_order_undo_refresh_and_rename(studio):
    w,settle=studio;pane=w.target
    for name in ('first','second','third'):
        w.output_name.setText(name);w.generate();settle()
    w.history.flush();original=names(pane)
    reorder(pane,2,0);w.history.flush();assert names(pane)==['third 1.wav','first 1.wav','second 1.wav']
    w.refresh_app();settle();pane=w.target
    assert names(pane)==['third 1.wav','first 1.wav','second 1.wav']
    w.undo_change();settle();assert names(pane)==original
    reorder(pane,2,0);w.history.flush();pane.list.setCurrentRow(0)
    w.creative.rename_selected(pane,'renamed');settle()
    assert names(pane)==['renamed.wav','first 1.wav','second 1.wav']
    w.undo_change();settle();assert names(pane)==['third 1.wav','first 1.wav','second 1.wav']


@pytest.mark.parametrize('previous',['stopped','processed','original','paused'])
@pytest.mark.parametrize('loop',[False,True])
def test_double_click_loads_new_sound_and_keeps_loop(studio,clip,tmp_path,previous,loop):
    w,settle=studio;w.player.volume=0
    other=w.target.folder/'next.wav'
    sf.write(other,.01*np.sin(2*np.pi*220*np.arange(24000)/48000),48000)
    w.target.refresh()
    if previous!='stopped':
        w.start_audition('original' if previous=='original' else 'processed')
        if previous=='paused':w.toggle_play()
    w.loop.setChecked(loop);w.controls['gain_db'].set_value(-8);settle()
    # Selection alone must not interrupt or load: it is also the drag gesture.
    item=w.target.list.item(0);point=w.target.list.visualItemRect(item).center()
    QTest.mouseClick(w.target.list.viewport(),Qt.MouseButton.LeftButton,pos=point)
    assert w.audio.path==clip.path
    QTest.mouseDClick(w.target.list.viewport(),Qt.MouseButton.LeftButton,pos=point);settle()
    assert w.audio.path==other and w.play_mode=='processed' and not w.player.paused
    assert w.loop.isChecked()==loop and w.player.loop==loop and w.current_settings().gain_db==0
    if loop:
        QTest.qWait(650)
        assert w.player.stream is not None and not w.player.finished and w.player.position()<w.audio.duration
    else:
        QTest.qWait(750)
        assert w.play_mode is None and w.player.stream is None
    # Same behavior in the source pane, with the transport playing or stopped.
    for i in range(w.source.list.count()):
        item=w.source.list.item(i)
        if item.data(Qt.ItemDataRole.UserRole)==str(clip.path):break
    point=w.source.list.visualItemRect(item).center()
    QTest.mouseClick(w.source.list.viewport(),Qt.MouseButton.LeftButton,pos=point)
    assert w.audio.path==other
    QTest.mouseDClick(w.source.list.viewport(),Qt.MouseButton.LeftButton,pos=point);settle()
    assert w.audio.path==clip.path and w.play_mode=='processed' and not w.player.paused and w.player.loop==loop
