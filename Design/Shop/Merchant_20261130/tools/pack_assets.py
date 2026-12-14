import sys, os, json, numpy as np
from PIL import Image
os.makedirs('ui/models', exist_ok=True); os.makedirs('ui/assets', exist_ok=True)
def models(items):
    for it in items:
        if not os.path.exists(f'bake/{it}.json'): print('skip', it); continue
        bc = Image.open(f'bake/{it}_bc.png').convert('RGB'); bc.save(f'ui/models/{it}_bc.webp', 'WEBP', quality=90, method=6)
        ao, ro, me = [np.asarray(Image.open(f'bake/{it}_{k}.png').convert('L')) for k in ('ao', 'rough', 'metal')]
        orm = Image.fromarray(np.dstack([ao, ro, me])).resize((1024, 1024), Image.LANCZOS); orm.save(f'ui/models/{it}_orm.webp', 'WEBP', quality=90, method=6)
        n = Image.open(f'bake/{it}_n.png').convert('RGB').resize((1024, 1024), Image.LANCZOS); n.save(f'ui/models/{it}_n.webp', 'WEBP', quality=93, method=6)
        os.system(f'cp bake/{it}.glb ui/models/{it}.glb')
        print(it, {k: os.path.getsize(f'ui/models/{it}{k}') // 1024 for k in ('.glb', '_bc.webp', '_orm.webp', '_n.webp')}, json.load(open(f'bake/{it}.json'))['tris'])
def ui():
    Image.open('ui/assets/plate.png').save('ui/plate.webp', 'WEBP', quality=93, method=6, alpha_quality=100)
    Image.open('ui/assets/wall.png').save('ui/wall.webp', 'WEBP', quality=92, method=6)
    for k in ('cartouche', 'coin_s', 'coin_l'): Image.open(f'ui/assets/{k}.png').save(f'ui/{k}.webp', 'WEBP', quality=96, method=6, alpha_quality=100)
    os.system('cp ui/assets/world.jpg ui/world.jpg'); Image.open('ref/ref.png').save('ui/ref.webp', 'WEBP', quality=92, method=6)
    print({f: os.path.getsize('ui/' + f) // 1024 for f in os.listdir('ui') if os.path.isfile('ui/' + f)})
if sys.argv[1] == 'ui': ui()
else: models(sys.argv[1].split(','))
