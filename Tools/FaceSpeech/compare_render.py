"""Bake + render one method's face animation for the 8 mockup lines, then build the comparison video.

usage:
  python compare_render.py bake <method> <frames.json>     # frames.json: {line: {"fps": f, "frames": [raw dict, ...]}}
  python compare_render.py video <out.mp4> <method> [<method> ...]
Renders at 25 fps, Boss head close-up (Workbench), one panel per method, labels, the line's audio.
"""
import sys, os, json, subprocess, numpy as np
sys.path.insert(0, '/home/claude/face')
S = '/tmp/claude-0/-home-claude/0fe64c57-808d-5039-ab94-85f914c99794/scratchpad/cmp/'
AUD = '/mnt/user-data/uploads/Prophecy/Saved/Speech/ab_apples_occ_fv_tag/v4/'
LINES = [f'{i:02d}_{s}' for i, s in enumerate(['S1', 'S2'] * 4)]
FPS = 25

def audio_len(n):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', AUD + n + '.mp3'], capture_output=True, text=True)
    return float(out.stdout.strip())

def resample(frames, fps, n_out):
    """linear resample a list of raw dicts to n_out frames at FPS"""
    keys = sorted({k for f in frames for k in f})
    A = np.array([[f.get(k, 0.0) for k in keys] for f in frames]) if frames else np.zeros((1, 0))
    t_in = np.arange(len(A)) / fps; t_out = np.arange(n_out) / FPS
    B = np.stack([np.interp(t_out, t_in, A[:, j]) for j in range(A.shape[1])], 1) if A.shape[1] else np.zeros((n_out, 0))
    return [{k: float(v) for k, v in zip(keys, row) if abs(v) > 1e-4} for row in B]

def bake(method, frames_json):
    from anim_bake import Baker
    B = Baker(); data = json.load(open(frames_json))
    os.makedirs(S + method, exist_ok=True)
    for n in LINES:
        if n not in data: continue
        nf = int(round(audio_len(n) * FPS)) + 1
        fr = resample(data[n]['frames'], data[n]['fps'], nf)
        D = np.stack([B.frame(f) for f in fr]).astype(np.float16)
        np.savez(S + f'{method}/{n}.npz', bidx=B.bidx, d=D)
        subprocess.run(['/home/claude/face/bl/bin/python', '/home/claude/face/anim_render_wb.py', S + f'{method}/{n}.npz',
                        S + f'{method}/{n}', '400', '500'], capture_output=True)
        print(method, n, nf, 'frames', flush=True)

def video(out, methods):
    parts = []
    for n in LINES:
        ins = []; filt = []
        for k, m in enumerate(methods):
            ins += ['-framerate', str(FPS), '-i', S + f'{m}/{n}/%05d.png']
            filt.append(f"[{k}:v]drawtext=text='{m}':x=12:y=12:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.5[v{k}]")
        ins += ['-i', AUD + n + '.mp3']
        stack = ''.join(f'[v{k}]' for k in range(len(methods))) + (f'hstack=inputs={len(methods)}[v]' if len(methods) > 1 else 'null[v]')
        p = S + f'part_{n}.mp4'
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', *ins, '-filter_complex', ';'.join(filt) + ';' + stack,
                        '-map', '[v]', '-map', f'{len(methods)}:a', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '23',
                        '-preset', 'veryfast', '-c:a', 'aac', '-shortest', p], check=True)
        parts.append(p)
    lst = S + 'parts.txt'; open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', out], check=True)

if __name__ == '__main__':
    if sys.argv[1] == 'bake': bake(sys.argv[2], sys.argv[3])
    else: video(sys.argv[2], sys.argv[3:])
