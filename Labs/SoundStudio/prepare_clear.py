"""Resume-safe, sequential Voice / Clear preparation. Original files are read-only."""
import argparse
import json
import os
from pathlib import Path
import time
import numpy as np
from audio_engine import load_audio,file_hash,atomic_json
from clean_audio import clean_source,plugin_path,cached_path,read_cache,close_idle_worker


def prepare_folder(root,report):
    from PySide6.QtCore import QLockFile
    root=Path(root).resolve();report=Path(report).resolve()
    if not root.is_dir():raise ValueError('Source folder does not exist: '+str(root))
    report.parent.mkdir(parents=True,exist_ok=True)
    lock=QLockFile(str(report)+'.lock')
    if not lock.tryLock(0):raise RuntimeError('This preparation job is already running.')
    files=sorted((p for p in root.rglob('*') if p.is_file() and p.suffix.lower()=='.wav'),key=lambda p:str(p).casefold())
    state={'source':str(root),'total':len(files),'completed':0,'ready':0,'failed':0,'status':'running','files':[]}
    started=time.monotonic()
    def update(**values):
        state.update(values);state['elapsed_seconds']=round(time.monotonic()-started,2)
        deadline=time.monotonic()+2
        while True:
            try:atomic_json(report,state);return
            except PermissionError:
                if time.monotonic()>=deadline:raise
                time.sleep(.025)
    try:
        plugin=plugin_path();update()
        for path in files:
            before=time.monotonic();update(current=str(path),stage='Reading source')
            row={'path':str(path)}
            try:
                audio=load_audio(path);row['source_sha256']=audio.sha256
                result,notes=clean_source(audio.samples,audio.rate,prepare=True,progress=lambda stage:update(stage=stage))
                silent=not np.any(np.abs(audio.samples)>1e-9)
                cached=cached_path(audio.samples,audio.rate,plugin);cached=cached.parent/'Prepared'/cached.name
                # Validate the persisted file, not just the worker's in-memory output.
                if not silent:
                    saved=read_cache(cached,audio.samples.shape)
                    if saved is None or not np.array_equal(saved[0],result):raise RuntimeError('Prepared cache verification failed')
                if file_hash(path)!=audio.sha256:raise RuntimeError('Source changed during preparation; rerun for its new contents.')
                row.update(status='ready',cache=None if silent else str(cached),bytes=0 if silent else cached.stat().st_size,
                           rate=audio.rate,frames=len(audio.samples),channels=audio.samples.shape[1],notes=notes)
                state['ready']+=1
            except Exception as error:
                row.update(status='failed',error=str(error));state['failed']+=1
            row['seconds']=round(time.monotonic()-before,3);state['files'].append(row);state['completed']+=1
            update();print(f'{state["completed"]}/{len(files)} {row["status"]}: {path.name}',flush=True)
        update(status='complete' if not state['failed'] else 'complete_with_errors',current=None,stage='Finished')
        return state
    finally:
        close_idle_worker();lock.unlock()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('source',type=Path);parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    if os.name=='nt':
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
    outcome=prepare_folder(args.source,args.report)
    raise SystemExit(1 if outcome['failed'] else 0)
