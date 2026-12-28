// 3D viewer of the style samples. One model at a time: <div class="viewer" data-styles="../assets/styles.json" data-style="suburb">
// data-picker adds the row of buttons that switches between the styles (the URL hash keeps the choice).
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { MeshoptDecoder as PlainDecoder } from 'meshoptimizer/meshopt_decoder_reference.js';
import { Sky } from 'three/addons/objects/Sky.js';

const LIGHTS = {
  day: { sun: 5.2, colour: 0xfff1dc, height: 47, env: .62, exposure: .82, top: 0x7fb0e0, low: 0xdfe9f0 },
  evening: { sun: 4.6, colour: 0xffb877, height: 15, env: .5, exposure: .92, top: 0x7d95c4, low: 0xf6d2ac },
};
const el = (tag, cls, parent, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; parent?.append(e); return e; };
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

// WebAssembly where the page may use it, plain JavaScript where it may not
let fast = false;
const decoder = {
  supported: true, ready: (MeshoptDecoder.supported ? MeshoptDecoder.ready : Promise.reject()).then(() => { fast = true; }, () => {}),
  decodeGltfBuffer: (...a) => (fast ? MeshoptDecoder : PlainDecoder).decodeGltfBuffer(...a),
};

class Viewer {
  constructor(host, styles, base) {
    this.host = host; this.styles = styles; this.base = base;
    host.replaceChildren();
    const picker = host.hasAttribute('data-picker');
    if (picker) {
      this.tabs = el('div', 'viewer-tabs', host); this.tabs.setAttribute('role', 'group'); this.tabs.setAttribute('aria-label', 'Style');
      for (const s of styles) {
        const b = el('button', '', this.tabs, s.title); b.type = 'button'; b.dataset.style = s.name;
        b.onclick = () => { history.replaceState(null, '', '#' + s.name); this.open(s.name); };
      }
      addEventListener('hashchange', () => { const n = location.hash.slice(1); if (styles.some((s) => s.name === n)) this.open(n); });
    }
    this.stage = el('div', 'viewer-stage', host);
    this.poster = el('img', 'viewer-poster', this.stage); this.poster.alt = '';
    this.note = el('div', 'viewer-note', this.stage); this.note.setAttribute('role', 'status');
    this.words = el('span', '', this.note); this.bar = el('i', '', el('b', '', this.note));
    const tools = el('div', 'viewer-tools', this.stage);
    this.views = el('div', 'viewer-group', tools); this.views.setAttribute('role', 'group'); this.views.setAttribute('aria-label', 'Camera');
    const lights = el('div', 'viewer-group', tools); lights.setAttribute('role', 'group'); lights.setAttribute('aria-label', 'Light');
    for (const [k, t] of [['day', 'Day'], ['evening', 'Evening']]) { const b = el('button', '', lights, t); b.type = 'button'; b.dataset.light = k; b.onclick = () => this.light(k); }
    this.lights = lights;
    if (picker) { this.about = el('p', 'viewer-about', host); }
    el('p', 'viewer-help', host, 'Drag to turn, scroll or pinch to zoom, right-drag or two fingers to move. Double-click a spot to fly to it.');
    try { this.setup(); } catch (e) { console.error(e); this.broken = true; }
    const want = location.hash.slice(1);
    this.open(picker && styles.some((s) => s.name === want) ? want : host.dataset.style || styles[0].name);
  }

