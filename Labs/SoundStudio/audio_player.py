"""Continuous preview transport; buffer transitions never alter exported audio."""
from collections import deque
import math
import weakref
import numpy as np
import sounddevice as sd
from scipy.signal import resample_poly


class Player:
    def __init__(self):
        self.stream=None;self.samples=None;self.index=0;self.rate=48000
        self.volume=1.;self.loop=True;self.finished=False;self.underflow=False;self.paused=False
        self.timeline=None;self.mode=None
        self.anchors=deque(maxlen=128);self.updates=deque(maxlen=1);self.seek_requests=deque(maxlen=1)
        self.transition=None
        self.loop_edges={}

    def snapshot_state(self):
        try:return self.samples,self.rate,self.seek_requests[-1],self.timeline,self.mode
        except IndexError:pass
        if not self.stream or self.paused or not self.anchors:
            return self.samples,self.rate,self.index,self.timeline,self.mode
        now=self.stream.time;anchors=list(self.anchors);anchor=anchors[0]
        for candidate in anchors:
            if candidate[0]>now:break
            anchor=candidate
        when,start,samples,rate,timeline,mode=anchor
        index=start+max(0,round((now-when)*rate))
        index=index%len(samples) if self.loop else min(index,len(samples)-1)
        return samples,rate,index,timeline,mode

    def snapshot(self):return self.snapshot_state()[:3]

    def position(self):
        _,rate,index=self.snapshot()
        return index/rate

    @staticmethod
    def mapping_key(timeline):
        if timeline is None:return None
        s=timeline.settings
        return timeline.start,timeline.end,s.speed,s.reverse,s.granular,s.grain_length

    def update_index(self,update,index,old_timeline):
        samples,explicit,timeline,mode,preserve=update
        if explicit is not None:index=explicit
        elif preserve and old_timeline is not None and timeline is not None and self.mapping_key(old_timeline)!=self.mapping_key(timeline):
            index=round(timeline.output_position(old_timeline.source_position(index/self.rate))*self.rate)
        return max(0,min(index,len(samples)-1))

    def close_stream(self):
        if self.stream:
            self.stream.abort();self.stream.close();self.stream=None
        self.anchors.clear();self.seek_requests.clear();self.updates.clear()
        self.transition=None;self.finished=False

    def stop(self):
        self.close_stream();self.samples=None;self.index=0;self.paused=False;self.loop_edges.clear()

    def pause(self):
        samples,rate,index,timeline,mode=self.snapshot_state()
        try:
            update=self.updates[-1]
            index=self.update_index(update,index,timeline)
            samples,_,timeline,mode,_=update
        except IndexError:pass
        self.close_stream()
        self.samples=samples;self.rate=rate;self.index=index;self.timeline=timeline;self.mode=mode;self.paused=True

    def resume(self):self.play(self.samples,self.rate,self.index/self.rate,timeline=self.timeline,mode=self.mode)

    def seek(self,seconds):
        index=round(min(max(0,seconds),(len(self.samples)-1)/self.rate)*self.rate)
        if self.paused:self.index=index
        elif self.stream and self.stream.active:
            self.seek_requests.append(index);self.finished=False
        else:self.play(self.samples,self.rate,index/self.rate,timeline=self.timeline,mode=self.mode)

    def replace_samples(self,samples,rate,seconds=None,timeline=None,mode=None,preserve_source=False):
        timeline=self.timeline if timeline is None else timeline
        mode=self.mode if mode is None else mode
        if self.stream:
            if rate!=self.rate:
                divisor=math.gcd(rate,self.rate)
                samples=resample_poly(samples,self.rate//divisor,rate//divisor,axis=0).astype(np.float32)
            self.prepare_loop(samples,self.rate)
            explicit=None if seconds is None else round(seconds*self.rate)
            self.updates.append((samples,explicit,timeline,mode,preserve_source))
        else:
            position=self.position() if seconds is None else seconds
            if seconds is None and preserve_source and self.timeline is not None and timeline is not None and self.mapping_key(self.timeline)!=self.mapping_key(timeline):
                position=timeline.output_position(self.timeline.source_position(position))
            self.play(samples,rate,position,self.paused,timeline,mode)
        return samples

    def prepare_loop(self,samples,rate):
        """A short, bounded bridge at the preview repeat seam; never edit source data.

        Keep every frame and the exact loop period. Both edges meet at their
        midpoint over at most 3 ms each, with zero slope at the join. Shared
        weights preserve stereo placement; convex blends cannot add a peak.
        """
        key=(id(samples),rate)
        cached=self.loop_edges.get(key)
        if cached is not None and cached[0]() is samples:return cached
        count=min(round(rate*.003),len(samples)//4)
        edges=None
        if count>=2 and not np.array_equal(samples[0],samples[-1]):
            t=np.linspace(0,1,count,dtype=np.float32)[:,None]
            weight=t*t*(3-2*t)
            middle=(samples[0]+samples[-1])*.5
            head=middle*(1-weight)+samples[:count]*weight
            tail=samples[-count:]*(1-weight)+middle*weight
            edges=(head,tail)
        # Keep the current buffer and a handful of coalesced edits, not the
        # complete history of rendered audio.
        if len(self.loop_edges)>=4:self.loop_edges.pop(next(iter(self.loop_edges)))
        self.loop_edges[key]=(weakref.ref(samples),edges)
        return self.loop_edges[key]

    def read_block(self,samples,index,frames):
        block=np.zeros((frames,2),np.float32);filled=0
        edges=self.prepare_loop(samples,self.rate)[1] if self.loop else None
        while filled<frames:
            if index>=len(samples):
                if self.loop:index=0
                else:break
            count=min(len(samples)-index,frames-filled)
            block[filled:filled+count]=samples[index:index+count]
            if edges is not None:
                head,tail=edges;width=len(head)
                stop=min(index+count,width)
                if index<stop:block[filled:filled+stop-index]=head[index:stop]
                start=max(index,len(samples)-width);stop=index+count
                if start<stop:
                    block[filled+start-index:filled+count]=tail[start-(len(samples)-width):stop-(len(samples)-width)]
            filled+=count;index+=count
        return block,index,filled<frames or (not self.loop and index>=len(samples))

    def play(self,samples,rate,seconds=0,paused=False,timeline=None,mode=None):
        self.close_stream();self.samples=samples;self.rate=rate
        self.index=min(len(samples)-1,max(0,round(seconds*rate)))
        self.timeline=timeline;self.mode=mode;self.paused=paused;self.underflow=False
        self.prepare_loop(samples,rate)
        if paused:return
        length=max(2,round(rate*.010))
        t=np.linspace(0,1,length,dtype=np.float32)
        self.fade=(t*t*(3-2*t))[:,None]

        def callback(outdata,frames,timing,status):
            if status.output_underflow:self.underflow=True
            if self.loop:self.index%=len(self.samples)
            # Never restart a fade halfway through. Coalesce new edits until the
            # current 10ms transition ends, then apply only the latest request.
            if self.transition is None:
                try:
                    update=self.updates.popleft()
                    old_samples,old_index=self.samples,self.index
                    index=self.update_index(update,self.index,self.timeline)
                    self.samples,_,self.timeline,self.mode,_=update
                    self.index=index
                    self.transition=(old_samples,old_index,0)
                except IndexError:pass
            try:
                self.index=min(len(self.samples)-1,self.seek_requests.popleft())
                self.anchors.clear();self.transition=None
            except IndexError:pass
            self.anchors.append((timing.outputBufferDacTime,self.index,self.samples,self.rate,self.timeline,self.mode))
            block,self.index,ended=self.read_block(self.samples,self.index,frames)
            if self.transition is not None:
                old,old_index,offset=self.transition
                count=min(frames,len(self.fade)-offset)
                previous,old_index,_=self.read_block(old,old_index,count)
                weight=self.fade[offset:offset+count]
                block[:count]=previous*(1-weight)+block[:count]*weight
                offset+=count
                self.transition=None if offset==len(self.fade) else (old,old_index,offset)
            outdata[:]=block*self.volume
            if ended and self.transition is None:raise sd.CallbackStop()

        def finished():self.finished=True
        self.stream=sd.OutputStream(samplerate=rate,channels=2,dtype='float32',callback=callback,
                                    finished_callback=finished,latency='low')
        self.stream.start()
