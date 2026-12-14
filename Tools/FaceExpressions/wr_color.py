"""Add skin colour to the wrinkle package (run after wr_build.py).

- Local blood displacement from Ada's cm1/cm2/cm3 maps (blanch where skin stretches, redden where it bunches),
  stored as RELATIVE change along one red direction (95-97% of the colour energy), in the spare B/A channels of
  T_Face_WrinkleMasks_3 (256): B = stretch layer (cm1+cm3), A = compress layer (cm2). Zero extra texture reads.
- T_Face_FlushRegion (128, 1 channel): where a whole-face flush shows (smoothed skin redness of Ada's map).
- preview/<expr>_C.png colour maps (Ada base colour as stand-in) for offline renders.
"""
import numpy as np, json
from PIL import Image
from scipy.ndimage import gaussian_filter
F = '/home/claude/face/'; M = F + 'dnacal/data/'; OUT = F + 'out/wrinkles/'
lin = lambda a: np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
srgb = lambda a: np.where(a <= 0.0031308, a * 12.92, 1.055 * np.clip(a, 0, None) ** (1 / 2.4) - 0.055)
L = lambda f: lin(np.asarray(Image.open(M + 'maps/' + f).convert('RGB'), np.float64) / 255)
base = L('head_color_map.tga')
DIR = np.array([0.955, 0.245, 0.167]); DIR /= np.linalg.norm(DIR)
SCALE = 0.35  # max |relative change| stored
A = dict(np.load(F + 'wr_A.npz'))
bd = np.maximum(base @ DIR, 1e-3)
rel = {k: ((L(f'head_{k}_color_map.tga') - base) @ DIR) / bd for k in ('cm1', 'cm2', 'cm3')}
E1 = A['wm1'] * np.abs(rel['cm1']) + 1e-6; E3 = A['wm3'] * np.abs(rel['cm3']) + 1e-6
c1 = (rel['cm1'] * E1 + rel['cm3'] * E3) / (E1 + E3) * np.clip((A['wm1'] + A['wm3']) * 4, 0, 1)
c2 = rel['cm2'] * np.clip(A['wm2'] * 4, 0, 1)
print('relative change p1/p99 stretch', np.percentile(c1, [1, 99]).round(3), 'compress', np.percentile(c2, [1, 99]).round(3))
def enc(x):
    lo = np.asarray(Image.fromarray(x.astype(np.float32)).resize((256, 256), Image.BOX))
    return np.round(np.clip(0.5 + lo / SCALE * 0.5, 0, 1) * 255).astype(np.uint8)
m3 = np.array(Image.open(OUT + 'T_Face_WrinkleMasks_3.png').convert('RGBA'))
assert m3[..., 2].max() == 0 and m3[..., 3].max() == 0, 'spare channels not empty'
m3[..., 2] = enc(c1); m3[..., 3] = enc(c2)
Image.fromarray(m3, 'RGBA').save(OUT + 'T_Face_WrinkleMasks_3.png')

# flush region (smoothed redness, face-limited)
r = base[..., 0] / np.maximum(base[..., 1], 1e-3); w = np.clip((r - 2.1) / 0.8, 0, 1)
wb = gaussian_filter(w, 18)
reg = np.clip((wb - np.percentile(wb, 40)) / (np.percentile(wb, 97) - np.percentile(wb, 40)), 0, 1)
# fade to zero along the head/body collar (same UV loop on every MetaHuman LOD3 head) so the body seam never shifts
from scipy.ndimage import distance_transform_edt
b = np.load(F + 'boss_dump.npz'); lm = b['loopmat']; lv = b['lv']
border = set(lv[lm == 7]) & set(lv[lm == 0])
uvs = np.array([u for v, u in zip(lv[lm == 7], b['uv'][lm == 7]) if v in border])
seed = np.ones((1024, 1024), bool)
for u in uvs:
    seed[int(np.clip((1 - u[1]) * 1024, 0, 1023)), int(np.clip(u[0] * 1024, 0, 1023))] = False
# connect the collar points into a curve by sampling between UV-nearest neighbours
from scipy.spatial import cKDTree
_, nn = cKDTree(uvs).query(uvs, k=3)
for i, js in enumerate(nn):
    for j in js[1:]:
        for t in np.linspace(0, 1, 40):
            q = uvs[i] * (1 - t) + uvs[j] * t
            seed[int(np.clip((1 - q[1]) * 1024, 0, 1023)), int(np.clip(q[0] * 1024, 0, 1023))] = False
