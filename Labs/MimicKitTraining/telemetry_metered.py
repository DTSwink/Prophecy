"""Budgeted telemetry companion, installed outside the verified training package."""
import base64
import gzip
import json
from pathlib import Path
import re
import sys

NAMES = {'status.json', 'evaluation.json', 'backup_status.json', 'finished.json',
         'failure.json', 'numerical_failure.json', 'solver_warnings.json',
         'backup_errors.json', 'replay.npz', 'resume.json', 'adaptive_rows.json'}


def encode(reply):
    return base64.b64encode(gzip.compress(json.dumps(reply, separators=(',', ':')).encode(), compresslevel=3)).decode() + '\n'


def respond(root, request):
    control = request.get('__control__', {})
    cap = max(256, min(int(control.get('max_response_bytes', 1048576)), 1048576))
    reply = {}
    paths = sorted(root.iterdir(), key=lambda p: (p.name == 'replay.npz', p.name.startswith('events.'), p.name)) if root.exists() else []
    for path in paths:
        if not (path.name in NAMES or path.name.startswith('events.out.tfevents.')):
            continue
        if path.name == 'replay.npz' and not control.get('allow_replay', False):
            continue
        stat = path.stat()
        version = [stat.st_mtime_ns, stat.st_size]
        old = request.get(path.name, {})
        if path.name == 'replay.npz' and old.get('version') != version:
            # Avoid starting a replay that cannot finish before its next replacement.
            # Two times raw NPZ size conservatively covers the encoded wire response.
            if 2 * stat.st_size > control.get('replay_budget_bytes', 1 << 60):
                continue
        summary = None
        if path.name in ('status.json', 'evaluation.json'):
            try:
                summary = json.loads(path.read_text())
            except (ValueError, OSError):
                continue  # Writer may be replacing this small status.
            evaluation = summary.get('evaluation', summary)
            replay = evaluation.get('replay')
            if isinstance(replay, dict):
                evaluation['replay'] = {k: replay[k] for k in ('iteration', 'samples', 'generated_unix', 'duration_seconds', 'terminal_flag', 'world', 'mode') if k in replay}
                evaluation['replay']['row_count'] = len(replay.get('replay_rows', [])) or 1
            summary = json.dumps(summary, separators=(',', ':')).encode()
        size = len(summary) if summary is not None else stat.st_size
        if old.get('version') == version and old.get('size') == size:
            continue
        offset = old.get('size', 0) if path.name.startswith('events.') or old.get('version') == version else 0
        if offset > size:
            offset = 0
        length = min(size - offset, 2 * 1024 * 1024)
        if summary is not None:
            data = summary[offset:offset + length]
        else:
            with path.open('rb') as stream:
                stream.seek(offset)
                data = stream.read(length)
        # Bound the actual encoded response, including metadata and compression.
        while True:
            item = dict(version=version, offset=offset, complete=offset + len(data) == size,
                        data=base64.b64encode(data).decode())
            candidate = dict(reply, **{path.name: item})
            if len(encode(candidate)) <= cap:
                reply = candidate
                break
            if len(data) <= 256:
                break
            data = data[:len(data) // 2]
    return encode(reply)


if __name__ == '__main__':
    run = sys.argv[1]
    assert re.fullmatch(r'[A-Za-z0-9_]+', run)
    root = Path('/workspace/mimickit_trial/runs') / run
    for line in sys.stdin:
        sys.stdout.write(respond(root, json.loads(line)))
        sys.stdout.flush()
