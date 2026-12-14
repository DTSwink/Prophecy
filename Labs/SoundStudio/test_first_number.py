from dataclasses import replace
import json
import pytest
from audio_engine import Settings,render,generation_stem
from studio_history import export_with_undo
from test_creative import studio,clip


@pytest.mark.parametrize('name,expected',[('medium kick','medium kick 1'),('medium kick.wav','medium kick 1'),
    ('medium kick 4','medium kick 4'),('kick_009','kick_009'),('kick2','kick2')])
def test_generation_name(name,expected):
    assert generation_stem(name)==expected


def test_numberless_generation_skips_occupied_slots_and_keeps_legacy_file(clip,tmp_path):
    target=tmp_path/'out';target.mkdir()
    held={'medium kick.wav':b'legacy','medium kick 1.wav':b'first','medium kick 2.recipe.json':b'reserved'}
    for name,data in held.items():(target/name).write_bytes(data)
    path,change=export_with_undo(clip,Settings(),render(clip,Settings()),target,'medium kick',tmp_path/'undo')
    assert path.name=='medium kick 3.wav'
    assert json.loads(path.with_suffix('.recipe.json').read_text(encoding='utf-8'))['output']==path.name
    change.restore_before()
    assert {p.name:p.read_bytes() for p in target.iterdir()}==held


def test_generated_name_shows_number_and_undo_restores_typed_name(studio):
    w,settle=studio;w.output_name.setText('medium kick');w.history.flush()
    w.generate();settle()
    assert w.output_name.text()=='medium kick 1' and w.replace_button.isEnabled()
    assert (w.target.folder/'medium kick 1.wav').exists()
    w.generate();settle();assert (w.target.folder/'medium kick 2.wav').exists()
    w.undo_change();settle();assert not (w.target.folder/'medium kick 2.wav').exists()
    w.undo_change();settle()
    assert not (w.target.folder/'medium kick 1.wav').exists() and w.output_name.text()=='medium kick'


def test_replace_unnumbered_existing_sound_keeps_exact_name(clip,tmp_path):
    from audio_engine import save_render
    target=tmp_path/'out';target.mkdir();s=Settings()
    path=save_render(clip,s,render(clip,s),target,'legacy name');before=path.read_bytes()
    s=replace(s,gain_db=-6)
    result,change=export_with_undo(clip,s,render(clip,s),target,'legacy name',tmp_path/'undo',replace_existing=True)
    assert result==path and path.read_bytes()!=before and not (target/'legacy name 1.wav').exists()
    change.restore_before();assert path.read_bytes()==before
