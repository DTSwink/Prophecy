"""Overview scrubbing must never accidentally move the trim selection."""
from dataclasses import replace
import numpy as np
import pytest
from PySide6.QtCore import Qt,QPoint
from PySide6.QtTest import QTest
from audio_engine import Settings
from visual_audio import analyze
from test_wave_navigation import canvas


@pytest.mark.parametrize('mode',['eq','volume','pitch'])
@pytest.mark.parametrize('original',[False,True])
def test_trim_bar_scrubs_and_crosses_handles_without_changing_bounds(canvas,mode,original):
    w,data,rate=canvas;w.view_mode=mode;settings=Settings(start=9,end=2)
    processed=np.r_[data[9*rate:],data[:2*rate]]
    w.set_trim(9,2);w.set_result(analyze(processed,rate),settings,processed,rate)
    w.original_view=original
    selected=data if original else processed
    playback_mode='original' if original else 'processed'
    w.show_playback(selected,rate,0,playback_mode,paused=True)
    seeks=[];changes=[]
    w.trimChanged.connect(lambda a,b:changes.append((a,b)))
    def seek(seconds):
        seeks.append(seconds)
        w.show_playback(selected,rate,min(len(selected)-1,round(seconds*rate)),playback_mode,paused=True)
    w.seekRequested.connect(seek)
    _,_,rect=w.geometry_parts()
    def point(second):return QPoint(round(w.xpos(second)),round(rect.center().y()))
    QTest.mousePress(w,Qt.MouseButton.LeftButton,pos=point(10))
    assert w.drag=='trim_scrub'
    for second in (11,9,2,1):QTest.mouseMove(w,point(second))
    QTest.mouseRelease(w,Qt.MouseButton.LeftButton,pos=point(1))
    assert not changes and (w.start,w.end)==(9,2) and w.paused
    assert seeks[-1]==pytest.approx(1 if original else 4,abs=.02)
    assert w.source_cursor==pytest.approx(1,abs=.02)
    # A fresh click directly on IN is still a trim drag, with the wider grip.
    QTest.mousePress(w,Qt.MouseButton.LeftButton,pos=point(9))
    assert w.drag=='start'
    QTest.mouseMove(w,point(8));QTest.mouseRelease(w,Qt.MouseButton.LeftButton,pos=point(8))
    assert changes and w.start==pytest.approx(8,abs=.02)
    assert w.TRIM_HANDLE_WIDTH==9 and w.TRIM_HANDLE_HIT>=w.TRIM_HANDLE_WIDTH/2


def test_equal_trim_handles_remain_selectable_and_elsewhere_seeks(canvas):
    w,data,rate=canvas;w.set_trim(5,5)
    _,_,rect=w.geometry_parts();y=round(rect.center().y())
    def click(second):QTest.mouseClick(w,Qt.MouseButton.LeftButton,pos=QPoint(round(w.xpos(second)),y))
    click(5);first=w.last_trim
    w.set_trim(5,5);click(5);assert w.last_trim!=first
    changes=[];seeks=[]
    w.trimChanged.connect(lambda *args:changes.append(args));w.seekRequested.connect(seeks.append)
    click(7)
    assert seeks and not changes
