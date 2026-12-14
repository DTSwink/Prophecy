"""Consolidate existing evidence only; never overwrite an earlier handoff."""
from pathlib import Path
import hashlib
import json
import shutil

ROOT = Path(__file__).resolve().parents[3]
DEST = ROOT / 'Exports/Claude-Jolt-Pair-Substeps-20261109'
WORK = ROOT / 'Intermediate/PairSubstepLab'
BASE = ROOT / 'Intermediate/JoltMigration/Upstream'

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

receipt = json.loads((WORK / 'source-receipt.json').read_text())
for relative, expected in receipt['input_sha256'].items():
    assert digest(BASE / relative) == expected, relative
if DEST.exists():
    raise SystemExit(f'Refusing to overwrite {DEST}')
DEST.mkdir(parents=True)
sources = []

def copy(source, relative):
    target = DEST / relative
    if source.is_dir():
        shutil.copytree(source, target, ignore=shutil.ignore_patterns('__pycache__'))
        files = [p for p in source.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        for p in files:
            assert digest(p) == digest(target / p.relative_to(source)), str(p)
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        assert digest(source) == digest(target), str(source)
        files = [source]
    sources.append({'source': str(source), 'destination': relative,
                    'files': len(files), 'bytes': sum(p.stat().st_size for p in files)})

copy(ROOT / 'Tools/Jolt/PairSubstepLab/CLAUDE_START_HERE.md', 'START_HERE.md')
copy(ROOT / 'Exports/JoltPairSubsteps20261109', 'Candidate')
for name in ('Jolt', 'Build', 'LICENSE'):
    copy(BASE / name, f'BaselineSource/{name}')
copy(ROOT / 'Intermediate/JoltMigration/Install/Development', 'BaselineInstall')
copy(ROOT / 'Tools/Jolt/PairSubstepLab', 'ToolsSnapshot')
for p in sorted(WORK.iterdir()):
    if p.is_file():
        copy(p, f'ExperimentHistory/{p.name}')
for p in sorted((ROOT / 'Saved/Benchmarks').iterdir()):
    if p.is_file() and '20261109' in p.name and any(s in p.name.lower() for s in ('substeps', 'onestep')):
        copy(p, f'PriorUnrealBenchmarks/{p.name}')

context = [
    'AGENTS.md', 'ProjectJournal.md', 'Docs/JoltPairSubsteps.md',
    'Docs/JoltSubstepPerformance20261109.md', 'Docs/JoltCollisionSubsteps.md',
    'Tools/NN/RunSterilePhysicsBenchmark.ps1', 'Tools/Jolt/CompareSubstepPerformance.py',
    'Tools/Jolt/BuildJolt.ps1',
    'Plugins/ProphecyJolt/Source/ProphecyJolt/Private/ProphecyJoltWorldSubsystem.cpp',
    'Plugins/ProphecyJolt/Source/ProphecyJolt/Public/ProphecyJoltWorldSubsystem.h',
    'Source/GameAnimationSample3/Private/ProphecyJoltStepTiming.h',
    'Source/GameAnimationSample3/Private/ProphecyJoltCharacterWorldSubsystem.cpp',
    'Source/GameAnimationSample3/Private/ProphecyJoltDefaultPhysics.cpp',
    'Source/GameAnimationSample3/Private/ProphecyJoltBlueprintLibrary.cpp',
    'Source/GameAnimationSample3/Private/ProphecyAgentJolt.cpp',
]
for pattern in ('Source/GameAnimationSample3/Private/ProphecyPhysicsBenchmark*',
                'Source/GameAnimationSample3/Public/ProphecyPhysicsBenchmark*',
                'Source/GameAnimationSample3/Public/ProphecyJolt*',
                'Source/GameAnimationSample3/Public/ProphecyAgentJolt*'):
    context.extend(str(p.relative_to(ROOT)).replace('\\', '/') for p in ROOT.glob(pattern) if p.is_file())
missing = []
for relative in sorted(set(context)):
    source = ROOT / relative
    if source.is_file():
        copy(source, f'ProjectContext/{relative}')
    else:
        missing.append(relative)
(DEST / 'COPY_RECEIPT.json').write_text(json.dumps({
    'copies': sources, 'missing_optional_context': missing,
    'baseline_seven_input_hashes_verified': True,
    'all_copies_verified_against_source_sha256': True,
    'excluded': ['training and checkpoints', 'cloud credentials', 'Unreal assets',
                 'build caches', 'unarchived intermediate source revisions'],
}, indent=2), encoding='utf-8')
manifest = {str(p.relative_to(DEST)).replace('\\', '/'):
            {'bytes': p.stat().st_size, 'sha256': digest(p)}
            for p in sorted(DEST.rglob('*')) if p.is_file()}
(DEST / 'MANIFEST.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
for relative, metadata in manifest.items():
    assert digest(DEST / relative) == metadata['sha256'], relative
print(json.dumps({'folder': str(DEST), 'files': len(manifest) + 1,
                  'MiB': round(sum(p.stat().st_size for p in DEST.rglob('*') if p.is_file()) / 2**20, 2),
                  'missing_optional_context': missing, 'verified': True}, indent=2))
