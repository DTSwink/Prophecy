"""ElevenLabs sound effects (run LOCALLY; the cloud session cannot reach the API). Standard library only.
  python Tools/Speech/el_sfx.py Tools/Speech/batches/<sfx>.json [--max 6]
JSON: {name, items: [{id, text, duration_seconds, prompt_influence}]} -> Saved/Speech/sfx/<name>/<id>.mp3
Key: env ELEVENLABS_API_KEY or the Windows user environment (never printed or written)."""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from el_generate import api_key, call, ROOT

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('batch'); ap.add_argument('--max', type=int, default=6); a = ap.parse_args()
    B = json.loads(Path(a.batch).read_text(encoding='utf8')); out = ROOT / 'Saved/Speech/sfx' / B['name']; out.mkdir(parents=True, exist_ok=True)
    items = [i for i in B['items'] if not (out / (i['id'] + '.mp3')).exists()][:a.max]
    key = api_key()
    if not key: sys.exit('ELEVENLABS_API_KEY not found')
    for it in items:
        body = {k: it[k] for k in ('text', 'duration_seconds', 'prompt_influence') if k in it}
        st, res = call(key, 'POST', '/v1/sound-generation?output_format=mp3_44100_128', body)
        if st == 200 and isinstance(res, (bytes, bytearray)): (out / (it['id'] + '.mp3')).write_bytes(res); print(it['id'], st, len(res))
        else: print(it['id'], st, (res.get('error') if isinstance(res, dict) else str(res))[:300])
    st, sub = call(key, 'GET', '/v1/user/subscription')
    if isinstance(sub, dict) and 'character_limit' in sub: print('credits left', sub['character_limit'] - sub['character_count'])

if __name__ == '__main__':
    main()
