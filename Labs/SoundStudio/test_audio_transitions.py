"""Signal-level tests of the actual callback, including delayed trim delivery."""
from types import SimpleNamespace
from dataclasses import replace
import numpy as np
import pytest
import sounddevice as sd
from audio_player import Player
from audio_engine import Settings
from source_timeline import SourceTimeline


@pytest.fixture
def playback(monkeypatch):
    class Stream:
        def __init__(self,**kwargs):self.callback=kwargs['callback'];self.active=False;self.time=0.
        def start(self):self.active=True
        def abort(self):self.active=False
        def close(self):pass
    monkeypatch.setattr(sd,'OutputStream',Stream)
    p=Player()
    def step(frames=128):
        output=np.empty((frames,2),np.float32)
        p.stream.callback(output,frames,SimpleNamespace(outputBufferDacTime=p.stream.time),SimpleNamespace(output_underflow=False))
        p.stream.time+=frames/p.rate
        return output[:,0]
    yield p,step
    p.stop()


def test_trim_update_keeps_callback_source_phase_after_delivery_delay(playback):
    p,step=playback;rate=48000
    source=(.2*np.sin(2*np.pi*997*np.arange(rate*2)/rate))[:,None].astype(np.float32)
    old=SourceTimeline(2,Settings(end=2),rate)
    p.play(source,rate,.7,timeline=old,mode='processed');stream=p.stream
    for _ in range(4):step()
    # New render arrives later; position is derived from the callback's next
    # sample, never an earlier GUI/DAC snapshot that would replay a few ms.
    settings=Settings(start=.3,end=1.8);new=SourceTimeline(2,settings,rate)
    p.replace_samples(source[int(.3*rate):int(1.8*rate)],rate,timeline=new,mode='processed',preserve_source=True)
    start=p.index;actual=np.concatenate([step() for _ in range(8)])
    assert np.max(np.abs(actual-source[start:start+len(actual),0]))<1e-6
    assert p.stream is stream and p.timeline is new and p.transition is None


def test_wrap_remap_preserves_phase_across_source_zero(playback):
    p,step=playback;rate=48000
    source=(.1*np.sin(2*np.pi*400*np.arange(rate)/rate))[:,None].astype(np.float32)
    old=SourceTimeline(1,Settings(start=.8,end=.3),rate)
    p.play(np.r_[source[38400:],source[:14400]],rate,.23,timeline=old,mode='processed')
    new=SourceTimeline(1,Settings(start=.7,end=.25),rate)
    expected_index=round(old.source_position(p.index/rate)*rate)
    p.replace_samples(np.r_[source[33600:],source[:12000]],rate,timeline=new,mode='processed',preserve_source=True)
    actual=np.concatenate([step() for _ in range(6)])
    assert np.allclose(actual,source[expected_index:expected_index+len(actual),0],atol=1e-6)


def test_discontinuous_changes_crossfade_and_coalesce_without_clipping(playback):
    p,step=playback;rate=48000
    a=np.full((rate,1),.8,np.float32);b=-a;c=a*.5
    p.play(a,rate);stream=p.stream;step()
    p.replace_samples(b,rate)
    chunks=[step(64)]
    # A newer drag result replaces the pending request; it cannot reset an
    # in-progress fade or create a one-sample discontinuity.
    p.replace_samples(a,rate);p.replace_samples(c,rate)
    chunks.extend(step(64) for _ in range(20))
    actual=np.concatenate([np.array([.8],np.float32),*chunks])
    assert abs(actual[1]-.8)<1e-6
    assert np.max(np.abs(np.diff(actual)))<.006
    assert np.max(np.abs(actual))<=.800001 and abs(actual[-1]-.4)<1e-6
    assert p.stream is stream and p.samples is c
    assert np.all(a==.8) and np.all(b==-.8) and np.all(c==.4)


def test_paused_trim_remap_with_rate_change_stays_paused(playback):
    p,step=playback
    old=SourceTimeline(2,Settings(),24000)
    p.play(np.zeros((48000,1),np.float32),24000,.7,paused=True,timeline=old)
    new=SourceTimeline(2,Settings(start=.2,end=1.8),24000)
    p.replace_samples(np.zeros((76800,1),np.float32),48000,timeline=new,preserve_source=True)
    assert p.paused and p.stream is None and p.position()==pytest.approx(.5)


@pytest.mark.parametrize('frames',[64,127,256,1024,4096])
def test_loop_seam_smooth_exact_period_independent_of_callback_frames(playback,frames):
    p,step=playback;rate=48000
    # A deliberately mismatched stereo selection, including a non-block-aligned end.
    samples=np.linspace(-.7,.6,3071,dtype=np.float32)[:,None]
    before=samples.copy();p.play(samples,rate)
    output=np.concatenate([step(frames) for _ in range((len(samples)*4+frames-1)//frames)])
    for boundary in (len(samples),len(samples)*2,len(samples)*3):
        assert output[boundary]==output[boundary-1]
        assert np.max(np.abs(np.diff(output[boundary-150:boundary+150])))<.012
    assert np.array_equal(output[:len(samples)],output[len(samples):2*len(samples)])
    assert np.array_equal(samples,before) and len(p.samples)==3071
    assert np.max(abs(output))<=np.max(abs(samples))
    # The middle stays sample-exact; this is a preview seam, not whole-clip processing.
    assert np.array_equal(output[144:len(samples)-144],samples[144:-144,0])


def test_nonloop_playback_and_matching_constant_edges_remain_exact(playback):
    p,step=playback;source=np.linspace(-.4,.6,2000,dtype=np.float32)[:,None]
    p.loop=False;p.play(source,48000)
    assert np.array_equal(step(1024),source[:1024,0])
    p.loop=True;constant=np.full((31,1),.5,np.float32);p.play(constant,48000)
    assert np.all(step(1024)==.5)


def test_loop_edges_keep_stereo_and_submillisecond_clips_bounded(playback):
    p,step=playback
    for count in (1,2,3,7,24,1000):
        mono=np.linspace(-.7,.6,count,dtype=np.float32)
        samples=np.column_stack((mono,mono*.5))
        p.play(samples,48000)
        output,index,_=p.read_block(samples,0,3001)
        assert np.isfinite(output).all() and np.max(abs(output))<=.700001
        assert np.array_equal(output[:,1],output[:,0]*.5)
        assert (index%count)==3001%count
