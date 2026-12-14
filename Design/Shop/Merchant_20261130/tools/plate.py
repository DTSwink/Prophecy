"""Turn the reference picture into clean UI layers (all coordinates in reference px; the working image is 2x)."""
import numpy as np, cv2, json
from PIL import Image
S = 2
src = cv2.imread('sr/ref2x.png').astype(np.float32)          # BGR
H2, W2 = src.shape[:2]
img = src.copy()
def R(x0, y0, x1, y1): return slice(int(round(y0 * S)), int(round(y1 * S))), slice(int(round(x0 * S)), int(round(x1 * S)))
def lum(a): return a @ np.array([.114, .587, .299], np.float32)

def erase_dark(im, box, thr=14, grow=3, med=45):
    """Remove dark lettering inside box by inpainting."""
    sl = R(*box); reg = np.clip(im[sl], 0, 255).astype(np.uint8); L = cv2.cvtColor(reg, cv2.COLOR_BGR2GRAY)
    pad = cv2.copyMakeBorder(L, med, med, med, med, cv2.BORDER_REFLECT)
    bg = cv2.dilate(cv2.medianBlur(pad, med), np.ones((5, 5), np.uint8))[med:-med, med:-med]
    m = ((bg.astype(int) - L.astype(int)) > thr).astype(np.uint8)
    m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1, 2 * grow + 1)))
    out = cv2.inpaint(reg, m * 255, 7, cv2.INPAINT_TELEA).astype(np.float32)
    # give the filled strokes the grain of their surroundings
    hf = reg.astype(np.float32) - cv2.GaussianBlur(reg.astype(np.float32), (0, 0), 3)
    rng = np.random.default_rng(1); noise = rng.normal(0, max(1.0, float(hf[m == 0].std()) * .8), reg.shape[:2]).astype(np.float32)
    noise = cv2.GaussianBlur(noise, (0, 0), 1.0)[..., None]
    out = out + noise * (cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.5)[..., None])
    im[sl] = out; return m

GR = None
def fill_v(im, box, grain=True, sx=2.0):
    """Replace a box by a vertical blend of the rows just above and below it, plus parchment grain."""
    global GR
    sl = R(*box); h = sl[0].stop - sl[0].start; w = sl[1].stop - sl[1].start; y0, x0 = sl[0].start, sl[1].start
    top = cv2.GaussianBlur(im[y0 - 5:y0 - 1, x0:x0 + w].mean(0)[None], (0, 0), sx)[0]; bot = cv2.GaussianBlur(im[y0 + h + 1:y0 + h + 5, x0:x0 + w].mean(0)[None], (0, 0), sx)[0]
    t = ((np.arange(h, dtype=np.float32) + .5) / h)[:, None, None]; t = t * t * (3 - 2 * t)
    out = top[None] * (1 - t) + bot[None] * t
    if grain:
        if GR is None:
            g = src[R(70, 690, 250, 790)]; GR = g - cv2.GaussianBlur(g, (0, 0), 5)
        rng = np.random.default_rng(x0 * 7 + y0); gy, gx = GR.shape[:2]
        tile = np.zeros((h, w, 3), np.float32)
        for yy_ in range(0, h, gy):
            for xx_ in range(0, w, gx):
                g = GR[::rng.choice([1, -1]), ::rng.choice([1, -1])]; hh = min(gy, h - yy_); ww = min(gx, w - xx_); tile[yy_:yy_ + hh, xx_:xx_ + ww] = g[:hh, :ww]
        out = out + tile * .9
    # soften the left and right ends into what is there
    f = np.clip(np.minimum(np.arange(w) + .5, w - np.arange(w) - .5) / 10, 0, 1)[None, :, None]
    im[sl] = im[sl] * (1 - f) + out * f

def sprite(im, box, alpha):
    sl = R(*box); rgb = np.clip(im[sl], 0, 255).astype(np.uint8)[..., ::-1]
    return Image.fromarray(np.dstack([rgb, (np.clip(alpha, 0, 1) * 255).astype(np.uint8)]))
def feather_rect(h, w, f):
    y = np.minimum(np.arange(h) + .5, h - np.arange(h) - .5)[:, None]; x = np.minimum(np.arange(w) + .5, w - np.arange(w) - .5)[None]
    return np.clip(np.minimum(y, x) / f, 0, 1)

META = {}
# ---- 1. list lettering (rows 1, 2, 4..8) and the purse amount
ROWS = [(104, 161, 284, 205), (104, 228, 314, 267), None, (104, 362, 326, 404), (104, 424, 330, 464), (104, 487, 312, 527), (104, 547, 316, 591), (104, 609, 294, 651)]
for b in ROWS:
    if b: fill_v(img, b)
