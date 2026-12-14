from dataclasses import replace
import numpy as np
import pytest
from PySide6.QtCore import Qt,QPoint,QPointF
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from audio_engine import Settings,RenderCache,render
from creative_audio import envelope_values,volume_envelope,pitch_envelope
from test_creative import studio,clip
from test_wave_navigation import wheel,canvas


@pytest.mark.parametrize('mode',['pitch','volume'])
@pytest.mark.parametrize('index,offset',[(0,(-4,0)),(4,(4,0)),(2,(0,-4)),(2,(0,4))])
def test_wheel_hits_entire_boundary_pin(canvas,mode,index,offset):
    w,_,_=canvas;w.view_mode=mode
    points=list(getattr(w.settings,mode+'_curve'))
    low,high=(0,2) if mode=='volume' else (-24/7,24/7)
    if offset[1]:points[index]=(points[index][0],high if offset[1]<0 else low)
    w.settings=replace(w.settings,**{mode+'_curve':tuple(points)})
    pos=w.point_xy(points[index]).toPoint()+QPoint(*offset)
    rect,_,_=w.geometry_parts();assert not rect.contains(QPointF(pos))
    changes=[];w.curvatureChanged.connect(lambda *args:changes.append(args))
    before=w.settings;zoom=w.view_seconds
    wheel(w,pos,2)
    assert changes==[(mode,index,2.)]
    assert w.settings==before and w.view_seconds==zoom
    event=QWheelEvent(QPointF(pos),QPointF(w.mapToGlobal(pos)),QPoint(0,-30),QPoint(),
                      Qt.MouseButton.NoButton,Qt.KeyboardModifier.NoModifier,Qt.ScrollPhase.ScrollUpdate,False)
    QApplication.sendEvent(w,event)
    assert event.isAccepted() and changes[-1]==(mode,index,-.5)


@pytest.mark.parametrize('mode',['pitch','volume'])
def test_boundary_wheel_updates_visible_curve_immediately(studio,mode):
    w,settle=studio;c=w.creative;w.player.volume=0
    c.select_view(mode)
    slider=c.envelope_knobs[4][2];slider.setValue(70 if mode=='pitch' else 25)
    settle();before=w.current_settings();points=getattr(before,mode+'_curve')
    positions=np.linspace(.75,1,51)
    old=envelope_values(points,positions,getattr(before,mode+'_bend'))
    pos=w.wave.point_xy(points[4]).toPoint()+QPoint(4,0)
    wheel(w.wave,pos,4)
    # This must update before the asynchronous audio render finishes.
    assert getattr(w.wave.settings,mode+'_bend')[4]==1.
    assert getattr(w.current_settings(),mode+'_curve')==points
    new=envelope_values(points,positions,getattr(w.wave.settings,mode+'_bend'))
    assert np.max(np.abs(new-old))>.05
    assert 'Curve 4 → 5: +1.00' in w.wave.curve_hint()
    settle();c.reset_view();settle()
    wheel(w.wave,w.wave.point_xy(c.volume_curve[0] if mode=='volume' else c.pitch_curve[0]).toPoint(),1)
    assert getattr(w.wave.settings,mode+'_bend')[1]==.25
    assert 'flat segment' in w.wave.curve_hint()
    assert getattr(w.current_settings(),mode+'_curve')==getattr(Settings(),mode+'_curve')
    settle()


def test_curve_preserves_nodes_monotonicity_and_neutral_audio():
    points=((0,0),(.25,1),(.5,.2),(.75,.8),(1,0))
    positions=np.linspace(0,1,401)
    for amount in (-4,0,4):
        values=envelope_values(points,positions,(amount,)*5)
        assert np.allclose(values[::100],np.array(points)[:,1])
        assert np.all(np.diff(values[:101])>=0)
        assert np.all(np.diff(values[100:201])<=0)
    early=envelope_values(points,np.array([.125]),(0,-4,0,0,0))[0]
    late=envelope_values(points,np.array([.125]),(0,4,0,0,0))[0]
    assert early>.99 and late<.01
    samples=np.ones((256,1),np.float32)
    assert volume_envelope(samples,Settings().volume_curve,(4,)*5) is samples
    assert pitch_envelope(samples,48000,Settings().pitch_curve,bend=(4,)*5) is samples


def test_wheels_adjust_incoming_curves_reset_and_undo(studio):
    w,settle=studio;c=w.creative
    for mode in ('volume','pitch'):
        c.select_view(mode);settle();w.history.flush()
        position,value,slider=c.envelope_knobs[2]
        slider.setValue(120 if mode=='pitch' else 25);settle();w.history.flush()
        before=w.current_settings()
        wheel(slider,slider.rect().center(),3);settle();w.history.flush()
        assert getattr(w.current_settings(),mode+'_bend')[2]==.75
        assert getattr(w.current_settings(),mode+'_curve')==getattr(before,mode+'_curve')
        w.undo_change();settle();assert w.current_settings()==before
        point=w.wave.point_xy(c.pitch_curve[2] if mode=='pitch' else c.volume_curve[2]).toPoint()
        wheel(w.wave,point,-2);settle()
        assert getattr(w.current_settings(),mode+'_bend')[2]==-.5
        c.envelope_resets[2].click();settle()
        assert getattr(w.current_settings(),mode+'_bend')[2]==0
    c.select_view('pitch')
    slider=c.envelope_knobs[2][2];slider.setValue(slider.maximum())
    assert w.current_settings().pitch_curve[2][1]==pytest.approx(24/7)
    c.select_view('eq');old=w.eq_widths[2].value();gain=w.eq_spins[2].value()
    wheel(w.eq_sliders[2],w.eq_sliders[2].rect().center(),2);settle()
    assert w.eq_widths[2].value()==pytest.approx(old+.2) and w.eq_spins[2].value()==gain


def test_curve_changes_render_and_pitch_cache(clip):
    cache=RenderCache();base=Settings(subtype='FLOAT')
    volume=replace(base,volume_curve=((0,1),(.25,.1),(.5,.7),(.75,.2),(1,1)))
    a=render(clip,volume,cache=cache)[0]
    b=render(clip,replace(volume,volume_bend=(0,3,-3,2,-2)),cache=cache)[0]
    assert a.shape==b.shape and np.max(np.abs(a-b))>.001
    pitch=replace(base,pitch_curve=((0,0),(.25,2),(.5,-2),(.75,1),(1,0)))
    a=render(clip,pitch,cache=cache)[0]
    bent=replace(pitch,pitch_bend=(0,3,-3,2,-2))
    b=render(clip,bent,cache=cache)[0]
    assert a.shape==b.shape and np.max(np.abs(a-b))>.001
    assert np.array_equal(b,render(clip,bent,cache=cache)[0])
