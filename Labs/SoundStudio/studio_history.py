"""Session undo for studio state and recoverable WAV/recipe file transactions."""
from dataclasses import replace,asdict
from pathlib import Path
import copy
import json
import os
import re
import shutil
import tempfile
import uuid
from PySide6.QtCore import QTimer,QFile


def digest(path):
    from audio_engine import file_hash
    return file_hash(path) if Path(path).is_file() else None


def creation_time(path):
    if os.name!='nt' or not Path(path).is_file():return None
    info=Path(path).stat()
    return getattr(info,'st_birthtime_ns',info.st_ctime_ns)


def restore_creation_time(path,created):
    if os.name!='nt' or created is None:return
    import ctypes
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateFileW.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    kernel.CreateFileW.restype=wintypes.HANDLE
    kernel.SetFileTime.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.FILETIME),ctypes.c_void_p,ctypes.c_void_p]
    kernel.SetFileTime.restype=wintypes.BOOL
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=kernel.CreateFileW(str(path),0x100,7,None,3,0x80,None)
    if handle==wintypes.HANDLE(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    try:
        ticks=created//100+116444736000000000
        stamp=wintypes.FILETIME(ticks & 0xffffffff,ticks>>32)
        if not kernel.SetFileTime(handle,ctypes.byref(stamp),None,None):raise ctypes.WinError(ctypes.get_last_error())
    finally:kernel.CloseHandle(handle)


class FileChange:
    def __init__(self,root,paths,before_empty=False):
        self.folder=Path(root).resolve()/uuid.uuid4().hex
        self.folder.mkdir(parents=True)
        self.before={};self.after={};self.before_created={}
        for i,path in enumerate(paths):
            path=Path(path).resolve();saved=None
            if path.is_file() and not before_empty:
                saved=self.folder/f'before-{i}.blob';shutil.copy2(path,saved)
            self.before[str(path)]=str(saved) if saved else None
            self.before_created[str(path)]=creation_time(path) if saved else None
        self.before_hash={path:digest(saved) if saved else None for path,saved in self.before.items()}
        self.manifest()

    def manifest(self):
        from audio_engine import atomic_json
        atomic_json(self.folder/'recovery.json',{'before':self.before,'before_hash':self.before_hash,'after':self.after,
                                                'before_created':self.before_created})

    def finish(self):
        self.after={path:digest(path) for path in self.before};self.manifest();return self

    def check(self,expected):
        for path,value in expected.items():
            if digest(path)!=value:
                raise RuntimeError(f'Cannot undo/replace {Path(path).name}: it changed outside this operation. Your files were kept.')

    def restore_before(self,verify=True,apply=None):
        if verify:self.check(self.after)
        # Stage all restored files before publishing any, and retain rollback
        # copies so a failed second rename does not leave a half-restored pair.
        staged={};rollback={};rollback_created={};published=[]
        try:
            for i,(name,saved) in enumerate(self.before.items()):
                path=Path(name)
                rollback_created[name]=creation_time(path)
                if path.exists():
                    backup=self.folder/f'rollback-{i}.blob';shutil.copy2(path,backup);rollback[name]=backup
                else:rollback[name]=None
                if saved:
                    temporary=path.with_name('.soundstudio-undo-'+uuid.uuid4().hex+'.tmp')
                    shutil.copy2(saved,temporary);staged[name]=temporary
                    restore_creation_time(temporary,getattr(self,'before_created',{}).get(name))
            for name,saved in self.before.items():
                if saved:os.replace(staged[name],name)
                else:Path(name).unlink(missing_ok=True)
                published.append(name)
            if apply is not None:apply()
        except BaseException:
            for name in reversed(published):
                saved=rollback[name]
                if saved:
                    shutil.copy2(saved,name);restore_creation_time(name,rollback_created[name])
                else:Path(name).unlink(missing_ok=True)
            raise
        finally:
            for temporary in staged.values():temporary.unlink(missing_ok=True)
            for saved in rollback.values():
                if saved:saved.unlink(missing_ok=True)

    def discard(self):
        # Only private flat files created by this transaction are removed.
        for path in self.folder.iterdir():
            if path.is_file():path.unlink()
        self.folder.rmdir()


def export_with_undo(audio,settings,result,target,name,root,cancel=None,replace_existing=False,versions=None):
    from audio_engine import save_render,output_stem,generation_stem,check_cancel
    target=Path(target).resolve();destination=target/(output_stem(name)+'.wav')
    if not replace_existing:
        # Allocate the recovery journal before publishing any output. If its
        # final write fails, roll back only the pair just created by save_render.
        change=FileChange(root,[])
        try:
            destination=save_render(audio,settings,result,target,generation_stem(name),cancel,source_versions=versions)
            change.before={str(path):None for path in (destination,destination.with_suffix('.recipe.json'))}
            change.before_hash=dict(change.before)
            return destination,change.finish()
        except BaseException:
            if change.before:change.restore_before(verify=False)
            change.discard();raise
    if not destination.is_file() or destination.is_symlink():
        raise ValueError('Replace needs an existing WAV with this exact name in the target folder.')
    change=FileChange(root,[destination,destination.with_suffix('.recipe.json')])
    published=False
    try:
        with tempfile.TemporaryDirectory(prefix='.soundstudio-replace-',dir=target) as stage:
            staged=save_render(audio,settings,result,stage,name,cancel,source_versions=versions)
            check_cancel(cancel);change.check(change.before_hash)
            restore_creation_time(staged,change.before_created[str(destination)])
            restore_creation_time(staged.with_suffix('.recipe.json'),change.before_created[str(destination.with_suffix('.recipe.json'))])
            os.replace(staged,destination);published=True
            os.replace(staged.with_suffix('.recipe.json'),destination.with_suffix('.recipe.json'))
        return destination,change.finish()
    except BaseException:
        if published:change.restore_before(verify=False)
        change.discard();raise


def copy_audio(audio):
    return replace(audio,assembly=copy.deepcopy(audio.assembly)) if audio is not None else None


def numbered_successors(path):
    """One-step decrement within this exact filename family and directory."""
    match=re.fullmatch(r'(.*?)([0-9]+)',path.stem)
    if match is None:return []
    prefix,digits=match.groups();number=int(digits);moves=[]
    for candidate in path.parent.iterdir():
        if candidate.suffix.lower()!='.wav':continue
        other=re.fullmatch(r'(.*?)([0-9]+)',candidate.stem)
        if other is None or other[1].casefold()!=prefix.casefold() or int(other[2])<=number:continue
        value=str(int(other[2])-1)
        if other[2].startswith('0'):value=value.zfill(len(other[2]))
        moves.append((candidate,candidate.with_name(other[1]+value+candidate.suffix)))
    return sorted(moves,key=lambda pair:int(re.search(r'[0-9]+$',pair[0].stem)[0]))


def recycle_with_undo(path,root,cancel=None,renumber=False):
    from audio_engine import check_cancel
    path=Path(path).absolute()
    if path.suffix.lower()!='.wav' or not path.is_file() or path.is_symlink():
        raise ValueError('Select an existing WAV file to move to Recycle Bin.')
    path=path.resolve()
    recipe=path.with_suffix('.recipe.json')
    if recipe.is_symlink():raise ValueError('The recipe is a link. No files were moved.')
    paths=[path]+([recipe] if recipe.is_file() else [])
    shifts=numbered_successors(path) if renumber else []
    outputs={new.with_suffix('.recipe.json'):new.name for old,new in shifts}
    pairs=[]
    for old,new in shifts:
        pairs.append((old,new))
        if old.with_suffix('.recipe.json').exists():pairs.append((old.with_suffix('.recipe.json'),new.with_suffix('.recipe.json')))
    vacated=set(paths)|{old for old,new in pairs}
    destinations=set()
    for old,new in pairs:
        if not old.is_file() or old.is_symlink() or new.is_symlink():raise ValueError('Cannot renumber linked or non-file sounds/recipes.')
        if new in destinations or (new.exists() and new not in vacated):raise ValueError('Cannot renumber: '+new.name+' already exists.')
        destinations.add(new)
    # An orphan recipe must never be attached to a different newly numbered WAV.
    for old,new in shifts:
        sidecar=new.with_suffix('.recipe.json')
        if sidecar.is_symlink() or (sidecar.exists() and sidecar not in vacated):raise ValueError('Cannot renumber: '+sidecar.name+' already exists.')
    check_cancel(cancel)
    affected=list(dict.fromkeys(paths+[p for pair in pairs for p in pair]))
    change=FileChange(root,affected);moved=[];renamed=[];edited_recipes=[]
    try:
        for file in paths:
            check_cancel(cancel);change.check({str(file):change.before_hash[str(file)]})
            result=QFile.moveToTrash(str(file))
            # PySide builds expose the static overload as bool or (bool, path),
            # despite the installed signature documenting only the tuple form.
            ok=result[0] if isinstance(result,tuple) else result
            if not ok:raise OSError('Could not move '+file.name+' to Recycle Bin. No permanent delete was attempted.')
            moved.append(file)
        for old,new in pairs:
            check_cancel(cancel);change.check({str(old):change.before_hash[str(old)]})
            if new.exists():raise FileExistsError('Cannot renumber: '+new.name+' appeared during deletion.')
            os.rename(old,new);renamed.append((old,new))
            # Windows may reuse the deleted destination's creation timestamp
            # (NTFS name tunneling). Retain the surviving clip's date explicitly.
            restore_creation_time(new,change.before_created[str(old)])
            if old.suffix=='.json':
                from audio_engine import atomic_json
                metadata=json.loads(new.read_text(encoding='utf-8'))
                edited_recipes.append(old)
                atomic_json(new,{**metadata,'output':outputs[new]})
                restore_creation_time(new,change.before_created[str(old)])
        change.renames=shifts
        return change.finish()
    except BaseException:
        # Reverse only our own successful moves. In particular, do not delete
        # an external file that appeared in a destination after preflight.
        for old,new in reversed(renamed):
            if old.exists():raise RuntimeError('Renumber rollback blocked by '+old.name+'. Recovery copies are in '+str(change.folder))
            os.rename(new,old)
            restore_creation_time(old,change.before_created[str(old)])
        for old in edited_recipes:
            shutil.copy2(change.before[str(old)],old)
            restore_creation_time(old,change.before_created[str(old)])
        # Restore just the files already moved, leaving any unprocessed file
        # (which might have changed outside the app) intact.
        for file in moved:
            if file.exists():raise RuntimeError('Deletion rollback blocked by '+file.name+'. Recovery copies are in '+str(change.folder))
            shutil.copy2(change.before[str(file)],file)
            restore_creation_time(file,change.before_created[str(file)])
        change.discard();raise


class StudioHistory:
    def __init__(self,w):
        self.w=w;self.entries=[];self.suspended=False;self.versions={};self.pending_undo=False
        self.timer=QTimer(w);self.timer.setSingleShot(True);self.timer.setInterval(350);self.timer.timeout.connect(self.flush)
        self.current=self.snapshot()

    def snapshot(self):
        w=self.w;c=w.creative
        session=copy.deepcopy(w.refresh_snapshot())
        for key in ('size','maximized','play_original'):session.pop(key,None)
        # Parent widgets are briefly invisible during hot refresh; that is not
        # a user action and must not create a phantom undo step.
        session['folders_visible']=not w.source.isHidden()
        session['creative_panel']='grains' if not c.grain_panel.isHidden() else ('sequence' if not c.sequence_panel.isHidden() else None)
        items=[{'audio':copy_audio(i['audio']),'settings':asdict(i['settings']),'fade':i['fade'],'curve':i['curve']} for i in c.items]
        return {'session':session,'audio':copy_audio(w.audio),'items':items,'edit_audio':copy_audio(c.edit_audio),
                'edit_session':copy.deepcopy(c.edit_session),'versions':dict(self.versions)}

    @staticmethod
    def key(state):
        return json.dumps(state['session'],sort_keys=True,default=str),id(state['audio'].samples) if state['audio'] is not None else None

    def touch(self,*args):
        if not self.suspended and not self.w.resetting:self.timer.start()

    def flush(self):
        self.timer.stop()
        if self.suspended or self.w.resetting:return
        if self.w.busy:self.timer.start();return
        after=self.snapshot()
        if self.key(after)!=self.key(self.current):
            self.entries.append({'before':self.current,'after':after,'files':None,'label':'edit'})
        self.current=after;self.limit()

    def file_done(self,change,label):
        self.timer.stop()
        for path,value in change.after.items():
            if value is not None:self.versions[path]=value
            else:self.versions.pop(path,None)
        after=self.snapshot()
        self.entries.append({'before':self.current,'after':after,'files':change,'label':label})
        self.current=after;self.limit()

    def limit(self):
        # Bound history by action count and retained decoded source memory.
        def memory():
            buffers={}
            for entry in self.entries:
                for state in (entry['before'],entry['after']):
                    for audio in [state['audio'],state['edit_audio']]+[i['audio'] for i in state['items']]:
                        if audio is not None:buffers[id(audio.samples)]=audio.samples.nbytes
            return sum(buffers.values())
        def disk():
            return sum(p.stat().st_size for e in self.entries if e['files'] for p in e['files'].folder.iterdir() if p.is_file())
        while len(self.entries)>100 or (len(self.entries)>1 and (memory()>512*1024*1024 or disk()>512*1024*1024)):
            entry=self.entries.pop(0)
            if entry['files']:entry['files'].discard()

    def undo(self):
        w=self.w
        if self.suspended:return
        if w.busy:
            self.pending_undo=True;w.status.setText('Undo queued until the current file operation finishes.');return
        self.flush()
        if not self.entries:w.status.setText('Nothing to undo.');return
        entry=self.entries[-1];self.suspended=True
        try:
            if entry['files']:entry['files'].restore_before(apply=lambda:self.restore(entry['before']))
            else:self.restore(entry['before'])
            self.entries.pop();self.current=self.snapshot()
            if entry['files']:entry['files'].discard()
            w.status.setText('Undid '+entry['label']+'.')
        except Exception as error:w.show_error(str(error))
        finally:self.suspended=False

    def restore(self,state):
        from audio_engine import Settings,RenderCache
        from visual_audio import analyze
        w=self.w;c=w.creative;s=state['session'];w.cancel_live()
        # Keep the device running for ordinary knob undo; source/workspace undo
        # changes the loaded clip and therefore resets audition explicitly.
        same=(w.audio is not None and state['audio'] is not None and w.audio.samples is state['audio'].samples)
        if not same:w.stop()
        self.versions=dict(state['versions'])
        if 'folder_orders' in s:w.source.write_orders(s['folder_orders'])
        for pane,key in ((w.source,'source'),(w.target,'target')):
            pane.folder=Path(s[key]);pane.refresh()
        if state['audio'] is not None:
            if same:w.audio=copy_audio(state['audio']);w.restore_edit(s)
            else:w.install_audio(copy_audio(state['audio']),analyze(state['audio'].samples,state['audio'].rate),s)
            w.clip_title.setText('Stitched sequence' if w.audio.assembly else w.audio.path.name)
        else:
            c.empty_sequence();w.reset_controls();w.output_name.setText(s['output_name'])
            w.loop.setChecked(s['loop'])
        c.items=[{**i,'audio':copy_audio(i['audio']),'settings':Settings(**i['settings']),'cache':RenderCache(max_bytes=16*1024*1024)} for i in state['items']]
        c.edit_audio=copy_audio(state['edit_audio']);c.edit_session=copy.deepcopy(state['edit_session'])
        c.mode=s.get('studio_mode','edit');c.crossfade_button.setChecked(c.mode=='stitch');c.refresh_list();c.restore_session(s)
        w.update_enabled();w.update_replace();w.save_preferences()
