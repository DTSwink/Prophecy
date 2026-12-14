"""Saved-series deletion, renumbering, recovery and references; temporary audio only."""
from pathlib import Path
import json
import shutil
import numpy as np
import pytest
import soundfile as sf
from studio_history import recycle_with_undo,creation_time,restore_creation_time
from test_creative import studio,clip
from test_recycle import fake_bin


def series(root,names):
    root.mkdir(exist_ok=True)
    for i,name in enumerate(names):
        p=root/(name+'.wav');sf.write(p,np.full(2400,(i+1)*.01),24000)
        p.with_suffix('.recipe.json').write_text(json.dumps({'output':p.name,'tag':i}),encoding='utf-8')
        restore_creation_time(p,1_600_000_000_000_000_000+i*1_000_000_000)
    return {p.name:(p.read_bytes(),creation_time(p)) for p in root.iterdir() if p.is_file()}


@pytest.mark.parametrize('prefix,digits',[('jab ',['3','4','5','6','8']),('jab_', ['003','004','005','006','008'])])
def test_delete_decrements_later_family_members_and_undo_is_exact(tmp_path,fake_bin,prefix,digits):
    root=tmp_path/'saved';before=series(root,[prefix+n for n in digits]+['other 5','jab strong 5'])
    nested=root/'nested';series(nested,[prefix+digits[2]])
    victim=root/(prefix+digits[1]+'.wav')
    change=recycle_with_undo(victim,tmp_path/'undo',renumber=True)
    assert len(change.renames)==3 and fake_bin[1]==[victim,victim.with_suffix('.recipe.json')]
    for old,new in change.renames:
        assert (new.read_bytes(),creation_time(new))==before[old.name]
        assert json.loads(new.with_suffix('.recipe.json').read_text(encoding='utf-8'))['output']==new.name
    assert (root/('other 5.wav')).read_bytes()==before['other 5.wav'][0]
    assert (nested/(prefix+digits[2]+'.wav')).is_file()
    change.restore_before()
    assert {p.name:(p.read_bytes(),creation_time(p)) for p in root.iterdir() if p.is_file()}==before


def test_ui_preserves_order_loaded_clip_and_undo(studio,fake_bin):
    w,settle=studio;root=w.target.folder
    before=series(root,['jab 3','jab 4','jab 5','jab 6','other 5'])
    order=['jab 6.wav','other 5.wav','jab 4.wav','jab 3.wav','jab 5.wav']
    w.target.write_orders({w.target.order_key():order});w.target.refresh()
    w.load(root/'jab 6.wav');settle();w.player.volume=0;w.start_audition('processed')
    samples=w.audio.samples;stream=w.player.stream;w.history.flush()
    w.delete_sound(root/'jab 4.wav');settle()
    assert w.audio.path==root/'jab 5.wav' and w.audio.samples is samples
    assert w.player.stream is stream and not w.player.paused
    assert w.clip_title.text()=='jab 5.wav' and w.output_name.text()=='jab 5'
    assert [p.name for p in w.target.files]==['jab 5.wav','other 5.wav','jab 3.wav','jab 4.wav']
    assert w.replace_button.isEnabled()
    from audio_engine import save_render
    verification=root.parent/'verification';verification.mkdir()
    rendered=save_render(w.audio,w.current_settings(),w.result,verification,'from renamed clip',source_versions=w.history.versions)
    assert rendered.is_file()
    w.undo_change();settle()
    assert w.audio.path==root/'jab 6.wav' and w.output_name.text()=='jab 6'
    assert [p.name for p in w.target.files]==order
    assert {p.name:(p.read_bytes(),creation_time(p)) for p in root.iterdir() if p.is_file()}==before


def test_source_delete_does_not_renumber_even_when_panes_share_folder(studio,fake_bin):
    w,settle=studio;root=w.source.folder
    series(root,['take 4','take 5']);later=(root/'take 5.wav').read_bytes()
    w.target.folder=root
    w.delete_sound(root/'take 4.wav',compact=False);settle()
    assert not (root/'take 4.wav').exists() and (root/'take 5.wav').read_bytes()==later


def test_orphan_recipe_conflict_is_detected_before_recycling(tmp_path,fake_bin):
    root=tmp_path/'saved';before=series(root,['take 4','take 7'])
    (root/'take 6.recipe.json').write_text('unrelated',encoding='utf-8')
    with pytest.raises(ValueError,match='already exists'):
        recycle_with_undo(root/'take 4.wav',tmp_path/'undo',renumber=True)
    assert not fake_bin[1]
    for name,(data,created) in before.items():assert (root/name).read_bytes()==data


def test_mid_renumber_failure_rolls_back_every_file(tmp_path,fake_bin,monkeypatch):
    import studio_history
    root=tmp_path/'saved';before=series(root,['take 4','take 5','take 6'])
    original=studio_history.os.rename
    def fail_once(old,new):
        if Path(old)==root/'take 6.wav':raise OSError('injected rename failure')
        return original(old,new)
    monkeypatch.setattr(studio_history.os,'rename',fail_once)
    with pytest.raises(OSError,match='injected'):
        recycle_with_undo(root/'take 4.wav',tmp_path/'undo',renumber=True)
    assert {p.name:(p.read_bytes(),creation_time(p)) for p in root.iterdir() if p.is_file()}==before


def test_undo_wont_overwrite_changed_renumbered_sound(tmp_path,fake_bin):
    root=tmp_path/'saved';series(root,['take 4','take 5'])
    change=recycle_with_undo(root/'take 4.wav',tmp_path/'undo',renumber=True)
    (root/'take 4.wav').write_bytes(b'external edit')
    with pytest.raises(RuntimeError,match='changed outside'):change.restore_before()
    assert (root/'take 4.wav').read_bytes()==b'external edit'


def test_order_write_failure_restores_audio_transaction(studio,fake_bin,monkeypatch):
    w,settle=studio;root=w.target.folder;before=series(root,['take 4','take 5'])
    errors=[];w.show_error=errors.append
    def fail(_):raise OSError('injected order save failure')
    monkeypatch.setattr(w.source,'write_orders',fail)
    w.delete_sound(root/'take 4.wav');settle()
    assert errors==['injected order save failure']
    assert {p.name:(p.read_bytes(),creation_time(p)) for p in root.iterdir() if p.is_file()}==before


def test_external_file_appearing_in_vacated_slot_is_not_overwritten(tmp_path,fake_bin,monkeypatch):
    import studio_history
    root=tmp_path/'saved';series(root,['take 4','take 5'])
    original=studio_history.QFile.moveToTrash;victim=root/'take 4.wav'
    def racing_recycle(path):
        result=original(path)
        if Path(path).suffix=='.json':victim.write_bytes(b'external replacement')
        return result
    monkeypatch.setattr(studio_history.QFile,'moveToTrash',racing_recycle)
    with pytest.raises(RuntimeError,match='Recovery copies'):
        recycle_with_undo(victim,tmp_path/'undo',renumber=True)
    assert victim.read_bytes()==b'external replacement' and (root/'take 5.wav').is_file()
    assert list((tmp_path/'undo').glob('*/before-*.blob'))
