"""Losslessly archive only this task's large raw JSON reports, checking readback."""
import gzip
import hashlib
import json
import re
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent
assert root == Path('C:/Users/singerie/Documents/Unreal Projects/Prophecy/Saved/Benchmarks').resolve()

def digest(stream):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        h.update(chunk)
    return h.hexdigest()

rows = []
for raw in sorted(root.glob('substeps*_contact100_*_20261109.json')):
    assert raw.resolve().parent == root
    assert re.fullmatch(r'substeps[24]_contact100_[A-T]_20261109\.json', raw.name)
    archive = raw.with_suffix('.json.gz')
    if archive.exists():
        raise RuntimeError(f'Archive exists: {archive}')
    with raw.open('rb') as source:
        original_hash = digest(source)
    with raw.open('rb') as source, gzip.open(archive, 'wb', compresslevel=1) as dest:
        shutil.copyfileobj(source, dest, length=1024 * 1024)
    with gzip.open(archive, 'rb') as source:
        if digest(source) != original_hash:
            raise RuntimeError(f'Archive readback failed: {archive}')
    rows.append(dict(file=archive.name, original_bytes=raw.stat().st_size,
                     archived_bytes=archive.stat().st_size, raw_sha256=original_hash))
    raw.unlink()  # only the verified task-owned duplicate; full report remains in gzip
for path in root.glob('substeps*_contact100_*_20261109.summary.json'):
    data = json.loads(path.read_text(encoding='utf-8'))
    for trial in data['trials']:
        trial['report'] += '.gz'
    path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
manifest = root / 'SubstepsArchiveManifest20261109.json'
with manifest.open('x', encoding='utf-8') as out:
    json.dump(rows, out, indent=2)
print(json.dumps(dict(reports=len(rows), before_bytes=sum(r['original_bytes'] for r in rows),
                      after_bytes=sum(r['archived_bytes'] for r in rows))))
