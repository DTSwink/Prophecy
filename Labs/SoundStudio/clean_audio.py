"""Local Antinode Clear Strong preset, isolated from the GUI process."""
from pathlib import Path
import json
import hashlib
import threading
import uuid
import atexit
import zipfile
import os
import subprocess
import sys
import tempfile
import time
import numpy as np

PRESET = 'Clear strong: ambience -24 dB, voice reverb -12 dB, voice 0 dB; Eco off.'


def plugin_path():
    config_path=Path(__file__).with_name('runtime.json')
    config=json.loads(config_path.read_text(encoding='utf-8')) if config_path.exists() else {}
    default=Path(os.environ.get('CommonProgramFiles',r'C:\Program Files\Common Files'))/'VST3'/'Clear.vst3'
    path=Path(config.get('clear_plugin',default))
    if not path.exists():
        raise RuntimeError('Clean needs the installed Antinode Clear VST3 plug-in. Install or activate Clear, then try again.')
    return path


def level_match(dry,wet,rate):
    """The comparison's active-RMS match, without its extra listening boost."""
    hop=max(1,round(rate*.01));frames=len(dry)
    # Include the final partial block, and share the detector between channels.
    power=np.mean(dry.astype(np.float64)**2,axis=1)
    starts=np.arange(0,frames,hop)
    lengths=np.minimum(hop,frames-starts)
    rms=np.sqrt(np.add.reduceat(power,starts)/lengths)
    active=np.repeat(rms>10**(-45/20),lengths)
    if not np.any(active):return wet,1.
    target=np.sqrt(np.mean(dry[active].astype(np.float64)**2))
    current=np.sqrt(np.mean(wet[active].astype(np.float64)**2))
    peak=float(np.max(np.abs(wet),initial=0))
    if current<=1e-12 or peak<=1e-12:return wet,1.
    gain=min(target/current,10**(-1.5/20)/peak)
    return wet*np.float32(gain),gain


