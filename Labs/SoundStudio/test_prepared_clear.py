import json
import numpy as np
import pytest
import soundfile as sf
import clean_audio as c


def setup_cache(tmp_path,monkeypatch):
    monkeypatch.setenv('PROPHECY_CLEAN_CACHE_DIR',str(tmp_path/'cache'))
    plugin=tmp_path/'Clear.vst3';plugin.write_bytes(b'fake version')
    monkeypatch.setattr(c,'plugin_path',lambda:plugin)
    monkeypatch.setattr(c,'CleanupWorker',lambda *args:pytest.fail('Prepared audio must not start Clear'))
    return plugin


def test_promotes_cache_and_survives_normal_eviction(tmp_path,monkeypatch):
    plugin=setup_cache(tmp_path,monkeypatch);samples=np.ones((480,2),np.float32)*.1
    path=c.cached_path(samples,48000,plugin);expected=samples*.4
    c.write_cache(path,expected,['ready'])
    assert np.array_equal(c.clean_source(samples,48000,prepare=True)[0],expected)
    prepared=path.parent/'Prepared'/path.name;assert prepared.is_file()
    monkeypatch.setattr(c,'CACHE_LIMIT',1)
    c.write_cache(path.parent/('0'*64+'.npz'),np.zeros((0,1),np.float32),[])
    assert not path.exists() and prepared.exists()
    assert np.array_equal(c.clean_source(samples,48000)[0],expected)
    assert c.cached_path(samples*2,48000,plugin)!=path
    plugin.write_bytes(b'new version');assert c.cached_path(samples,48000,plugin)!=path


def test_prepare_failure_is_reported(tmp_path,monkeypatch):
    plugin=setup_cache(tmp_path,monkeypatch);samples=np.ones((100,1),np.float32)*.1
    path=c.cached_path(samples,48000,plugin);c.write_cache(path,samples,[])
    (path.parent/'Prepared').write_bytes(b'blocked')
    with pytest.raises(OSError,match='Could not save prepared'):c.clean_source(samples,48000,prepare=True)


def test_batch_reuses_cache_recurses_and_leaves_sources_exact(tmp_path,monkeypatch):
    import prepare_clear as batch
    plugin=setup_cache(tmp_path,monkeypatch);monkeypatch.setattr(batch,'plugin_path',lambda:plugin)
    root=tmp_path/'sounds';(root/'sub').mkdir(parents=True)
    original={}
    for parent,name in ((root,'a'),(root/'sub','b')):
        p=parent/(name+'.wav');sf.write(p,np.ones((100,1),np.float32)*.1,48000,subtype='FLOAT');original[p]=p.read_bytes()
        samples,rate=sf.read(p,dtype='float32',always_2d=True)
        c.write_cache(c.cached_path(samples,rate,plugin),samples*.4,['cached'])
    report=tmp_path/'report.json'
    original_write=batch.atomic_json;attempts=[]
    def temporary_lock(*args):
        attempts.append(True)
        if len(attempts)==1:raise PermissionError('temporary report sharing lock')
        return original_write(*args)
    monkeypatch.setattr(batch,'atomic_json',temporary_lock)
    state=batch.prepare_folder(root,report)
    assert state['ready']==2 and state['failed']==0 and state['status']=='complete'
    assert all(p.read_bytes()==data for p,data in original.items())
    assert all(row['cache'] for row in json.loads(report.read_text(encoding='utf-8'))['files'])
    assert batch.prepare_folder(root,report)['ready']==2


def test_parent_retries_transient_status_file_lock(tmp_path,monkeypatch):
    from pathlib import Path
    from types import SimpleNamespace
    worker=object.__new__(c.CleanupWorker);worker.folder=tmp_path
    worker.process=SimpleNamespace(poll=lambda:None)
    samples=np.ones((48,1),np.float32);np.save(tmp_path/'output.npy',samples)
    original=Path.read_text;attempts=[]
    def read(path,*args,**kwargs):
        if path.name=='status.json':
            attempts.append(True)
            if len(attempts)==1:raise PermissionError('temporary Windows sharing lock')
            token=json.loads(original(tmp_path/'request.json',encoding='utf-8'))['token']
            return json.dumps({'token':token,'done':True,'metadata':{}})
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'read_text',read)
    result,_=worker.run(samples,48000,None,lambda _:None)
    assert len(attempts)==2 and np.array_equal(result,samples)


def test_worker_retries_transient_request_file_lock(tmp_path,monkeypatch):
    from pathlib import Path
    ticks=iter((0,0,1,100));attempts=[]
    monkeypatch.setattr(c.time,'monotonic',lambda:next(ticks))
    monkeypatch.setattr(c.time,'sleep',lambda _:None)
    def read(path,*args,**kwargs):
        attempts.append(path)
        if len(attempts)==1:raise PermissionError('temporary Windows sharing lock')
        raise FileNotFoundError()
    monkeypatch.setattr(Path,'read_text',read)
    c.worker_main(tmp_path,tmp_path/'plugin')
    assert len(attempts)==2
