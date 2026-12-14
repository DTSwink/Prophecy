"""Move every piece of lettering onto the reference's own ink: left edge, width (letter spacing) and baseline."""
import asyncio, json, numpy as np, cv2
from playwright.async_api import async_playwright
ref = cv2.cvtColor(cv2.imread('sr/ref2x.png'), cv2.COLOR_BGR2GRAY).astype(np.float32)
BOX = {0: (108, 160, 300, 205), 1: (108, 226, 320, 267), 2: (108, 296, 352, 341), 3: (108, 361, 330, 404), 4: (108, 422, 335, 464), 5: (108, 485, 318, 527), 6: (108, 545, 322, 591), 7: (108, 607, 300, 651),
       'qty': (598, 772, 632, 814), 'price': (984, 774, 1040, 816), 'gold': (308, 804, 388, 842)}
def ink(img, b, thr):
    r = img[b[1] * 2:b[3] * 2, b[0] * 2:b[2] * 2]; m = r < thr
    ys = np.where(m.sum(1) > 0)[0]; xs = np.where(m.sum(0) > 0)[0]
    # baseline = lowest row that still has a lot of ink (ignores descenders, commas and brackets)
    rows = m.sum(1).astype(np.float32); body = np.where(rows > rows.max() * .45)[0]
    cols = m.sum(0) > 0; gap = (0, 0); run = 0     # widest empty gap inside the ink = the word space
    for i in range(xs.min(), xs.max() + 1):
        run = 0 if cols[i] else run + 1
        if run > gap[1] - gap[0]: gap = (i - run + 1, i + 1)
    return dict(x0=b[0] + xs.min() / 2, x1=b[0] + (xs.max() + 1) / 2, top=b[1] + body.min() / 2, base=b[1] + (body.max() + 1) / 2, ytop=b[1] + ys.min() / 2, g0=b[0] + gap[0] / 2, g1=b[0] + gap[1] / 2, m=m)
def shift(a, b):   # vertical offset that best lines up two ink masks
    pa = a['m'].sum(1).astype(np.float32); pb = b['m'].sum(1).astype(np.float32); best = (1e18, 0)
    for d in range(-16, 17):
        e = float(((np.roll(pb, d) / max(pb.max(), 1) - pa / max(pa.max(), 1)) ** 2).sum())
        if e < best[0]: best = (e, d)
    return best[1] / 2
RI = {k: ink(ref, b, 135) for k, b in BOX.items()}
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': 1269, 'height': 952}, device_scale_factor=2)
        for it in range(4):
            import subprocess; subprocess.run(['python3', 'build.py'], capture_output=True)
            await pg.goto('http://127.0.0.1:8765/index.html?c=%d' % it); await pg.wait_for_timeout(1200)
            await pg.add_style_tag(content='#world,#wall,#view,#plate,.spr,#tune,#ref{display:none!important}body{background:#fff!important}.t{color:#000!important}')
            await pg.wait_for_timeout(200); await pg.screenshot(path='/tmp/calib.png')
            mine = cv2.cvtColor(cv2.imread('/tmp/calib.png'), cv2.COLOR_BGR2GRAY).astype(np.float32)
            L = json.load(open('layout.json')); worst = 0; rep = []; hs = []
            for k, bx in BOX.items():
                r = RI[k]; m = ink(mine, bx, 128); dx = r['x0'] - m['x0']; dw = (r['x1'] - r['x0']) - (m['x1'] - m['x0']); dy = shift(r, m)
                worst = max(worst, abs(dx), abs(dw), abs(dy)); rep.append((k, round(dx, 2), round(dw, 2), round(dy, 2), round((r['base'] - r['top']), 1), round(m['base'] - m['top'], 1)))
                if isinstance(k, int):
                    i = L['items'][k]; n = len(i['name']); i['x'] = round(i['x'] + dx, 2); i['y'] = round(i['y'] + dy, 2)
                    if '(' in i['name']:   # first word sets the letter spacing, the rest goes into the word space
                        n1 = i['name'].index(' '); d1 = (r['g0'] - r['x0']) - (m['g0'] - m['x0']); dl = d1 / (n1 - 1); i['ls'] = round(i['ls'] + dl, 3)
                        d2 = (r['x1'] - r['g1']) - (m['x1'] - m['g1']); i['ls2'] = round(i.get('ls2', i['ls']) + d2 / 2, 3)
                        i['ws'] = round(i.get('ws', 0) + ((r['g1'] - r['g0']) - (m['g1'] - m['g0'])), 3)
                    else: i['ls'] = round(i['ls'] + dw / (n - 1), 3)
                    if k in (0, 1, 3, 4, 5): hs.append((r['base'] - r['ytop']) / (m['base'] - m['ytop']))
                else:
                    key = {'qty': 'qfs', 'price': 'pfs', 'gold': 'gfs'}[k]; rr = (r['base'] - r['ytop']) / (m['base'] - m['ytop'])
                    if abs(rr - 1) > .006: L['geo'][key] = round(L['geo'][key] * rr, 2)
                if isinstance(k, int): pass
                elif k == 'qty': L['geo']['qtyY'] = round(L['geo']['qtyY'] + dy, 2); L['geo']['qtyDx'] = round(L['geo'].get('qtyDx', 0) + dx + dw / 2, 2)
                elif k == 'price': L['geo']['priceY'] = round(L['geo']['priceY'] + dy, 2); L['geo']['priceX'] = round(L['geo']['priceX'] + dx, 2); L['geo']['priceInk'] = [r['x0'], r['x1']]
                elif k == 'gold': L['geo']['goldY'] = round(L['geo']['goldY'] + dy, 2); L['geo']['goldR'] = round(L['geo']['goldR'] + (r['x1'] - m['x1']), 2)
            hr = float(np.mean(hs)); L['fs'] = round(L['fs'] * hr, 2) if abs(hr - 1) > .4 else L['fs']; print('   size ratio', round(hr, 4), 'fs', L['fs'], L['geo']['qfs'], L['geo']['pfs'], L['geo']['gfs'])
            json.dump(L, open('layout.json', 'w'), indent=1); print(it, 'worst', round(worst, 2), rep if it in (0, 3) else '')
            if worst < .3: break
        await b.close()
asyncio.run(main())
