"""Persistent application-byte budget and download cursors; no numerical imports."""
import json
from pathlib import Path
import time


class BridgeMeter:
    def __init__(self, path, root, limit):
        self.path = Path(path)
        self.limit = limit
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {}
        self.seen = self.data.setdefault('seen', {})
        for name, cursor in list(self.seen.items()):
            local = root / name
            target = local if cursor.get('complete', True) or name.startswith('events.') else local.with_suffix('.part')
            if not target.exists() or target.stat().st_size != cursor['size']:
                self.seen.pop(name)
        # Event files are append-only, so existing local bytes need not travel again.
        for path in root.glob('events.out.tfevents.*'):
            self.seen.setdefault(path.name, dict(size=path.stat().st_size))

    def used(self, now=None):
        now = time.time() if now is None else now
        self.data['charges'] = [x for x in self.data.get('charges', []) if x[0] > now - 3600]
        return sum(x[1] for x in self.data['charges'])

    def remaining(self):
        return max(0, self.limit - self.used())

    def charge(self, size):
        self.data.setdefault('charges', []).append([time.time(), size])
        self.save()

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix('.tmp')
        temp.write_text(json.dumps(self.data, separators=(',', ':')))
        temp.replace(self.path)
