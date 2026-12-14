"""Rapid presses and tap-and-drag must not be swallowed by pin reset handling."""
from dataclasses import replace
import pytest
from PySide6.QtCore import Qt,QPoint,QPointF,QEvent
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from test_wave_navigation import canvas


def setup_pin(w,mode):
    w.view_mode=mode
    if mode=='eq':
        w.settings=replace(w.settings,eq=(0,0,-6,0,0))
        def change(i,f,g,q):
            frequencies=list(w.settings.eq_frequencies);gains=list(w.settings.eq);widths=list(w.settings.eq_q)
            frequencies[i]=f;gains[i]=g;widths[i]=q
            w.settings=replace(w.settings,eq_frequencies=tuple(frequencies),eq=tuple(gains),eq_q=tuple(widths))
        w.bandChanged.connect(change)
        point=lambda:QPoint(round(w.frequency_x(w.settings.eq_frequencies[2])),round(w.gain_y(w.settings.eq[2])))
        value=lambda:w.settings.eq[2]
        neutral=0
    else:
        curve=list(getattr(w.settings,mode+'_curve'));curve[2]=(.5,.5 if mode=='volume' else 1)
        w.settings=replace(w.settings,**{mode+'_curve':tuple(curve)})
        point=lambda:w.point_xy(w.curve()[2]).toPoint()
        value=lambda:w.curve()[2][1]
        neutral=1 if mode=='volume' else 0
    return point,value,neutral


@pytest.mark.parametrize('mode',['eq','volume','pitch'])
def test_double_press_drag_moves_without_reset_and_next_drag_works(canvas,mode):
    w,_,_=canvas;point,value,neutral=setup_pin(w,mode)
    # Reproduce the second press delivered as MouseButtonDblClick rather than
    # MouseButtonPress. Both a mouse and synthesized touchpad input use this path.
    QTest.mouseClick(w,Qt.MouseButton.LeftButton,pos=point())
    for _ in range(2):
        start=point();before=value()
        QTest.mouseDClick(w,Qt.MouseButton.LeftButton,pos=start)
        assert w.drag==('band' if mode=='eq' else 'envelope')
        end=start+QPoint(4,25)
        QTest.mouseMove(w,end)
        assert value()!=before and w.double_reset is None
        moved=value()
        QTest.mouseRelease(w,Qt.MouseButton.LeftButton,pos=end)
        assert w.drag is None and value()==moved and value()!=neutral
    QTest.mousePress(w,Qt.MouseButton.LeftButton,pos=point());before=value()
    end=point()+QPoint(0,-20);QTest.mouseMove(w,end)
    QTest.mouseRelease(w,Qt.MouseButton.LeftButton,pos=end)
    assert value()!=before and w.drag is None


@pytest.mark.parametrize('mode',['eq','volume','pitch'])
def test_stationary_double_click_resets_only_on_release(canvas,mode):
    w,_,_=canvas;point,value,neutral=setup_pin(w,mode)
    start=point();QTest.mouseDClick(w,Qt.MouseButton.LeftButton,pos=start)
    assert value()!=neutral
    QTest.mouseRelease(w,Qt.MouseButton.LeftButton,pos=start)
    assert value()==neutral and w.drag is None and w.double_reset is None


def test_double_press_on_different_eq_pin_selects_that_pin(canvas):
    w,_,_=canvas;setup_pin(w,'eq');w.selected=0
    start=QPoint(round(w.frequency_x(250)),round(w.gain_y(0)))
    QTest.mouseDClick(w,Qt.MouseButton.LeftButton,pos=start)
    assert w.selected==1 and w.drag=='band'
    end=start+QPoint(0,25);QTest.mouseMove(w,end)
    QTest.mouseRelease(w,Qt.MouseButton.LeftButton,pos=end)
    assert w.settings.eq[1]<0 and w.settings.eq[0]==0


@pytest.mark.parametrize('mode',['eq','volume','pitch'])
def test_right_double_click_does_not_change_or_arm_a_pin(canvas,mode):
    w,_,_=canvas;point,_,_=setup_pin(w,mode);before=w.settings
    QTest.mouseDClick(w,Qt.MouseButton.RightButton,pos=point())
    QTest.mouseRelease(w,Qt.MouseButton.RightButton,pos=point())
    assert w.settings==before and w.drag is None and w.double_reset is None


