"""Preserve the one-step follow-up reports as verified lossless gzip archives."""
import gzip
import hashlib
import json
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent
assert root == Path('C:/Users/singerie/Documents/Unreal Projects/Prophecy/Saved/Benchmarks').resolve()
labels = [(1,'U'), (2,'V'), (1,'W'), (1,'X'), (1,'PA'), (2,'PB'), (4,'PC'), (4,'PD'), (2,'PE'), (1,'PF')]

def digest(source):
    h = hashlib.sha256()
    for chunk in iter(lambda: source.read(1024 * 1024), b''):
        h.update(chunk)
    return h.hexdigest()

rows = []
for steps, label in labels:
    raw = root / f'substeps{steps}_contact100_{label}_20261109.json'
    assert raw.resolve().parent == root
    archive = raw.with_suffix('.json.gz')
    if archive.exists():
        raise RuntimeError(f'Archive already exists: {archive}')
    with raw.open('rb') as source:
        expected = digest(source)
    with raw.open('rb') as source, gzip.open(archive, 'wb', compresslevel=1) as dest:
        shutil.copyfileobj(source, dest, 1024 * 1024)
    with gzip.open(archive, 'rb') as source:
        if digest(source) != expected:
            raise RuntimeError(f'Archive readback failed: {archive}')
    rows.append(dict(file=archive.name, original_bytes=raw.stat().st_size,
                     archived_bytes=archive.stat().st_size, raw_sha256=expected))
    raw.unlink()
    summary = raw.with_suffix('.summary.json')
    value = json.loads(summary.read_text(encoding='utf-8'))
    for trial in value['trials']:
        assert Path(trial['report']).resolve() == raw.resolve()
        trial['report'] = str(archive)
    summary.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
with (root / 'OneStepArchiveManifest20261109.json').open('x', encoding='utf-8') as out:
    json.dump(rows, out, indent=2)
print(json.dumps(dict(reports=len(rows), original_bytes=sum(r['original_bytes'] for r in rows),
                     archived_bytes=sum(r['archived_bytes'] for r in rows))))