  setup() {
    const r = this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    r.setPixelRatio(Math.min(devicePixelRatio, 2));
    r.toneMapping = THREE.ACESFilmicToneMapping; r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap; r.shadowMap.autoUpdate = false;
    r.domElement.tabIndex = 0; r.domElement.setAttribute('role', 'img');
    this.stage.prepend(r.domElement);
    this.scene = new THREE.Scene(); this.camera = new THREE.PerspectiveCamera(38, 1, .2, 900);
    const c = this.controls = new OrbitControls(this.camera, r.domElement);
    c.enableDamping = true; c.dampingFactor = .08; c.maxPolarAngle = Math.PI * .497; c.minDistance = 1.5; c.maxDistance = 260; c.autoRotateSpeed = .5; c.zoomToCursor = true;
    c.addEventListener('start', () => { this.fly = null; c.autoRotate = false; this.mark(null); }); c.addEventListener('change', () => this.draw());
    const s = this.sun = new THREE.DirectionalLight(0xffffff, 4); s.castShadow = true; s.shadow.mapSize.setScalar(Math.min(4096, r.capabilities.maxTextureSize)); s.shadow.bias = -.0004; s.shadow.normalBias = .03;
    this.scene.add(s, s.target);
    this.dome = new THREE.Mesh(new THREE.SphereGeometry(700, 32, 16), new THREE.ShaderMaterial({
      side: THREE.BackSide, depthWrite: false, uniforms: { top: { value: new THREE.Color() }, low: { value: new THREE.Color() } },
      vertexShader: 'varying vec3 p;void main(){p=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
      fragmentShader: 'uniform vec3 top,low;varying vec3 p;void main(){float h=normalize(p).y;gl_FragColor=vec4(mix(low,top,pow(clamp(h*1.5,0.,1.),.6)),1.);\n#include <colorspace_fragment>\n}' }));
    this.scene.add(this.dome);
    this.floor = new THREE.Mesh(new THREE.CircleGeometry(690, 64), new THREE.MeshStandardMaterial({ color: 0xc9c4ba, roughness: 1 })); this.floor.rotation.x = -Math.PI / 2; this.floor.receiveShadow = true;
    this.scene.add(this.floor); this.scene.fog = new THREE.Fog(0xffffff, 170, 640);
    this.pmrem = new THREE.PMREMGenerator(r);
    const l = this.loader = new GLTFLoader(); l.setMeshoptDecoder(decoder);
    l.register((p) => { p.textureLoader = new THREE.TextureLoader(p.options.manager); return { name: 'plain_images' }; });   // (no fetch of blob: addresses, some hosts forbid it)
    new ResizeObserver(() => this.size()).observe(this.stage);
    new IntersectionObserver(([e]) => { this.seen = e.isIntersecting; this.draw(); }).observe(this.stage);
    r.domElement.addEventListener('dblclick', (e) => this.aim(e));
    r.domElement.addEventListener('keydown', (e) => this.key(e));
    this.light('day');
  }

  size() {
    const w = this.stage.clientWidth, h = this.stage.clientHeight; if (!w || !h) return;
    this.renderer.setSize(w, h, false); this.camera.aspect = w / h; this.camera.updateProjectionMatrix(); this.draw();
  }

  light(k) {
    const L = LIGHTS[k]; this.lit = k; for (const b of this.lights.children) b.setAttribute('aria-pressed', b.dataset.light === k);
    this.sun.intensity = L.sun; this.sun.color.set(L.colour); this.renderer.toneMappingExposure = L.exposure;
    this.dome.material.uniforms.top.value.set(L.top); this.dome.material.uniforms.low.value.set(L.low); this.scene.fog.color.set(L.low); this.floor.material.color.set(k === 'day' ? 0xc9c4ba : 0xb8a28c);
    this.place();
    const sky = new Sky(); sky.scale.setScalar(500); const u = sky.material.uniforms;
    u.turbidity.value = k === 'day' ? 3 : 7; u.rayleigh.value = k === 'day' ? 1.1 : 2.2; u.mieCoefficient.value = .004; u.mieDirectionalG.value = .8; u.sunPosition.value.copy(this.dir).multiplyScalar(100);
    const s = new THREE.Scene(); s.add(sky);
    const ground = new THREE.Mesh(new THREE.CircleGeometry(480, 32), new THREE.MeshBasicMaterial({ color: k === 'day' ? 0x8c867b : 0x6d5c4d })); ground.rotation.x = -Math.PI / 2; ground.position.y = -4; s.add(ground);
    const was = this.scene.environment; this.renderer.toneMapping = THREE.NoToneMapping;
    this.scene.environment = this.pmrem.fromScene(s, .02, .1, 1000).texture; this.renderer.toneMapping = THREE.ACESFilmicToneMapping; was?.dispose();
    this.scene.environmentIntensity = L.env; sky.geometry.dispose(); sky.material.dispose(); this.draw();
  }

  place() {                                                    // the sun, behind the photographer's shoulder, and its shadow box
    const a = THREE.MathUtils.degToRad(this.style?.sun ?? -10), h = THREE.MathUtils.degToRad(LIGHTS[this.lit].height), R = this.radius ?? 60;
    this.dir = new THREE.Vector3(Math.cos(a) * Math.cos(h), Math.sin(h), -Math.sin(a) * Math.cos(h));
    this.sun.position.copy(this.dir).multiplyScalar(R * 3); const c = this.sun.shadow.camera; c.left = c.bottom = -R; c.right = c.top = R; c.near = R * .5; c.far = R * 5.5; c.updateProjectionMatrix();
    this.renderer.shadowMap.needsUpdate = true;
  }

