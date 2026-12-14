"""Small stdlib-only reconnect, wire-cap, and replay-throttle checks."""
import base64
import gzip
import json
import os
from pathlib import Path
import tempfile
import unittest
from bridge_meter import BridgeMeter
from telemetry_metered import respond


def decode(line):
    return json.loads(gzip.decompress(base64.b64decode(line)))


class MeteredTelemetryTest(unittest.TestCase):
    def test_cap_incremental_reconnect_and_allowlist(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            remote = root / 'remote'; remote.mkdir()
            local = root / 'local'; local.mkdir()
            (remote / 'replay.npz').write_bytes(os.urandom(90000))
            (remote / 'checkpoint.zip').write_bytes(os.urandom(90000))
            events = remote / 'events.out.tfevents.test'
            events.write_bytes(os.urandom(12000))
            (local / events.name).write_bytes(events.read_bytes()[:4000])
            (remote / 'status.json').write_text(json.dumps({'iteration': 123, 'evaluation': {'replay': {'replay_rows': [1, 2], 'big': list(range(10000))}}}))
            meter = BridgeMeter(root / 'cursor.json', local, 50000)
            request = dict(meter.seen, __control__={'max_response_bytes': 4096, 'allow_replay': False})
            wire = respond(remote, request)
            self.assertLessEqual(len(wire), 4096)
            files = decode(wire)
            self.assertNotIn('replay.npz', files)
            self.assertNotIn('checkpoint.zip', files)
            limited = respond(remote, {'__control__': {'max_response_bytes': 8192,
                              'allow_replay': True, 'replay_budget_bytes': 100000}})
            self.assertNotIn('replay.npz', decode(limited))
            self.assertEqual(files[events.name]['offset'], 4000)
            status = json.loads(base64.b64decode(files['status.json']['data']))
            self.assertEqual(status['evaluation']['replay'], {'row_count': 2})
            meter.charge(30000)
            reopened = BridgeMeter(root / 'cursor.json', local, 50000)
            self.assertEqual(reopened.remaining(), 20000)
            self.assertEqual(reopened.used(now=__import__('time').time()+3601), 0)
            received = b''
            request = {'__control__': {'max_response_bytes': 8192, 'allow_replay': True}}
            for _ in range(50):
                wire = respond(remote, request)
                self.assertLessEqual(len(wire), 8192)
                for name, item in decode(wire).items():
                    data = base64.b64decode(item['data'])
                    request[name] = dict(version=item['version'], size=item['offset']+len(data))
                    if name == 'replay.npz':
                        self.assertEqual(item['offset'], len(received))
                        received += data
                if len(received) == 90000:
                    break
            self.assertEqual(received, (remote / 'replay.npz').read_bytes())

    def test_partial_cursor_validation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'replay.part').write_bytes(b'123')
            meter = BridgeMeter(root / 'cursor.json', root, 50000)
            meter.seen['replay.npz'] = dict(size=3, complete=False, version=[1,10])
            meter.save()
            self.assertIn('replay.npz', BridgeMeter(root/'cursor.json', root, 50000).seen)
            (root / 'replay.part').write_bytes(b'1')
            self.assertNotIn('replay.npz', BridgeMeter(root/'cursor.json', root, 50000).seen)


if __name__ == '__main__':
    unittest.main()
