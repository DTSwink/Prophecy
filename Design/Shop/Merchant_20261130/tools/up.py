import cv2, numpy as np, time, sys
sr = cv2.dnn_superres.DnnSuperResImpl_create(); sr.readModel('EDSR_x2.pb'); sr.setModel('edsr', 2)
im = cv2.imread('../ref/ref.png'); H, W = im.shape[:2]
out = np.zeros((H*2, W*2, 3), np.float32); wsum = np.zeros((H*2, W*2, 1), np.float32)
T, O = 360, 24; t0 = time.time()
ys = list(range(0, H, T)); xs = list(range(0, W, T))
for y in ys:
    for x in xs:
        y0, y1, x0, x1 = max(0, y-O), min(H, y+T+O), max(0, x-O), min(W, x+T+O)
        up = sr.upsample(im[y0:y1, x0:x1]).astype(np.float32)
        h, w = up.shape[:2]
        wy = np.minimum(np.arange(h)+1, np.arange(h)[::-1]+1).clip(max=2*O).astype(np.float32)
        wx = np.minimum(np.arange(w)+1, np.arange(w)[::-1]+1).clip(max=2*O).astype(np.float32)
        wt = (wy[:, None]*wx[None, :])[..., None]
        out[y0*2:y1*2, x0*2:x1*2] += up*wt; wsum[y0*2:y1*2, x0*2:x1*2] += wt
        print(y, x, round(time.time()-t0), flush=True)
cv2.imwrite('ref2x.png', np.clip(out/wsum, 0, 255).astype(np.uint8)); print('DONE', flush=True)