  async open(name) {
    const s = this.styles.find((x) => x.name === name); this.style = s; const run = this.run = (this.run ?? 0) + 1;
    for (const b of this.tabs?.children ?? []) { const on = b.dataset.style === name; b.setAttribute('aria-pressed', on); if (on) { const t = this.tabs; t.scrollTo({ left: b.offsetLeft - (t.clientWidth - b.offsetWidth) / 2, behavior: calm ? 'auto' : 'smooth' }); } }
    if (this.about) { this.about.replaceChildren(s.about + ' '); const a = el('a', '', this.about, 'Photos and pieces of this style'); a.href = this.base + 'styles/' + name + '.html'; }
    this.stage.classList.remove('ready'); this.poster.src = `${this.base}photos/${name}_aerial.jpg`;
    this.views.replaceChildren(); this.bar.style.width = '0'; this.note.hidden = false;
    if (this.broken) { this.words.textContent = 'This browser cannot show 3D. Here is a photo of the model.'; this.bar.parentElement.hidden = true; return; }
    for (const [k, t] of [['aerial', 'From above'], ['street', 'Street'], ['corner', 'Corner']]) if (s.shots[k]) { const b = el('button', '', this.views, t); b.type = 'button'; b.dataset.view = k; b.onclick = () => this.view(k); }
    this.renderer.domElement.setAttribute('aria-label', '3D model: ' + s.title); this.clear();
    this.words.textContent = `Loading ${s.title}`;
    try {
      const data = await this.fetch(`${this.base}models/${name}.glb`, s.bytes, (n) => { if (run === this.run) { this.bar.style.width = Math.min(100, n / s.bytes * 100) + '%'; this.words.textContent = `Loading ${s.title}, ${(n / 1e6).toFixed(1)} of ${(s.bytes / 1e6).toFixed(1)} MB`; } }, () => run !== this.run);
      if (run !== this.run) return;
      this.words.textContent = `Preparing ${s.title}`;
      const from = data.byteLength / s.bytes * 100;      // the rest are its pictures, files that the styles share
      this.loader.manager.onProgress = (_, done, all) => { if (run === this.run) { this.bar.style.width = from + (100 - from) * done / all + '%'; this.words.textContent = `Loading the materials of ${s.title}, ${done} of ${all}`; } };
      await new Promise((r) => setTimeout(r, 30));
      const g = await this.loader.parseAsync(data, `${this.base}models/`); if (run !== this.run) return this.free(g.scene);
      this.show(g.scene);
    } catch (e) { if (run !== this.run) return; console.error(e); this.words.textContent = 'The 3D model could not be loaded. Here is a photo of it.'; this.bar.parentElement.hidden = true; }
  }

  async fetch(url, total, tick, stop) {
    const r = await fetch(url); if (!r.ok) throw new Error(url + ' ' + r.status);
    const out = [], rd = r.body.getReader(); let n = 0;
    for (;;) { const { done, value } = await rd.read(); if (done) break; if (stop()) { rd.cancel(); return null; } out.push(value); n += value.length; tick(n); }
    const all = new Uint8Array(n); let o = 0; for (const c of out) { all.set(c, o); o += c.length; } return all.buffer;
  }

  show(model) {
    const tex = this.renderer.capabilities.getMaxAnisotropy();
    model.traverse((o) => {
      if (!o.isMesh) return; const m = o.material; o.castShadow = !(m.transparent && m.opacity < .9) && !/^(Water|Sea|Glass)/.test(m.name); o.receiveShadow = true;
      for (const k of ['map', 'normalMap', 'roughnessMap']) if (m[k]) m[k].anisotropy = Math.min(8, tex);
      if (m.alphaTest > 0) m.shadowSide = THREE.DoubleSide;
      if (/^Foliage/.test(m.name) && !m.emissiveMap) { m.color.multiplyScalar(/Privet|Sophora|Olive/.test(m.name) ? .95 : 1.35); m.emissiveMap = m.map; m.emissive.set(0xffffff); m.emissiveIntensity = .13; }   // light coming through the leaves
    });
    this.model = model; this.scene.add(model);
    const box = new THREE.Box3().setFromObject(model), size = box.getSize(new THREE.Vector3()); this.radius = Math.hypot(size.x, size.z) / 2 + size.y * .4;
    this.floor.position.y = box.min.y - .02; this.place(); this.view('aerial', true); this.controls.autoRotate = !calm;
    this.renderer.compile(this.scene, this.camera); this.stage.classList.add('ready'); this.note.hidden = true; this.draw();
    this.host.dataset.shown = this.style.name; this.host.dispatchEvent(new CustomEvent('shown'));
  }

