"""MetaLab server: serves the lab and stores "Send to Claude" clips.

    python server.py [--port 8896] [--clips DIR]
Clips go to <project>/Saved/Labs/<folder>/clips when the lab sits in <project>/Labs/<folder> of the Prophecy project
(GENERAL_WORKFLOW.md), else to clips/ next to this file (gitignored). Standard library only.
"""
import argparse
import json
import re
import time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def default_clips():
    project = ROOT.parent.parent
    if ROOT.parent.name == 'Labs' and (project / 'Saved').is_dir():
        return project / 'Saved' / 'Labs' / ROOT.name / 'clips'
    return ROOT / 'clips'


CLIPS = default_clips()


class Handler(SimpleHTTPRequestHandler):
    # Windows' registry may map .mjs to text/plain: module scripts need a JavaScript type (vendor/jolt.mjs)
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, '.mjs': 'text/javascript', '.js': 'text/javascript', '.wasm': 'application/wasm'}
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(ROOT), **k)

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/health':
            return self.reply(200, {'app': 'minilab', 'root': str(ROOT), 'clips': str(CLIPS)})
        if self.path == '/clips':
            CLIPS.mkdir(parents=True, exist_ok=True)
            return self.reply(200, sorted(p.name for p in CLIPS.glob('*.json')))
        return super().do_GET()

    def do_POST(self):
        if self.path != '/clip':
            return self.reply(404, {'error': 'unknown'})
        n = int(self.headers.get('Content-Length', 0))
        if n <= 0 or n > 200_000_000:
            return self.reply(400, {'error': 'size'})
        try:
            clip = json.loads(self.rfile.read(n))
        except ValueError:
            return self.reply(400, {'error': 'json'})
        CLIPS.mkdir(parents=True, exist_ok=True)
        # snapshots are numbered: snapshot-<n>.json, n = 1 + the highest so far
        nums = [int(m.group(1)) for p in CLIPS.glob('snapshot-*.json') if (m := re.fullmatch(r'snapshot-(\d+)\.json', p.name))]
        n = max(nums, default=0) + 1
        clip['snapshot'] = n
        path = CLIPS / ('snapshot-%d.json' % n)
        path.write_text(json.dumps(clip, separators=(',', ':')))
        (CLIPS / 'latest.txt').write_text(path.name)
        return self.reply(200, {'file': path.name, 'snapshot': n, 'dir': str(CLIPS)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8896)
    ap.add_argument('--clips', help='where Send to Claude stores clips (default: see the module docstring)')
    a = ap.parse_args()
    global CLIPS
    if a.clips: CLIPS = Path(a.clips).resolve()
    ThreadingHTTPServer(('127.0.0.1', a.port), Handler).serve_forever()


if __name__ == '__main__':
    main()