fill_v(img, (286, 804, 392, 842))
# ---- 2. coin stack by the purse amount -> sprite, then cleaned from the plate
CB = (258, 796, 310, 846)
sl = R(*CB); h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
sprite(src, CB, feather_rect(h, w, 10)).save('ui/assets/coin_s.png'); META['coin_s'] = CB
fill_v(img, (256, 798, 312, 845))
# ---- 3. selection cartouche -> sprite; the plate gets plain parchment and a rule in its place
CT = (56, 278, 402, 358)
car = src.copy(); fill_v(car, (108, 297.5, 372, 341), grain=True, sx=3)
sl = R(*CT); h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
# shape: long hexagon with pointed ends; a parchment margin above and below wipes the neighbouring rules
yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); X = xx / S + CT[0]; Y = yy / S + CT[1]
a = np.clip((X - 62) / 5, 0, 1) * np.clip((397 - X) / 5, 0, 1) * np.clip((Y - 278.5) / 3.5, 0, 1) * np.clip((357.5 - Y) / 3.5, 0, 1)
sprite(car, CT, a).save('ui/assets/cartouche.png'); META['cartouche'] = CT
fill_v(img, (61.5, 283, 397.5, 357), sx=1.2)
img[R(61.5, 283, 397.5, 357)] = img[R(61.5, 283, 397.5, 357)]
# clone the rule under row 4 (y = 414) to sit under row 3 (y = 349)
src_rule = img[R(96, 410, 362, 419)]; resid = src_rule - cv2.GaussianBlur(src_rule, (0, 0), sigmaX=1, sigmaY=9)
resid = src_rule - np.median(np.concatenate([img[R(96, 405, 362, 409)], img[R(96, 420, 362, 424)]]), axis=0)[None]
img[R(96, 345, 362, 354)] += resid
# ---- 4. bottom bar: amount and price digits, and the coin stack
fill_v(img, (598, 773, 632, 813), grain=False); fill_v(img, (982, 775, 1040, 814), grain=False)
PB = (934, 768, 984, 818)
sl = R(*PB); h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
sprite(src, PB, feather_rect(h, w, 8)).save('ui/assets/coin_l.png'); META['coin_l'] = PB
fill_v(img, (934, 773, 984, 816), grain=False)
# ---- 5. the hole for the 3D view: inside the showcase border, minus the bar
HX0, HY0, HX1, HY1, HR = 408.8, 111.3, 1207.2, 848.0, 24.5
BX0, BY0, BX1, BY1, BR = 439.7, 741.2, 1182.0, 844.5, 0
# corner notches: centre of the gold line's corner, and the radii of its outer edge (the reference's four corners differ)
NOTCH = [(442.3, 742.8, 15.1, 18.0), (1179.3, 742.8, 19.9, 16.7), (442.3, 843.0, 14.0, 15.5), (1179.3, 843.0, 12.2, 15.5)]
SS = 2   # supersample the mask
yy, xx = np.mgrid[0:H2 * SS, 0:W2 * SS].astype(np.float32); X = (xx + .5) / (S * SS); Y = (yy + .5) / (S * SS)
def rrect(X, Y, x0, y0, x1, y1, r):
    dx = np.maximum(np.maximum(x0 + r - X, X - (x1 - r)), 0); dy = np.maximum(np.maximum(y0 + r - Y, Y - (y1 - r)), 0)
    return (X >= x0) & (X <= x1) & (Y >= y0) & (Y <= y1) & (dx * dx + dy * dy <= r * r)
hole = rrect(X, Y, HX0, HY0, HX1, HY1, HR)
bar = (X >= BX0) & (X <= BX1) & (Y >= BY0) & (Y <= BY1)
for cx, cy, rx, ry in NOTCH: bar &= (((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2) >= 1
horn = cv2.fillPoly(np.zeros(X.shape, np.uint8), [np.array([[1157.2, 741.6], [1161.3, 738.2], [1162.2, 742.2]]) .dot(S * SS).astype(np.int32)], 1).astype(bool); bar |= horn
alpha = 1 - (hole & ~bar).astype(np.float32)
alpha = cv2.resize(alpha, (W2, H2), interpolation=cv2.INTER_AREA); alpha = cv2.GaussianBlur(alpha, (0, 0), .6)
plate = np.dstack([np.clip(img, 0, 255).astype(np.uint8)[..., ::-1], (alpha * 255).astype(np.uint8)])
Image.fromarray(plate).save('ui/assets/plate.png')
META.update(hole=[HX0, HY0, HX1, HY1, HR], bar=[BX0, BY0, BX1, BY1], notch=NOTCH)
json.dump(META, open('ui/assets/meta.json', 'w'))
Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)[..., ::-1]).save('ui/assets/plate_opaque.png')
print('ok')
