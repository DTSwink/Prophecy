"""Write Tools/star_kernel.png: the lens's point-spread pattern for Unreal's convolution bloom.

python Tools/make_star_kernel.py
A real lens with a cross-screen (star) filter spreads every very bright point into
a tight core, a soft halo and four thin spikes. Unreal convolves the whole frame
with this image, so only the brightest points (the distant lamps, hot glints)
show visible spikes. 16-bit greyscale keeps the faint spike tails.
"""
import pathlib
import numpy as np
from PIL import Image

N = 512
c = N // 2
y, x = np.mgrid[0:N, 0:N].astype(np.float64) - c
r = np.hypot(x, y)
core = np.exp(-(r / 1.2) ** 2)
halo = .02 * np.exp(-(r / 6.0) ** 2) + .002 * np.exp(-(r / 40.0) ** 2)
# Four spikes (horizontal and vertical), thin and fading with distance.
spike = lambda along, across: np.exp(-np.abs(along) / 70.0) * np.exp(-(across / .7) ** 2)
spikes = .2 * (spike(x, y) + spike(y, x))
k = core + halo + spikes
k /= k.max()
img = Image.fromarray(np.uint16(np.clip(k, 0, 1) * 65535 + .5))
out = pathlib.Path(__file__).with_name('star_kernel.png')
img.save(out)
print(out)