def pointer(w,kind,point,stamp):
    button=Qt.MouseButton.NoButton if kind==QEvent.Type.MouseMove else Qt.MouseButton.LeftButton
    held=Qt.MouseButton.NoButton if kind==QEvent.Type.MouseButtonRelease else Qt.MouseButton.LeftButton
    event=QMouseEvent(kind,QPointF(point),QPointF(w.mapToGlobal(point)),button,held,Qt.KeyboardModifier.NoModifier)
    event.setTimestamp(stamp);QApplication.sendEvent(w,event)


@pytest.mark.parametrize('drift',[QPoint(0,0),QPoint(8,7),QPoint(-8,-7),QPoint(16,0)])
def test_two_plain_clicks_with_drift_reset_without_native_double_click(canvas,drift):
    w,_,_=canvas;point,value,_=setup_pin(w,'eq');start=point()
    for stamp,pos in ((1000,start),(1100,start+drift)):
        pointer(w,QEvent.Type.MouseButtonPress,pos,stamp)
        pointer(w,QEvent.Type.MouseButtonRelease,pos,stamp+25)
    assert value()==0 and w.settings.eq_frequencies[2]==1000 and w.drag is None


def test_diagonal_release_jitter_does_not_cancel_double_click(canvas):
    w,_,_=canvas;point,value,_=setup_pin(w,'eq');start=point()
    QTest.mouseDClick(w,Qt.MouseButton.LeftButton,pos=start)
    end=start+QPoint(7,7)
    QTest.mouseMove(w,end);QTest.mouseRelease(w,Qt.MouseButton.LeftButton,pos=end)
    assert value()==0


def test_real_drag_then_nearby_click_is_not_a_double_click(canvas):
    w,_,_=canvas;point,value,_=setup_pin(w,'eq');start=point()
    pointer(w,QEvent.Type.MouseButtonPress,start,1000)
    pointer(w,QEvent.Type.MouseMove,start+QPoint(0,30),1020)
    pointer(w,QEvent.Type.MouseMove,start,1040)
    pointer(w,QEvent.Type.MouseButtonRelease,start,1060)
    assert w.last_pin_click is None
    pointer(w,QEvent.Type.MouseButtonPress,start,1100)
    pointer(w,QEvent.Type.MouseButtonRelease,start,1120)
    assert value()!=0


def test_slow_clicks_do_not_reset(canvas):
    w,_,_=canvas;point,value,_=setup_pin(w,'eq');start=point()
    for stamp in (1000,1000+QApplication.doubleClickInterval()+1):
        pointer(w,QEvent.Type.MouseButtonPress,start,stamp)
        pointer(w,QEvent.Type.MouseButtonRelease,start,stamp+1)
    assert value()!=0


@pytest.mark.parametrize('edge',['left','right','cut'])
def test_visible_pin_rim_outside_graph_accepts_double_click(canvas,edge):
    from audio_engine import EQ_CUT
    w,_,_=canvas;setup_pin(w,'eq')
    frequencies=list(w.settings.eq_frequencies);gains=list(w.settings.eq)
    frequencies[2]=20 if edge=='left' else (w.max_frequency() if edge=='right' else 1000)
    gains[2]=EQ_CUT if edge=='cut' else -6
    w.settings=replace(w.settings,eq_frequencies=tuple(frequencies),eq=tuple(gains))
    start=QPoint(round(w.frequency_x(frequencies[2])),round(w.gain_y(gains[2])))
    start+=QPoint(-4,0) if edge=='left' else (QPoint(4,0) if edge=='right' else QPoint(0,4))
    QTest.mouseDClick(w,Qt.MouseButton.LeftButton,pos=start)
    assert w.drag=='band' and w.selected==2
    QTest.mouseRelease(w,Qt.MouseButton.LeftButton,pos=start)
    assert w.settings.eq[2]==0 and w.settings.eq_frequencies[2]==1000
