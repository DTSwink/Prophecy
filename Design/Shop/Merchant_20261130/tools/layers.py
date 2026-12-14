"""Wall behind the 3D object and the blurred world behind the board, both taken from the reference."""
import numpy as np, cv2
from PIL import Image
src2 = cv2.imread('sr/ref2x.png').astype(np.float32); src1 = cv2.imread('ref/ref.png').astype(np.float32)
def pushpull(img, known):
    """Fill unknown pixels smoothly from the known ones: normalised blurs, finest that reaches first."""
    out = np.zeros_like(img); acc = np.zeros(img.shape[:2], np.float32); k = known.astype(np.float32)
    for sig in (5, 10, 20, 40, 80, 160, 320):
        num = cv2.GaussianBlur(img * k[..., None], (0, 0), sig); den = cv2.GaussianBlur(k, (0, 0), sig)
        cand = num / np.maximum(den, 1e-5)[..., None]; wgt = np.clip(den * 6, 0, 1) * (1 - acc)
        out += cand * wgt[..., None]; acc += wgt
    out += cand * (1 - acc)[..., None]
    return out
# ---- wall
X0, Y0, X1, Y1 = 400, 103, 1216, 857; S = 2
wall = src2[Y0 * S:Y1 * S, X0 * S:X1 * S].copy(); h, w = wall.shape[:2]
unk = np.zeros((h, w), np.uint8)
P1 = [(588, 545), (612, 430), (636, 360), (640, 315), (610, 270), (620, 195), (646, 158), (730, 138), (870, 116), (968, 120), (1020, 160), (1040, 250), (1070, 300), (1110, 380), (1120, 548)]
P2 = [(400, 505), (1216, 505), (1216, 860), (400, 860)]
for P in (P1, P2): cv2.fillPoly(unk, [np.array([((x - X0) * S, (y - Y0) * S) for x, y in P], np.int32)], 1)
unk = cv2.dilate(unk, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
# the frame itself around the crop is not wall either
yy, xx = np.mgrid[0:h, 0:w]; fx = xx / S + X0; fy = yy / S + Y0
unk[(fx < 411) | (fx > 1205) | (fy < 114) | (fy > 846)] = 1
rnd = lambda x0, y0, r: ((fx - x0) ** 2 + (fy - y0) ** 2 > r * r)
unk[(fx < 436) & (fy < 139) & rnd(436, 139, 24)] = 1; unk[(fx > 1180) & (fy < 139) & rnd(1180, 139, 24)] = 1
known = 1 - unk.astype(np.float32)
smooth_known = cv2.GaussianBlur(wall, (0, 0), 3)
fill = pushpull(smooth_known, known); fill = cv2.GaussianBlur(fill, (0, 0), 14)
# keep the real wall where it shows, fading into the fill
m = cv2.GaussianBlur(known, (0, 0), 16); m = np.clip((m - .55) / .45, 0, 1)[..., None] * known[..., None]
m = cv2.GaussianBlur(m, (0, 0), 6)
if m.ndim == 2: m = m[..., None]
out = wall * m + fill * (1 - m)
# a little grain where the wall was rebuilt
rng = np.random.default_rng(3); tile = cv2.GaussianBlur(rng.normal(0, 2.2, (h, w, 1)).astype(np.float32), (0, 0), 1.6)[..., None] * np.ones((1, 1, 3), np.float32) * 2.2
out = out + tile * (1 - m) * .6
cv2.imwrite('ui/assets/wall.png', np.clip(out, 0, 255).astype(np.uint8))
print('wall', out.shape, 'box', (X0, Y0, X1, Y1))
# ---- world behind the board: the reference with the board taken out, mirrored outwards to twice the size
H, W = src1.shape[:2]; known = np.ones((H, W), np.float32); known[48:906, 12:1258] = 0
bg = pushpull(src1, known); bg = np.where(known[..., None] > 0, src1, cv2.GaussianBlur(bg, (0, 0), 20))
py, px = H // 2, W // 2
big = np.pad(bg, ((py, py), (px, px), (0, 0)), mode='edge')
yy, xx = np.mgrid[0:big.shape[0], 0:big.shape[1]]
d = np.maximum(np.maximum(px - xx, xx - (px + W - 1)), np.maximum(py - yy, yy - (py + H - 1))).astype(np.float32)
for sig, reach in ((26, 16), (70, 60), (150, 240)):
    blur = cv2.GaussianBlur(big, (0, 0), sig); t = np.clip(d / reach, 0, 1)[..., None]; big = big * (1 - t) + blur * t
big *= (1 - .30 * np.clip(d / 520, 0, 1))[..., None]
cv2.imwrite('ui/assets/world.jpg', np.clip(big, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 86]); print('world', big.shape)