dist = distance_transform_edt(seed)
reg = reg * np.clip((dist - 30) / 60, 0, 1)
Image.fromarray((reg * 255).astype(np.uint8)).resize((128, 128), Image.BOX).save(OUT + 'T_Face_FlushRegion.png')

lay = json.load(open(OUT + 'wrinkle_layout.json'))
lay['channels'] = [c for c in lay['channels'] if not (c['texture'] == 'T_Face_WrinkleMasks_3' and c['channel'] in 'BA')]
lay['channels'] += [dict(texture='T_Face_WrinkleMasks_3', channel='B', colour='stretch layer relative blood change, 0.5 = none, +-%.2f' % SCALE),
                    dict(texture='T_Face_WrinkleMasks_3', channel='A', colour='compress layer relative blood change, 0.5 = none, +-%.2f' % SCALE)]
lay['colour'] = dict(direction_linear=DIR.round(4).tolist(), scale=SCALE, flush_region='T_Face_FlushRegion (128, R)',
                     flush='saturate(.6 Effort + .8 Shout + .6 Anger + .35 Pain + FlushExtra) * FlushStrength', pale='PaleStrength * smoothstep(0,1,(GameTime-DeathTime)/PaleDuration) once DeathTime>=0; independent of the Dead curve')
json.dump(lay, open(OUT + 'wrinkle_layout.json', 'w'), indent=1)

# ---- preview colour maps: exact same math as FaceWrinkles.hlsl colour path ----
def chan(f, c, res=1024):
    return np.asarray(Image.open(OUT + f).split()[c].resize((res, res), Image.BILINEAR), np.float64) / 255
m = [[chan(f'T_Face_WrinkleMasks_{t}.png', c) for c in range(4)] for t in range(4)]
fr = chan('T_Face_FlushRegion.png', 0)
names = ['Blink_L', 'Blink_R', 'JawOpen', 'Effort', 'Pain', 'Shout', 'Anger', 'Fear', 'Grin', 'Dead', 'LookDown']
def colour(p):
    bl = p['Blink_L'] + p['Dead'] + .7 * p['LookDown']; br = p['Blink_R'] + p['Dead'] + .7 * p['LookDown']
    ws = np.clip(m[0][0] * bl + m[0][1] * br + m[0][2] * p['JawOpen'] + m[0][3] * p['Effort'] + m[1][1] * p['Pain'] + m[1][3] * p['Shout'] + m[2][1] * p['Anger'] + m[2][3] * p['Fear'] + m[3][1] * p['Grin'], 0, 1)
    wc = np.clip(m[1][0] * p['Effort'] + m[1][2] * p['Pain'] + m[2][0] * p['Shout'] + m[2][2] * p['Anger'] + m[3][0] * p['Fear'], 0, 1)
    c = base.copy()
    s = ws * (m[3][2] * 2 - 1) * SCALE + wc * (m[3][3] * 2 - 1) * SCALE
    c = c + (s * (c @ DIR))[..., None] * DIR
    flush = np.clip(.6 * p['Effort'] + .8 * p['Shout'] + .6 * p['Anger'] + .35 * p['Pain'], 0, 1)
    c = c * (1 + (flush * fr)[..., None] * (np.array([1.0, 0.78, 0.80]) - 1))
    t = np.clip(p.get('PaleT', 1.0 if p['Dead'] > 0 else 0.0), 0, 1); pale = t * t * (3 - 2 * t)  # smoothstep of elapsed/PaleDuration
    lum = c @ np.array([.2126, .7152, .0722])
    c = c + 0.35 * pale * (lum[..., None] * np.array([0.95, 0.97, 1.0]) * 1.05 - c)
    return c
for e in names + ['Neutral']:
    p = {k: 0.0 for k in names}
    if e in p: p[e] = 1.0
    Image.fromarray(np.round(np.clip(srgb(colour(p)), 0, 1) * 255).astype(np.uint8)).save(OUT + f'preview/{e}_C.png')
for k, t in enumerate((0.0, 0.25, 0.5, 0.75, 1.0)):
    p = {k2: 0.0 for k2 in names}; p['Dead'] = 1.0; p['PaleT'] = t
    Image.fromarray(np.round(np.clip(srgb(colour(p)), 0, 1) * 255).astype(np.uint8)).save(OUT + f'preview/DeadT{k}_C.png')
print('colour done')
