"""Recoverable external filename maintenance, adopted into session undo on Refresh."""
import copy
import json
from pathlib import Path
from audio_engine import atomic_json
from creative_audio import rename_wav
from studio_history import FileChange,digest,restore_creation_time


def perform_renames(pairs,state_dir):
    state_dir=Path(state_dir).resolve();pairs=[(Path(a).resolve(),Path(b).resolve()) for a,b in pairs]
    pending=state_dir/'external-rename.json'
    if pending.exists():raise ValueError('A previous filename update awaits Refresh.')
    paths=[];destinations=set()
    for old,new in pairs:
        if old.parent!=new.parent or old.suffix.lower()!='.wav' or new.suffix.lower()!='.wav':raise ValueError('Only same-folder WAV renames are supported.')
        if not old.is_file() or old.is_symlink():raise ValueError('Missing or linked source: '+str(old))
        for target in (new,new.with_suffix('.recipe.json')):
            if target.exists() or target.is_symlink() or target in destinations:raise ValueError('Destination occupied: '+str(target))
            destinations.add(target)
        recipe=old.with_suffix('.recipe.json')
        if recipe.is_symlink():raise ValueError('Linked recipe: '+str(recipe))
        paths.extend((old,recipe,new,new.with_suffix('.recipe.json')))
    orders=state_dir/'folder-order.json';paths.append(orders)
    change=FileChange(state_dir/'undo-files',paths);change.after=dict(change.before_hash)
    try:
        for old,new in pairs:
            change.check({str(old):change.before_hash[str(old)],str(old.with_suffix('.recipe.json')):change.before_hash[str(old.with_suffix('.recipe.json'))]})
            rename_wav(old,new.stem)
            for a,b in ((old,new),(old.with_suffix('.recipe.json'),new.with_suffix('.recipe.json'))):
                change.after[str(a)]=None;change.after[str(b)]=digest(b)
                restore_creation_time(b,change.before_created[str(a)])
        if orders.exists():
            mapping=dict(pairs);content=json.loads(orders.read_text(encoding='utf-8'))
            for root,names in content.items():
                base=Path(root);content[root]=[str(mapping.get(base/name,base/name).relative_to(base)) for name in names]
            atomic_json(orders,content);change.after[str(orders)]=digest(orders)
        change.check(change.after);change.finish()
        atomic_json(pending,{'folder':str(change.folder),'pairs':[(str(a),str(b)) for a,b in pairs]})
        return change
    except BaseException:
        change.restore_before();change.discard();raise


def remap_audio(audio,mapping):
    if audio is None:return
    audio.path=mapping.get(audio.path,audio.path)
    audio.sources=tuple((str(mapping.get(Path(p),Path(p))),sha) for p,sha in audio.sources)
    if audio.assembly:
        for item in audio.assembly['clips']:item['path']=str(mapping.get(Path(item['path']),Path(item['path'])))


def adopt_renames(w):
    pending=w.state_dir/'external-rename.json'
    if not pending.exists() or w.busy or w.history.suspended:return
    record=json.loads(pending.read_text(encoding='utf-8'));folder=Path(record['folder']).resolve()
    if not folder.is_relative_to((w.state_dir/'undo-files').resolve()):raise ValueError('Invalid rename recovery folder.')
    data=json.loads((folder/'recovery.json').read_text(encoding='utf-8'))
    change=object.__new__(FileChange);change.folder=folder
    for key in ('before','after','before_hash','before_created'):setattr(change,key,data[key])
    change.check(change.after)
    mapping={Path(a):Path(b) for a,b in record['pairs']};inverse={b:a for a,b in mapping.items()}
    names={a.stem:b.stem for a,b in mapping.items()};reverse_names={b:a for a,b in names.items()}
    w.history.flush();before=w.history.snapshot();session=before['session']
    for audio in [before['audio'],before['edit_audio']]+[item['audio'] for item in before['items']]:remap_audio(audio,inverse)
    session['audio']=str(before['audio'].path) if before['audio'] else None
    session['output_name']=reverse_names.get(session['output_name'],session['output_name'])
    if before['edit_session']:
        before['edit_session']['output_name']=reverse_names.get(before['edit_session']['output_name'],before['edit_session']['output_name'])
    old_orders=change.before[str(w.state_dir/'folder-order.json')]
    session['folder_orders']=json.loads(Path(old_orders).read_text(encoding='utf-8')) if old_orders else {}
    c=w.creative;seen=set()
    for audio in [w.audio,c.edit_audio]+[item['audio'] for item in c.items]:
        if audio is not None and id(audio) not in seen:seen.add(id(audio));remap_audio(audio,mapping)
    w.output_name.setText(names.get(w.output_name.text(),w.output_name.text()))
    if c.edit_session:
        c.edit_session=copy.deepcopy(c.edit_session)
        c.edit_session['output_name']=names.get(c.edit_session['output_name'],c.edit_session['output_name'])
    if w.audio and not w.audio.assembly:w.clip_title.setText(w.audio.path.name)
    w.source.refresh();w.target.refresh();c.refresh_list(c.sequence.currentRow())
    w.history.current=before;w.history.file_done(change,'saved filename standardization')
    pending.unlink();w.update_replace()
    w.status.setText(f'Updated {len(mapping)} saved filenames · Ctrl+Z to undo.')
