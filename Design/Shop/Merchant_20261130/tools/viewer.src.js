// The shop's 3D object view: one item on an invisible floor, lit from the upper left, turned by dragging.
import * as THREE from 'three';

const DEG = Math.PI / 180;

function create(canvas, opt) {
  const O = Object.assign({ base: 'models/', unitPx: 440, viewH: 736.7, viewW: 798.4, cx: 417, cy: 262, fov: 24, el: 13, onState() {} }, opt || {});
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = 1.0;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.VSMShadowMap;
  renderer.setClearColor(0x000000, 0);
  const scene = new THREE.Scene();
  // surroundings for reflections and soft fill: a warm plastered room, brightest toward the window at the upper left
  const ec = document.createElement('canvas'); ec.width = 512; ec.height = 256; const ex = ec.getContext('2d');
  const eg = ex.createLinearGradient(0, 0, 0, 256); eg.addColorStop(0, '#fbf4e8'); eg.addColorStop(.42, '#ecdcc4'); eg.addColorStop(.56, '#b9a188'); eg.addColorStop(1, '#6a5442');
  ex.fillStyle = eg; ex.fillRect(0, 0, 512, 256);
  const glow = (u, v, r, col) => { for (const du of [-512, 0, 512]) { const g = ex.createRadialGradient(u * 512 + du, v * 256, 0, u * 512 + du, v * 256, r); g.addColorStop(0, col); g.addColorStop(1, 'rgba(255,255,255,0)'); ex.fillStyle = g; ex.fillRect(0, 0, 512, 256); } };
  glow(.87, .20, 90, 'rgba(255,252,240,1)'); glow(.87, .20, 40, 'rgba(255,255,255,1)'); glow(.30, .30, 70, 'rgba(255,240,215,.75)'); glow(.62, .12, 60, 'rgba(255,246,228,.6)');
  const et = new THREE.CanvasTexture(ec); et.mapping = THREE.EquirectangularReflectionMapping; et.colorSpace = THREE.SRGBColorSpace;
  const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromEquirectangular(et).texture; scene.environmentIntensity = 0.85;
  const key = new THREE.DirectionalLight(0xffdcb0, 3.3); key.position.set(-2.3, 4.6, 2.5); key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024); key.shadow.radius = 16; key.shadow.blurSamples = 25; key.shadow.bias = -0.0006; key.shadow.normalBias = 0.02;
  const sc = key.shadow.camera; sc.left = -1.5; sc.right = 1.5; sc.top = 1.7; sc.bottom = -1.3; sc.near = 0.5; sc.far = 12; sc.updateProjectionMatrix();
  scene.add(key);
  const rim = new THREE.DirectionalLight(0xffe6cc, 0.7); rim.position.set(2.8, 2.2, -2.4); scene.add(rim);
  scene.add(new THREE.HemisphereLight(0xffe9cf, 0x7a4a26, 0.15));
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(8, 8), new THREE.ShadowMaterial({ color: 0x5a2c0a, opacity: 0.24 }));
  floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
  // a soft contact shade right under the object
  const bc = document.createElement('canvas'); bc.width = bc.height = 128; const bx = bc.getContext('2d');
  const gr = bx.createRadialGradient(64, 64, 0, 64, 64, 64); gr.addColorStop(0, 'rgba(70,32,8,.62)'); gr.addColorStop(.55, 'rgba(70,32,8,.22)'); gr.addColorStop(1, 'rgba(70,32,8,0)');
  bx.fillStyle = gr; bx.fillRect(0, 0, 128, 128);
  const blob = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(bc), transparent: true, depthWrite: false, toneMapped: false }));
  blob.rotation.x = -Math.PI / 2; blob.position.y = 0.002; scene.add(blob);
  const pivot = new THREE.Group(); scene.add(pivot);
  const camera = new THREE.PerspectiveCamera(O.fov, O.viewW / O.viewH, 0.1, 50);
  const clay = new THREE.MeshStandardMaterial({ color: 0xbdb5aa, roughness: 0.78, metalness: 0 });
  const texLoader = new THREE.TextureLoader(), cache = new Map();
  let shiftY = 0, W = 1, H = 1, cur = null, curId = null, isClay = false, spin = 0, raf = 0, last = 0;
  const st = { yaw: 0, el: O.el * DEG, zoom: 1, vyaw: 0, tyaw: null, tel: null, tzoom: null, intro: 0 };
  let dirty = true;

  function tex(url, srgb) {
    return new Promise(res => texLoader.load(url, t => { t.flipY = false; t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = renderer.capabilities.getMaxAnisotropy(); res(t); }, undefined, () => res(null)));
  }
  function load(id, cfg) {
    if (cache.has(id)) return cache.get(id);
    const p = (async () => {
      // geometry: a JSON mesh with base64 buffers (16-bit positions inside the bounding box, 16-bit normals and UVs)
      const j = await (await fetch(O.base + id + '.json')).json();
      const dec = (s, T) => { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return new T(u.buffer); };
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.BufferAttribute(dec(j.pos, Uint16Array), 3, true));
      geo.setAttribute('normal', new THREE.BufferAttribute(dec(j.nrm, Int16Array), 3, true));
      geo.setAttribute('uv', new THREE.BufferAttribute(dec(j.uv, Uint16Array), 2, true));
      geo.setIndex(new THREE.BufferAttribute(dec(j.idx, j.index === 16 ? Uint16Array : Uint32Array), 1));
      const mesh = new THREE.Mesh(geo); mesh.position.fromArray(j.min); mesh.scale.fromArray(j.size);
      const gltf = { scene: new THREE.Group() }; gltf.scene.add(mesh);
      const [map, orm, nrm] = await Promise.all([tex(O.base + id + '_bc.webp', true), tex(O.base + id + '_orm.webp', false), tex(O.base + id + '_n.webp', false)]);
      const mat = new THREE.MeshPhysicalMaterial({ map, aoMap: orm, roughnessMap: orm, metalnessMap: orm, normalMap: nrm, roughness: 1, metalness: 1, aoMapIntensity: cfg.ao ?? 1,
        normalScale: new THREE.Vector2(cfg.bump ?? 1, -(cfg.bump ?? 1)), envMapIntensity: cfg.env ?? 1 });
      if (cfg.tint) mat.color.setRGB(cfg.tint[0], cfg.tint[1], cfg.tint[2]);
      if (cfg.sheen) { mat.sheen = cfg.sheen; mat.sheenRoughness = 0.55; mat.sheenColor = new THREE.Color(cfg.sheenColor || 0xffd9b0); }
      const model = new THREE.Group(); const inner = new THREE.Group(); inner.add(gltf.scene); model.add(inner);
      gltf.scene.traverse(o => { if (o.isMesh) { o.material = mat; o.castShadow = true; o.receiveShadow = true; o.userData.mat = mat; } });
      inner.rotation.set((cfg.tilt?.[0] || 0) * DEG, 0, (cfg.tilt?.[1] || 0) * DEG);
      model.updateMatrixWorld(true);
      const box = new THREE.Box3().setFromObject(model), size = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3());
      const s = (cfg.fit || 1) / Math.max(size.y, size.x * 0.92, size.z * 0.92);
      inner.position.set(-c.x, -box.min.y, -c.z); model.scale.setScalar(s); model.position.y = cfg.hover || 0;
      return { model, h: size.y * s + (cfg.hover || 0), r: Math.max(size.x, size.z) * s, cfg, mat };
    })();
    cache.set(id, p); return p;
  }
  function applyMat() {
    if (!cur) return;
    cur.model.traverse(o => { if (o.isMesh) o.material = isClay ? clay : o.userData.mat; }); dirty = true; kick();
  }
  async function show(id, cfg) {
    curId = id; O.onState('loading', id);
    let it; try { it = await load(id, cfg); } catch (e) { if (curId === id) O.onState('error', id); return; }
    if (curId !== id) return;
    if (cur) pivot.remove(cur.model);
    cur = it; pivot.add(it.model); applyMat();
    blob.scale.set(it.r * 1.7, it.r * 1.25, 1); blob.material.opacity = cfg.blob ?? 0.8;
    st.el = (cfg.el ?? O.el) * DEG; st.zoom = 1; st.vyaw = 0; st.tel = st.tzoom = null;
    st.yaw = (cfg.yaw || 0) * DEG + 0.55; st.tyaw = (cfg.yaw || 0) * DEG; st.intro = 1;
    dirty = true; kick(); O.onState('ready', id);
  }
  function resize(w, h, dpr) {
    W = Math.max(2, Math.round(w)); H = Math.max(2, Math.round(h)); renderer.setPixelRatio(Math.min(dpr || 1, 3)); renderer.setSize(W, H, false);
    camera.aspect = W / H; dirty = true; kick();
  }
  function frame(t) {
    raf = 0; const dt = Math.min(0.05, (t - last) / 1000 || 0.016); last = t; let moving = false;
    if (st.tyaw != null) { const d = st.tyaw - st.yaw; st.yaw += d * Math.min(1, dt * 7); if (Math.abs(d) < 0.002) { st.yaw = st.tyaw; st.tyaw = null; st.intro = 0; } moving = true; }
    else if (Math.abs(st.vyaw) > 0.02) { st.yaw += st.vyaw * dt; st.vyaw *= Math.exp(-dt * 3.2); moving = true; }
    else if (spin && !drag) { st.yaw += spin * dt; moving = true; }
    if (st.tel != null) { const d = st.tel - st.el; st.el += d * Math.min(1, dt * 7); if (Math.abs(d) < 0.002) { st.el = st.tel; st.tel = null; } moving = true; }
    if (st.tzoom != null) { const d = st.tzoom - st.zoom; st.zoom += d * Math.min(1, dt * 9); if (Math.abs(d) < 0.002) { st.zoom = st.tzoom; st.tzoom = null; } moving = true; }
    if (cur) {
      pivot.rotation.y = st.yaw;
      const k = W / O.viewW, D = O.viewH / (2 * Math.tan(O.fov * DEG / 2) * O.unitPx) / st.zoom;
      const ty = cur.h / 2 + (cur.cfg.lift || 0);
      camera.position.set(0, ty + D * Math.sin(st.el), D * Math.cos(st.el)); camera.lookAt(0, ty, 0);
      camera.setViewOffset(W, H, -(O.cx - O.viewW / 2 + (cur.cfg.dx || 0)) * k, -(O.cy - O.viewH / 2 + (cur.cfg.dy || 0) - shiftY) * k, W, H);
      renderer.render(scene, camera);
    }
    dirty = false; if (moving) kick();
  }
  function kick() { if (!raf) raf = requestAnimationFrame(frame); }
  // dragging turns the object; up and down tips the view
  let drag = null;
  canvas.addEventListener('pointerdown', e => { if (e.button) return; drag = { x: e.clientX, y: e.clientY, t: performance.now(), v: 0 }; st.tyaw = null; st.vyaw = 0; canvas.setPointerCapture(e.pointerId); canvas.classList.add('drag'); });
  canvas.addEventListener('pointermove', e => {
    if (!drag) return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y, now = performance.now(), dt = Math.max(1, now - drag.t) / 1000;
    const sens = 2.9 / Math.max(240, canvas.getBoundingClientRect().width);
    st.yaw += dx * sens * 2.2; st.el = Math.min(58 * DEG, Math.max(-6 * DEG, st.el + dy * sens * 1.1)); st.tel = null;
    drag.v = drag.v * 0.5 + (dx * sens * 2.2 / dt) * 0.5; drag.x = e.clientX; drag.y = e.clientY; drag.t = now; kick();
  });
  const end = e => { if (!drag) return; if (performance.now() - drag.t < 80) st.vyaw = Math.max(-9, Math.min(9, drag.v)); drag = null; canvas.classList.remove('drag'); kick(); };
  canvas.addEventListener('pointerup', end); canvas.addEventListener('pointercancel', end);
  canvas.addEventListener('wheel', e => { e.preventDefault(); st.tzoom = Math.min(1.6, Math.max(0.7, (st.tzoom ?? st.zoom) * Math.exp(-e.deltaY * 0.0012))); kick(); }, { passive: false });
  function reset() { if (!cur) return; const y0 = (cur.cfg.yaw || 0) * DEG; st.yaw = y0 + ((((st.yaw - y0) % (2 * Math.PI)) + 3 * Math.PI) % (2 * Math.PI) - Math.PI); st.tyaw = y0; st.tel = (cur.cfg.el ?? O.el) * DEG; st.tzoom = 1; st.vyaw = 0; kick(); }
  canvas.addEventListener('dblclick', reset);
  return {
    show, resize, reset, preload: (id, cfg) => load(id, cfg).catch(() => {}),
    turn(d) { st.tyaw = null; st.vyaw = d; kick(); },
    setClay(b) { isClay = !!b; applyMat(); }, setSpin(v) { spin = v; kick(); },
    setLook(o) { if (o.shiftY != null) shiftY = o.shiftY; if (o.exposure != null) renderer.toneMappingExposure = o.exposure; if (o.shadow != null) { floor.material.opacity = 0.24 * o.shadow; blob.visible = o.shadow > 0.01; blob.material.opacity = Math.min(1, 0.8 * o.shadow); } dirty = true; kick(); },
    get state() { return { yaw: st.yaw, el: st.el, zoom: st.zoom }; },
  };
}
window.ShopViewer = { create };
