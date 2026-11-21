"""Turn UI art generated on pure black into straight-alpha PNGs for Slate.

python Tools/key_ui_art.py <source.png> <dest.png> <width>
Alpha comes from the brightest channel (boosted so solid metal stays opaque) and
colour is unpremultiplied, so the result over black reproduces the source
exactly. The image is cropped to its content and resized to <width> pixels;
the menu draws it at half that size in 1280x720 reference space (2x for a
clean bilinear minification).
"""
import sys
import numpy as np
from PIL import Image

src, dst, width = sys.argv[1], sys.argv[2], int(sys.argv[3])
rgb = np.asarray(Image.open(src).convert('RGB'), np.float32) / 255
peak = np.clip((rgb.max(2) - 6 / 255) / (1 - 6 / 255), 0, 1)
alpha = np.clip(peak / .45, 0, 1)
ys, xs = np.nonzero(alpha > .02)
pad = 6
y0, y1, x0, x1 = max(0, ys.min() - pad), min(rgb.shape[0], ys.max() + pad), max(0, xs.min() - pad), min(rgb.shape[1], xs.max() + pad)
colour = np.clip(rgb / np.maximum(alpha[..., None], 1e-4), 0, 1)
rgba = np.dstack([colour, alpha])[y0:y1, x0:x1]
# Resize premultiplied to avoid dark fringes, then unpremultiply again.
pm = rgba.copy(); pm[..., :3] *= pm[..., 3:]
h = round(width * pm.shape[0] / pm.shape[1])
chans = [np.asarray(Image.fromarray(pm[..., i]).resize((width, h), Image.LANCZOS)) for i in range(4)]
pm = np.clip(np.dstack(chans), 0, 1)
out = pm.copy(); out[..., :3] = np.clip(pm[..., :3] / np.maximum(pm[..., 3:], 1e-4), 0, 1)
Image.fromarray(np.uint8(out * 255 + .5), 'RGBA').save(dst)
print(dst, width, h, 'crop', (x0, y0, x1, y1))