  free(g) { g.traverse((o) => { if (o.isMesh) { o.geometry.dispose(); for (const m of [].concat(o.material)) { for (const v of Object.values(m)) if (v?.isTexture) v.dispose(); m.dispose(); } } }); }
  clear() { if (this.model) { this.scene.remove(this.model); this.free(this.model); this.model = null; } delete this.host.dataset.shown; }

  view(k, now) {
    const [p, t, mm] = this.style.shots[k], at = new THREE.Vector3(p[0], p[2], -p[1]), to = new THREE.Vector3(t[0], t[2], -t[1]);
    const narrow = Math.max(1, .9 / this.camera.aspect); const fov = 2 * Math.atan(18 / mm / this.camera.aspect) * 180 / Math.PI;
    if (k === 'aerial') at.sub(to).multiplyScalar(narrow * 1.02).add(to); else to.sub(at).setLength(Math.min(to.length(), 14)).add(at);
    this.controls.autoRotate = false; this.mark(k); this.go(at, to, Math.min(72, Math.max(34, fov)), now);
  }

  go(at, to, fov, now) {
    if (now || calm) { this.fly = null; this.camera.position.copy(at); this.controls.target.copy(to); this.camera.fov = fov; this.camera.updateProjectionMatrix(); this.controls.update(); return this.draw(); }
    this.fly = { t0: performance.now(), a: this.camera.position.clone(), b: at, c: this.controls.target.clone(), d: to, f: this.camera.fov, g: fov }; this.draw();
  }

  mark(k) { for (const b of this.views.children) b.setAttribute('aria-pressed', b.dataset.view === k); }

  aim(e) {
    if (!this.model) return; const b = this.renderer.domElement.getBoundingClientRect(), r = new THREE.Raycaster();
    r.setFromCamera(new THREE.Vector2((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2), this.camera);
    const h = r.intersectObject(this.model, true)[0]; if (!h) return;
    const d = this.camera.position.clone().sub(h.point), n = d.clone().setLength(Math.max(4, d.length() * .35)).add(h.point); n.y = Math.max(n.y, 1.6); this.controls.autoRotate = false; this.mark(null); this.go(n, h.point, this.camera.fov);
  }

  key(e) {
    const c = this.controls, o = new THREE.Spherical().setFromVector3(this.camera.position.clone().sub(c.target)); const k = e.key;
    if (k === 'ArrowLeft') o.theta -= .1; else if (k === 'ArrowRight') o.theta += .1; else if (k === 'ArrowUp') o.phi -= .07; else if (k === 'ArrowDown') o.phi += .07; else if (k === '+' || k === '=') o.radius *= .88; else if (k === '-') o.radius /= .88; else return;
    e.preventDefault(); c.autoRotate = false; o.phi = Math.min(c.maxPolarAngle, Math.max(.05, o.phi)); this.camera.position.setFromSpherical(o).add(c.target); c.update(); this.draw();
  }

  draw() { if (!this.busy && this.seen !== false) { this.busy = requestAnimationFrame(() => this.frame()); } }

  frame() {
    this.busy = 0; const f = this.fly;
    if (f) {
      const t = Math.min(1, (performance.now() - f.t0) / 1100), s = t * t * (3 - 2 * t);
      this.camera.position.lerpVectors(f.a, f.b, s); this.controls.target.lerpVectors(f.c, f.d, s); this.camera.fov = f.f + (f.g - f.f) * s; this.camera.updateProjectionMatrix(); if (t === 1) this.fly = null;
    }
    this.controls.update(); this.renderer.render(this.scene, this.camera);
    if (this.fly || this.controls.autoRotate) this.draw();
  }
}

for (const host of document.querySelectorAll('.viewer')) {
  const url = new URL(host.dataset.styles, location.href).href;
  fetch(url).then((r) => r.json()).then((s) => { host.viewer = new Viewer(host, s, host.dataset.styles.replace(/assets\/styles\.json$/, '')); }).catch((e) => { console.error(e); host.textContent = 'The list of styles could not be loaded.'; });
}