def render_plugin(samples,rate,path,progress=lambda message:None,plugin=None):
    from pedalboard import load_plugin
    peak=float(np.max(np.abs(samples),initial=0))
    if peak<=1e-9:return samples.copy(),{'silent':True}
    gain=10**(-3/20)/peak
    dry=samples*np.float32(gain)
    if plugin is None:
        progress('Loading Clear')
        plugin=load_plugin(str(path))
    plugin.ambience_gain=-24.;plugin.voice_reverb_gain=-12.;plugin.voice_gain=0.
    plugin.ecomode=False;plugin.mono_or_stereo=False;plugin.bypass=False
    for stem in ('ambience','voice','voice_reverb'):
        for flag in ('solo','mute','diff'):setattr(plugin,stem+'_'+flag,False)
    # One continuous plugin pass, never reset between chunks. Licensing/trial
    # behavior is left intact. Padding flushes endings, not the plugin's timer.
    padded=np.pad(dry,((0,rate//2),(0,0)))
    progress('Processing audio with Clear')
    wet=plugin(np.ascontiguousarray(padded.T),rate,buffer_size=1024,reset=True).T
    if wet.shape[1]!=samples.shape[1] or len(wet)<len(samples):
        raise RuntimeError('Clear did not return the complete sound.')
    wet=np.ascontiguousarray(wet[:len(samples)])
    if not np.isfinite(wet).all():raise RuntimeError('Clear returned invalid audio.')
    progress('Matching cleaned audio level')
    wet,match=level_match(dry,wet,rate)
    metadata={'preset':PRESET,'version':str(plugin.version),
              'reported_latency_samples':plugin.reported_latency_samples,
              'level_match_db':float(20*np.log10(match))}
    progress('Finishing Clear')
    return wet/np.float32(gain),metadata


CACHE_LIMIT=256*1024*1024
_WORKER=None
_WORKER_LOCK=threading.Lock()


def publish(temporary,target):
    # Windows readers briefly hold the destination without FILE_SHARE_DELETE.
    deadline=time.monotonic()+2
    while True:
        try:temporary.replace(target);return
        except PermissionError:
            if time.monotonic()>=deadline:raise
            time.sleep(.01)


def stop_process(process):
    """A Windows venv launcher owns another Python: stop both before file cleanup."""
    if process.poll() is not None:return
    if os.name=='nt':
        subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                       creationflags=subprocess.CREATE_NO_WINDOW,timeout=10)
    else:process.kill()
    process.wait(timeout=10)


class CleanupWorker:
    """One isolated, reusable Clear instance. No audio device or GUI in this process."""
    def __init__(self,path):
        self.path=path;self.closed=False
        self.temp=tempfile.TemporaryDirectory(prefix='prophecy-clean-')
        self.folder=Path(self.temp.name)
        self.errors=(self.folder/'error.txt').open('w+b')
        python=Path(sys.executable).with_name('python.exe') if os.name=='nt' else Path(sys.executable)
        if not python.is_file():python=Path(sys.executable)
        try:
            self.process=subprocess.Popen([str(python),str(Path(__file__).resolve()),'--worker',
                                           str(self.folder),str(path)],stdout=subprocess.DEVNULL,
                                          stderr=self.errors,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except BaseException:
            self.errors.close();self.temp.cleanup();raise
        atexit.register(self.close)

    def close(self):
        if self.closed:return
        self.closed=True
        try:stop_process(self.process)
        finally:
            self.errors.close()
            # Cleanup failures must not replace the useful processing/cancel error.
            try:self.temp.cleanup()
            except OSError:pass
            atexit.unregister(self.close)

    def run(self,samples,rate,cancel,progress):
        from audio_engine import check_cancel
        token=uuid.uuid4().hex
        np.save(self.folder/'input.npy',samples,allow_pickle=False)
        request=self.folder/'request.tmp'
        request.write_text(json.dumps({'token':token,'rate':rate}),encoding='utf-8')
        publish(request,self.folder/'request.json')
        started=time.monotonic();last_update=-1;stage='Starting Clear'
        timeout=max(120,10*len(samples)/rate)
        while True:
            check_cancel(cancel)
            elapsed=time.monotonic()-started
            try:
                status=json.loads((self.folder/'status.json').read_text(encoding='utf-8'))
                if status.get('token')==token:
                    if status.get('error'):raise RuntimeError('Clean: '+status['error'])
                    if status.get('done'):
                        result=np.load(self.folder/'output.npy',allow_pickle=False)
                        return result,status['metadata']
                    if stage!=status['stage']:
                        stage=status['stage']
            except (FileNotFoundError,PermissionError,json.JSONDecodeError):pass
            if self.process.poll() is not None:
                self.errors.seek(0)
                detail=self.errors.read().decode('utf-8','replace')[-1200:]
                raise RuntimeError('Clean worker stopped. Try Clean again. '+detail)
            if elapsed>timeout:
                raise RuntimeError(f'Clear stopped responding during {stage.lower()}. Turn Clean off to keep editing, then retry.')
            if int(elapsed)!=last_update:
                last_update=int(elapsed)
                progress(f'{stage} · {last_update}s elapsed · click Clean to cancel')
            time.sleep(.025)


def cached_path(samples,rate,path):
    directory=Path(os.environ.get('PROPHECY_CLEAN_CACHE_DIR',
                   str(Path(os.environ.get('LOCALAPPDATA',Path.home()))/'ProphecySoundStudio'/'CleanCache')))
    stamp=path.stat()
    key=hashlib.sha256(json.dumps(['clear-strong-v2',PRESET,rate,samples.shape,str(path),
                                  stamp.st_mtime_ns,stamp.st_size]).encode())
    key.update(np.ascontiguousarray(samples).tobytes())
    return directory/(key.hexdigest()+'.npz')


def read_cache(path,shape):
    try:
        with np.load(path,allow_pickle=False) as data:
            result=data['samples'];notes=json.loads(str(data['notes']))
        if result.shape!=shape or result.dtype!=np.float32 or not np.isfinite(result).all():return None
        path.touch()
        return result,notes
    except (OSError,ValueError,KeyError,EOFError,zipfile.BadZipFile):return None


def write_cache(path,result,notes,persistent=False):
    if not persistent and result.nbytes>CACHE_LIMIT:return False
    temporary=path.with_name(path.stem+'.'+uuid.uuid4().hex+'.tmp')
    try:
        path.parent.mkdir(parents=True,exist_ok=True)
        with temporary.open('wb') as output:np.savez(output,samples=result,notes=json.dumps(notes))
        publish(temporary,path)
        if persistent:return True
        entries=sorted((p for p in path.parent.glob('*.npz') if len(p.stem)==64),key=lambda p:p.stat().st_mtime,reverse=True)
        total=0
        for entry in entries:
            total+=entry.stat().st_size
            if total>CACHE_LIMIT:entry.unlink(missing_ok=True)
        return True
    except OSError:return False  # a full/unavailable cache must not prevent playback
    finally:
        try:temporary.unlink(missing_ok=True)
        except OSError:pass


def clean_source(samples,rate,cancel=None,progress=lambda message:None,prepare=False):
    """Full-strength cleanup, cached independently of trim/EQ, at original length."""
    from audio_engine import check_cancel,ffmpeg_filter
    global _WORKER
    check_cancel(cancel)
    if not np.any(np.abs(samples)>1e-9):return samples.copy(),[PRESET]
    path=plugin_path();cache=cached_path(samples,rate,path)
    prepared=cache.parent/'Prepared'/cache.name
    cached=read_cache(prepared,samples.shape)
    check_cancel(cancel)
    if cached is not None:
        progress('Clean ready · reused prepared cleanup')
        return cached
    cached=read_cache(cache,samples.shape)
    check_cancel(cancel)
    if cached is not None:
        if prepare and not write_cache(prepared,*cached,persistent=True):
            raise OSError('Could not save prepared Clear cache: '+str(prepared))
        progress('Clean ready · reused previous cleanup')
        return cached
    work_rate=rate;source=samples
    if rate not in (44100,48000,96000):
        work_rate=48000
        source,_=ffmpeg_filter(samples,rate,['aresample=48000:resampler=soxr:precision=28'],cancel,48000)
    while not _WORKER_LOCK.acquire(timeout=.05):check_cancel(cancel)
    try:
        check_cancel(cancel)
        if _WORKER is not None and (_WORKER.closed or _WORKER.path!=path or _WORKER.process.poll() is not None):
            _WORKER.close();_WORKER=None
        if _WORKER is None:_WORKER=CleanupWorker(path)
        try:result,metadata=_WORKER.run(source,work_rate,cancel,progress)
        except BaseException:
            _WORKER.close();_WORKER=None;raise
    finally:_WORKER_LOCK.release()
    check_cancel(cancel)
    if work_rate!=rate:
        result,_=ffmpeg_filter(result,work_rate,[f'aresample={rate}:resampler=soxr:precision=28'],cancel,rate)
    if result.shape[1]!=samples.shape[1] or abs(len(result)-len(samples))>1 or not np.isfinite(result).all():
        raise RuntimeError('Clear output could not be aligned to the source.')
    result=np.pad(result,((0,max(0,len(samples)-len(result))),(0,0)))[:len(samples)]
    notes=[PRESET,f'Clear {metadata.get("version","")}; active level matched by {metadata.get("level_match_db",0):+.2f} dB.']
    result=np.ascontiguousarray(result,dtype=np.float32)
    if prepare:
        if not write_cache(prepared,result,notes,persistent=True):
            raise OSError('Could not save prepared Clear cache: '+str(prepared))
    else:write_cache(cache,result,notes)
    return result,notes


def worker_main(folder,path):
    from pedalboard import load_plugin
    plugin=None;last_token=None;last_job=time.monotonic()
    def report(**state):
        temporary=folder/'status.tmp'
        temporary.write_text(json.dumps(dict(token=last_token,**state)),encoding='utf-8')
        publish(temporary,folder/'status.json')
    while time.monotonic()-last_job<90:
        try:request=json.loads((folder/'request.json').read_text(encoding='utf-8'))
        except (FileNotFoundError,PermissionError,json.JSONDecodeError):time.sleep(.05);continue
        if request['token']==last_token:time.sleep(.05);continue
        last_token=request['token']
        try:
            if plugin is None:
                report(stage='Loading Clear')
                plugin=load_plugin(str(path))
            source=np.load(folder/'input.npy',allow_pickle=False)
            result,metadata=render_plugin(source,request['rate'],path,
                                          lambda message:report(stage=message),plugin=plugin)
            np.save(folder/'output.npy',result,allow_pickle=False)
            report(done=True,metadata=metadata)
        except Exception as error:report(error=str(error))
        last_job=time.monotonic()


def close_idle_worker():
    global _WORKER
    if not _WORKER_LOCK.acquire(blocking=False):return
    try:
        if _WORKER is not None:_WORKER.close();_WORKER=None
    finally:_WORKER_LOCK.release()


if __name__=='__main__':
    if sys.argv[1]=='--worker':worker_main(Path(sys.argv[2]),Path(sys.argv[3]))
    else:
        folder=Path(sys.argv[1]);rate=int(sys.argv[2]);path=Path(sys.argv[3])
        result,metadata=render_plugin(np.load(folder/'input.npy',allow_pickle=False),rate,path)
        np.save(folder/'output.npy',result,allow_pickle=False)
        (folder/'result.json').write_text(json.dumps(metadata),encoding='utf-8')
