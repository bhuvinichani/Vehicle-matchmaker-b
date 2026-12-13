"""
3D pieces for the Streamlit app. Streamlit has no 3D widget, so we embed small Three.js pages
with st.components.v1.html. The 3D models are drawn in code (no model files needed).

Three.js r128 is shipped with the project in static/three.min.js (served by Streamlit because
.streamlit/config.toml sets enableStaticServing = true), so the viewer also works offline.
If that local file cannot be loaded, the page falls back to the public CDN copy.
"""
import json

THREE_LOCAL = "app/static/three.min.js"
THREE_CDN = "https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"
# loadThree(callback): fetch the bundled file and run it (works even if the server sends the
# wrong MIME type, e.g. older Streamlit versions or some Windows setups); if that fails, use the CDN.
THREE_LOADER = """<script>
function loadThree(done, fail){
  if (window.THREE) return done();
  const cdn = () => { const s = document.createElement('script'); s.src = '%s';
    s.onload = done; s.onerror = fail; document.head.appendChild(s); };
  fetch('%s').then(r => { if (!r.ok) throw new Error(r.status); return r.text(); })
    .then(code => { (0, eval)(code); if (!window.THREE) throw new Error('no THREE'); done(); })
    .catch(cdn);
}
</script>""" % (THREE_CDN, THREE_LOCAL)

# ---- Hero: a live 3D sports car (drag to rotate) -------------------------------------------
_HERO_SCENE = r"""
/* ---- Studio reflections: procedural equirect with soft-boxes (gives the paint its highlights) ---- */
(function env() {
  const c = document.createElement('canvas'); c.width = 1024; c.height = 512; const x = c.getContext('2d');
  const g = x.createLinearGradient(0, 0, 0, 512); g.addColorStop(0, '#2a2f38'); g.addColorStop(.5, '#0c0e12'); g.addColorStop(1, '#050608');
  x.fillStyle = g; x.fillRect(0, 0, 1024, 512);
  const box = (px, py, w, h, col) => { x.fillStyle = col; x.fillRect(px, py, w, h); };
  box(120, 90, 260, 120, '#ffffff'); box(620, 100, 70, 220, '#ffe0c8'); box(800, 60, 120, 90, '#a8c8ff'); box(0, 230, 1024, 6, '#4a5160');
  const t = new T.CanvasTexture(c); t.mapping = T.EquirectangularReflectionMapping;
  scene.environment = new T.PMREMGenerator(renderer).fromEquirectangular(t).texture;
})();

/* ---- Lighting: one key, one rim, minimal ambient ---- */
const key = new T.DirectionalLight(0xfff1e0, 2.6); key.position.set(5, 8, 6); key.castShadow = true;
key.shadow.mapSize.set(1024, 1024); key.shadow.bias = -.0005; key.shadow.normalBias = .03;
Object.assign(key.shadow.camera, { left: -5, right: 5, top: 5, bottom: -5, near: 1, far: 30 });
const rim = new T.SpotLight(0xff6a2b, 9, 0, .8, .8); rim.position.set(-6, 3, -6); rim.target.position.set(0, .5, 0);
scene.add(key, rim, rim.target, new T.AmbientLight(0xffffff, .1));

/* ---- Materials ---- */
const M = {
  paint: new T.MeshPhysicalMaterial({ color: 0x1a1c21, metalness: .75, roughness: .36, clearcoat: .6, clearcoatRoughness: .25 }),
  glass: new T.MeshPhysicalMaterial({ color: 0x05070a, metalness: .9, roughness: .05, clearcoat: 1, envMapIntensity: 1.6 }),
  black: new T.MeshStandardMaterial({ color: 0x060708, roughness: .8 }),
  tire: new T.MeshStandardMaterial({ color: 0x0b0b0c, roughness: .9 }),
  rim: new T.MeshStandardMaterial({ color: 0x8c929c, metalness: 1, roughness: .25 }),
  acc: new T.MeshStandardMaterial({ color: 0xff5a1f, emissive: 0xff3a00, emissiveIntensity: 1.2, roughness: .4 }),
  led: new T.MeshBasicMaterial({ color: 0xfff4dc })
};

/* ---- The car, built procedurally. Front = +X, up = +Y, width = Z. ---- */
const car = new T.Group();
const mesh = (geo, mat, x = 0, y = 0, z = 0, parent = car) => { const m = new T.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; parent.add(m); return m; };
function extrude(shape, depth, bevel) {                         // extrude a side profile across the car’s width
  const g = new T.ExtrudeGeometry(shape, { depth, bevelEnabled: bevel > 0, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 5, curveSegments: 28 });
  g.translate(0, 0, -depth / 2); return g;
}
/* Lower body: side silhouette with real wheel-arch cut-outs (bevel shrinks the arch by 0.1, so radius 0.55 → 0.45) */
const body = new T.Shape();
body.moveTo(-2.35, .36); body.lineTo(-2.0, .36); body.absarc(-1.45, .36, .55, Math.PI, 0, true);
body.lineTo(.9, .36); body.absarc(1.45, .36, .55, Math.PI, 0, true);
body.lineTo(2.35, .36); body.lineTo(2.4, .62); body.quadraticCurveTo(2.2, .82, 1.5, .87);
body.lineTo(.7, .9); body.lineTo(-1.5, .95); body.quadraticCurveTo(-2.3, .98, -2.38, .7); body.lineTo(-2.35, .36);
mesh(extrude(body, 1.7, .1), M.paint);
/* Greenhouse: painted cabin + inset glass strips (side windows, windscreen and rear glass in one pass) */
const cabin = new T.Shape(); cabin.moveTo(.95, .9); cabin.bezierCurveTo(.5, 1.1, .35, 1.3, -.1, 1.32); cabin.bezierCurveTo(-.7, 1.34, -1.2, 1.15, -1.7, .93); cabin.lineTo(.95, .9);
mesh(extrude(cabin, 1.5, .04), M.paint);
const win = new T.Shape(); win.moveTo(.85, .93); win.bezierCurveTo(.48, 1.1, .34, 1.26, -.1, 1.28); win.bezierCurveTo(-.7, 1.3, -1.15, 1.12, -1.6, .95); win.lineTo(.85, .93);
mesh(extrude(win, 1.56, 0), M.glass, 0, .004, 0);
mesh(new T.BoxGeometry(.08, .42, 1.62), M.paint, -.38, 1.1, 0);  // B-pillar divides the side glass
/* Aero: splitter, diffuser, wing, mirrors */
mesh(new T.BoxGeometry(.5, .03, 2.1), M.black, 2.3, .27, 0);
mesh(new T.BoxGeometry(.5, .04, 1.7), M.black, -2.3, .27, 0);
mesh(new T.BoxGeometry(.55, .04, 1.9), M.paint, -2.2, 1.12, 0);
[.62, -.62].forEach(z => mesh(new T.BoxGeometry(.06, .2, .06), M.black, -2.1, 1.02, z));
[1.02, -1.02].forEach(z => mesh(new T.BoxGeometry(.16, .08, .2), M.paint, .62, 1.02, z));
/* Lights: LED headlight blades, full-width tail bar, glowing sill line */
[.62, -.62].forEach(z => mesh(new T.BoxGeometry(.05, .045, .5), M.led, 2.37, .72, z).rotation.z = -.35);
mesh(new T.BoxGeometry(.04, .06, .8), M.black, 2.48, .52, 0);
mesh(new T.BoxGeometry(.03, .06, 1.55), M.acc, -2.5, .8, 0);
[1.07, -1.07].forEach(z => mesh(new T.BoxGeometry(2.6, .015, .01), M.acc, 0, .42, z));
/* Wheels: tyre, alloy, five spokes, orange brake caliper; dark wheel-house behind each */
[[1.45, 1], [1.45, -1], [-1.45, 1], [-1.45, -1]].forEach(([x, s]) => {
  const w = new T.Group(); w.position.set(x, .36, s * .78); car.add(w);
  mesh(new T.CylinderGeometry(.36, .36, .34, 36).rotateX(Math.PI / 2), M.tire, 0, 0, 0, w);
  mesh(new T.CylinderGeometry(.27, .27, .35, 36).rotateX(Math.PI / 2), M.black, 0, 0, 0, w);
  for (let i = 0; i < 5; i++) { const sp = mesh(new T.BoxGeometry(.5, .05, .03), M.rim, 0, 0, s * .18, w); sp.rotation.z = i * 1.2566; }
  mesh(new T.CylinderGeometry(.06, .06, .04, 16).rotateX(Math.PI / 2), M.rim, 0, 0, s * .19, w);
  mesh(new T.BoxGeometry(.14, .1, .05), M.acc, .17, -.1, s * .1, w);
  mesh(new T.CylinderGeometry(.46, .46, 1.4, 28).rotateX(Math.PI / 2), M.black, x, .36, 0);
});

/* Pivot rotates with scroll. A soft blob under the car is a baked contact-shadow / ambient-occlusion stand-in. */
const pivot = new T.Group(); pivot.add(car); scene.add(pivot);
(function blob() {
  const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d'), g = x.createRadialGradient(64, 64, 4, 64, 64, 64);
  g.addColorStop(0, 'rgba(0,0,0,.95)'); g.addColorStop(.6, 'rgba(0,0,0,.5)'); g.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = g; x.fillRect(0, 0, 128, 128);
  const m = new T.Mesh(new T.PlaneGeometry(6.4, 3.4).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({ map: new T.CanvasTexture(c), transparent: true, depthWrite: false }));
  m.position.y = .012; pivot.add(m);
})();
/* Soft studio floor 'pad' that fades out at its edge */
(function floor() {
  const c = document.createElement('canvas'); c.width = c.height = 256; const x = c.getContext('2d'), g = x.createRadialGradient(128, 128, 10, 128, 128, 128);
  g.addColorStop(0, '#ddd'); g.addColorStop(.3, '#666'); g.addColorStop(.62, '#000'); x.fillStyle = g; x.fillRect(0, 0, 256, 256);
  const m = new T.Mesh(new T.CircleGeometry(7, 64).rotateX(-Math.PI / 2), new T.MeshStandardMaterial({ color: 0x050506, metalness: .1, roughness: .95, envMapIntensity: .05, transparent: true, alphaMap: new T.CanvasTexture(c) }));
  m.receiveShadow = true; scene.add(m);
})();

"""

_HERO_PAGE = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>html,body{margin:0;background:transparent;overflow:hidden}canvas{width:100%;height:460px;display:block;cursor:grab;touch-action:pan-y}
.h{position:absolute;bottom:8px;left:0;right:0;text-align:center;font:600 11px system-ui,sans-serif;color:#b8b2a8;letter-spacing:.2em;text-transform:uppercase;pointer-events:none}</style></head>
<body><canvas id="c"></canvas><div class="h">Drag to rotate</div>
__THREE__
<script>
const noGL=()=>{document.body.innerHTML='<p style="color:#9a958c;font:14px system-ui;padding:20px">3D preview needs WebGL and the Three.js library.</p>'};
loadThree(function(){
try{
const T=window.THREE, cv=document.getElementById('c');
const renderer=new T.WebGLRenderer({canvas:cv,antialias:true,alpha:true});
renderer.outputEncoding=T.sRGBEncoding;renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.15;
renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;renderer.setClearColor(0x000000,0);
const scene=new T.Scene(), camera=new T.PerspectiveCamera(30,1,.1,80);
__SCENE__
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
let drag=false,px=0;
cv.addEventListener('pointerdown',e=>{drag=true;px=e.clientX;cv.style.cursor='grabbing';cv.setPointerCapture(e.pointerId)});
cv.addEventListener('pointermove',e=>{if(drag){pivot.rotation.y+=(e.clientX-px)*.012;px=e.clientX}});
const up=()=>{drag=false;cv.style.cursor='grab'};cv.addEventListener('pointerup',up);cv.addEventListener('pointercancel',up);
function size(){const w=cv.clientWidth,h=460,r=11.5*Math.max(1,.95/(w/h));renderer.setPixelRatio(Math.min(devicePixelRatio,2));renderer.setSize(w,h,false);
camera.aspect=w/h;camera.updateProjectionMatrix();camera.position.set(r*.5,r*.14,r*.85);camera.lookAt(0,.55,0)}
addEventListener('resize',size);size();pivot.rotation.y=-.55;
(function loop(){if(!drag&&!reduce)pivot.rotation.y+=.004;renderer.render(scene,camera);requestAnimationFrame(loop)})();
}catch(e){noGL()}
}, noGL);
</script></body></html>"""

# ---- Results: ranked cards with a drag-to-rotate 360 degree image of every vehicle ---------
_BUILDER = r"""
// ---------- Real 3D (Three.js) ----------
const T=THREE;
function envTex(){const c=document.createElement('canvas');c.width=512;c.height=256;const x=c.getContext('2d'),g=x.createLinearGradient(0,0,0,256);g.addColorStop(0,'#cfe4ff');g.addColorStop(.5,'#6b7fa0');g.addColorStop(.52,'#1a2233');g.addColorStop(1,'#05080f');x.fillStyle=g;x.fillRect(0,0,512,256);x.fillStyle='#fff';[[60,30,120,26],[300,20,160,30],[430,70,60,20]].forEach(r=>x.fillRect(...r));const t=new T.CanvasTexture(c);t.mapping=T.EquirectangularReflectionMapping;return t}
function makeStage(r){const s=new T.Scene();s.environment=new T.PMREMGenerator(r).fromEquirectangular(envTex()).texture;s.add(new T.HemisphereLight(0xffffff,0x223344,.5));const d=new T.DirectionalLight(0xffffff,1.1);d.position.set(4,7,5);d.castShadow=true;d.shadow.mapSize.set(1024,1024);Object.assign(d.shadow.camera,{left:-5,right:5,top:5,bottom:-5});s.add(d);
const f=new T.Mesh(new T.CircleGeometry(4.6,64).rotateX(-Math.PI/2),new T.MeshStandardMaterial({color:0x0c1424,metalness:.7,roughness:.35}));f.position.y=-.01;f.receiveShadow=true;s.add(f);
const ring=new T.Mesh(new T.RingGeometry(4.4,4.6,64).rotateX(-Math.PI/2),new T.MeshBasicMaterial({color:0xff5a1f}));ring.position.y=.0;s.add(ring);return s}
function mkRenderer(cv,w,h,keep){const r=new T.WebGLRenderer({canvas:cv,antialias:true,alpha:true,preserveDrawingBuffer:keep});r.setSize(w,h,false);r.shadowMap.enabled=true;r.outputEncoding=T.sRGBEncoding;r.toneMapping=T.ACESFilmicToneMapping;return r}
const M={black:new T.MeshStandardMaterial({color:0x07090d,roughness:.7}),silver:new T.MeshStandardMaterial({color:0xd5dbe3,metalness:1,roughness:.2}),glass:new T.MeshPhysicalMaterial({color:0x0a1622,metalness:.9,roughness:.04}),grey:new T.MeshStandardMaterial({color:0x6b7686,roughness:.6,metalness:.3}),head:new T.MeshBasicMaterial({color:0xfff6c8}),tail:new T.MeshBasicMaterial({color:0xff2222})};
function add(g,geo,m,x=0,y=0,z=0){const o=new T.Mesh(geo,m);o.position.set(x,y,z);g.add(o);return o}
function tube(g,a,b,r,m){const A=new T.Vector3(...a),B=new T.Vector3(...b),d=B.clone().sub(A),o=new T.Mesh(new T.CylinderGeometry(r,r,d.length(),10),m);o.position.copy(A.clone().add(B).multiplyScalar(.5));o.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),d.normalize());g.add(o)}
function wheel(g,x,y,z,r,w=.25){const t=add(g,new T.CylinderGeometry(r,r,w,32).rotateX(Math.PI/2),M.black,x,y,z);add(g,new T.CylinderGeometry(r*.62,r*.62,w*1.05,24).rotateX(Math.PI/2),M.silver,x,y,z);add(g,new T.CylinderGeometry(r*.15,r*.15,w*1.1,12).rotateX(Math.PI/2),M.grey,x,y,z)}
function ext(pts,W,m,bev=.07){const s=new T.Shape();pts.forEach((p,i)=>i?s.lineTo(p[0],p[1]):s.moveTo(p[0],p[1]));const g=new T.ExtrudeGeometry(s,{depth:W,bevelEnabled:true,bevelSize:bev,bevelThickness:bev,bevelSegments:4});g.translate(0,0,-W/2);const o=new T.Mesh(g,m);return o}
const CFG={hatch:{L:3.7,H:.75,W:1.65,cab:[-.8,1.2,.55,.5],r:.31},suv:{L:4,H:.95,W:1.8,cab:[-.9,1.3,.6,.5],r:.36},mpv:{L:4.7,H:1.05,W:1.85,cab:[-1.6,1.7,.6,.5],r:.37},van:{L:3.7,H:1.3,W:1.5,cab:[-1.7,1.6,.55,.3],r:.3},sedan:{L:4.3,H:.72,W:1.7,cab:[-.95,.95,.55,.6],r:.31}};
function build(v){const g=new T.Group(),t=v.art,paint=new T.MeshPhysicalMaterial({color:v.color,metalness:.6,roughness:.28,clearcoat:1,clearcoatRoughness:.05});
if(CFG[t]||t=='truck'||t=='bus'){const c=CFG[t]||(t=='bus'?{L:6.5,H:1.9,W:2.2,cab:[0,0,0,0],r:.45}:{L:1.9,H:.95,W:1.7,cab:[-.3,.9,.6,.4],r:.34});const{L,H,W,cab,r}=c,gc=r*.8;
const low=ext([[-L/2,0],[L/2,0],[L/2,H*.78],[L/2-.35,H],[-L/2+.2,H],[-L/2,H*.8]],W,paint);low.position.y=gc;g.add(low);
if(t=='bus'){[1,-1].forEach(s=>add(g,new T.BoxGeometry(L*.86,.7,.02),M.glass,0,gc+H*.62,s*(W/2+.09)));add(g,new T.BoxGeometry(.02,.8,W*.8),M.glass,L/2+.09,gc+H*.6,0)}
else{const [x0,x1,ch,s]=cab,cb=ext([[x0,0],[x0+s*.6,ch],[x1-s,ch],[x1,0]],W*.9,M.glass,.03);cb.position.y=gc+H;g.add(cb);add(g,new T.BoxGeometry(x1-x0-s*1.6,.05,W*.88),paint,(x0+x1)/2-s*.1,gc+H+ch+.03,0)}
if(t=='truck'){g.children.forEach(o=>o.position.x+=.95);add(g,new T.BoxGeometry(2.4,.12,1.8),M.grey,-1.2,gc+.2,0);[1,-1].forEach(s=>add(g,new T.BoxGeometry(2.4,.55,.08),M.grey,-1.2,gc+.5,s*.9));add(g,new T.BoxGeometry(.08,.55,1.8),M.grey,-2.4,gc+.5,0);[-1.7,.9].forEach(x=>[1,-1].forEach(s=>wheel(g,x,r,s*W/2,r)))}
else{const fx=L*.32;[fx,-fx].forEach(x=>[1,-1].forEach(s=>wheel(g,x,r,s*W/2,r,.28)))}
const fx=(t=='truck'?.95:0)+L/2;[1,-1].forEach(s=>{add(g,new T.BoxGeometry(.04,.1,.3),M.head,fx+.07,gc+H*.6,s*W*.32);add(g,new T.BoxGeometry(.04,.1,.3),M.tail,(t=='truck'?-2.4:-L/2)-.07,gc+H*.6,s*W*.32)})}
else if(t=='auto'){const body=ext([[-1.2,0],[1.1,0],[1.1,.6],[.55,1.4],[-1.2,1.5]],1.3,paint);body.position.y=.35;g.add(body);add(g,new T.BoxGeometry(.02,.5,1.1),M.glass,.85,1.2,0).rotation.z=-.6;wheel(g,1.1,.24,0,.24);[1,-1].forEach(s=>wheel(g,-.6,.24,s*.65,.24));add(g,new T.SphereGeometry(.09),M.head,1.2,.7,0)}
else{const sc=t=='cycle'?.34:t=='bike'?.33:.24,x=.62;[x,-x].forEach(w=>{if(t=='cycle'){const o=add(g,new T.TorusGeometry(sc,.025,8,40),M.silver,w,sc,0)}else wheel(g,w,sc,0,sc,.14)});
if(t=='scooter'){add(g,new T.BoxGeometry(.6,.06,.34),M.grey,.12,.3,0);const b=add(g,new T.SphereGeometry(.5,24,16),paint,-.38,.55,0);b.scale.set(.9,.55,.45);add(g,new T.BoxGeometry(.55,.08,.26),M.black,-.25,.88,0);tube(g,[.55,.25,0],[.45,1.0,0],.03,M.silver);tube(g,[.45,1,-.3],[.45,1,.3],.025,M.black);add(g,new T.SphereGeometry(.1),M.head,.52,.95,0)}
else if(t=='bike'){tube(g,[-.62,.33,0],[-.1,.62,0],.03,M.silver);tube(g,[-.1,.62,0],[.45,.62,0],.03,M.silver);tube(g,[.62,.33,0],[.45,.85,0],.03,M.silver);const k=add(g,new T.SphereGeometry(.3,20,14),paint,.12,.82,0);k.scale.set(1,.55,.55);add(g,new T.BoxGeometry(.45,.08,.22),M.black,-.3,.78,0);add(g,new T.BoxGeometry(.34,.28,.22),M.grey,0,.45,0);tube(g,[.45,.95,-.3],[.45,.95,.3],.025,M.black);add(g,new T.SphereGeometry(.1),M.head,.58,.9,0);tube(g,[-.3,.35,.14],[-.75,.4,.14],.045,M.silver)}
else{[[-.62,.34],[-.12,.62],[.4,.62],[.62,.34]].forEach((p,i,a)=>i&&tube(g,[a[i-1][0],a[i-1][1],0],[p[0],p[1],0],.02,paint));tube(g,[-.12,.62,0],[.4,.62,0],.02,paint);tube(g,[-.12,.62,0],[-.62,.34,0],.02,paint);tube(g,[.4,.62,0],[.45,.92,0],.02,M.silver);tube(g,[.45,.92,-.2],[.45,.92,.2],.02,M.black);add(g,new T.BoxGeometry(.2,.04,.1),M.black,-.15,.75,0)}}
g.traverse(o=>{if(o.isMesh)o.castShadow=true});const b=new T.Box3().setFromObject(g),sz=b.getSize(new T.Vector3()),k=4.2/Math.max(sz.x,sz.z*2,sz.y*2);g.scale.setScalar(k);const c=new T.Box3().setFromObject(g).getCenter(new T.Vector3());g.position.set(-c.x,0,-c.z);const wrap=new T.Group();wrap.add(g);return wrap}
"""

_RESULTS_PAGE = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
.note{font:11px Inter,system-ui,sans-serif;color:#9a958c;margin:2px 2px 10px}
:root{--fg:#F3EFE8;--mut:#9a958c;--a:#FF5A1F;--b:#FFB020;--line:rgba(255,255,255,.14)}
html,body{margin:0;background:transparent;color:var(--fg);font-family:Inter,system-ui,-apple-system,'Segoe UI',sans-serif}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:20px;padding:6px 2px 10px;perspective:1100px}
.card{position:relative;padding:14px;border-radius:22px;background:rgba(255,255,255,.06);border:1px solid var(--line);box-shadow:0 20px 50px rgba(0,0,0,.3);animation:in .6s both;transition:transform .15s}
@keyframes in{from{opacity:0;transform:translateY(30px) rotateX(12deg)}}
.best{outline:2px solid var(--a)}
.pic{position:relative;border-radius:14px;background:radial-gradient(circle at 50% 80%,rgba(255,90,31,.25),transparent 70%);cursor:ew-resize;touch-action:pan-y;user-select:none}
.pic img{width:100%;display:block;pointer-events:none;-webkit-user-drag:none}
.hint{position:absolute;left:0;right:0;bottom:4px;text-align:center;font-size:.62rem;letter-spacing:.2em;text-transform:uppercase;color:var(--mut)}
.badge{position:absolute;top:12px;right:12px;z-index:2;background:linear-gradient(100deg,var(--a),var(--b));color:#140803;font-weight:800;border-radius:99px;padding:6px 12px;font-size:.82rem}
h3{margin:10px 0 2px;font-size:1.08rem}.price{font-weight:800;color:var(--a);font-size:1.1rem}
.bar{height:6px;border-radius:9px;background:var(--line);margin:10px 0;overflow:hidden}.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--a),var(--b))}
.spec{display:grid;grid-template-columns:1fr 1fr;gap:6px 12px;font-size:.78rem;color:var(--mut)}.spec b{color:var(--fg);display:block;font-size:.85rem}
.why{font-size:.8rem;color:var(--mut);margin-top:10px;line-height:1.5}
@media(prefers-reduced-motion:reduce){.card{animation:none}}
</style></head>
<body><div class="note">Stylised 3D models drawn in code to show body type - not exact replicas. See the photos for the real vehicle.</div><div class="grid" id="grid"></div>
__THREE__
<script>
function main(){
const R=__DATA__;
const STEPS=8, models={}, shots={};
let ok=true, sCv, sR, sS, sC;
try{
__BUILDER__
sCv=document.createElement('canvas');sR=mkRenderer(sCv,560,350,true);sS=makeStage(sR);
sC=new T.PerspectiveCamera(32,1.6,.1,50);sC.position.set(5.2,2.1,5.6);sC.lookAt(0,.7,0);
}catch(e){ok=false}
/* one shared WebGL canvas renders every still; angle k of STEPS gives the 360 degree scrub */
function shot(v,k){const key=v.name+k;if(shots[key])return shots[key];if(!ok)return '';
 const m=models[v.name]||(models[v.name]=build(v));m.rotation.y=-.5+k*Math.PI*2/STEPS;sS.add(m);sR.render(sS,sC);sS.remove(m);
 return shots[key]=sCv.toDataURL('image/png')}
const grid=document.getElementById('grid');
grid.innerHTML=R.map((x,i)=>`<article class="card ${i||x.score==null?'':'best'}" style="animation-delay:${i*.08}s">${x.score==null?'':`<span class="badge">${i?'':'\u2605 '}${x.score}% match</span>`}
<div class="pic" data-i="${i}"><img alt="3D model of ${x.name}" src=""><span class="hint">Drag to rotate</span></div>
<h3>${x.name}</h3><div class="price">${x.price}</div>${x.score==null?'':`<div class="bar"><i style="width:${x.score}%"></i></div>`}
<div class="spec"><span>Mileage / range<b>${x.mileage}</b></span><span>Ground clearance<b>${x.ground}</b></span><span>Engine<b>${x.engine}</b></span><span>Power<b>${x.power}</b></span></div>
<div class="why">${x.why.join(' \u00b7 ')}</div></article>`).join('');
document.querySelectorAll('.pic').forEach(p=>{const v=R[+p.dataset.i],img=p.querySelector('img');let k=0;img.src=shot(v,0);
 const go=e=>{const r=p.getBoundingClientRect(),n=Math.min(STEPS-1,Math.max(0,Math.floor((e.clientX-r.left)/r.width*STEPS)));if(n!==k){k=n;img.src=shot(v,k)}};
 p.addEventListener('pointermove',go);p.addEventListener('pointerdown',go)});
/* grow the iframe to fit the cards (works because Streamlit serves this page same-origin) */
const fit=()=>{try{window.frameElement.style.height=document.documentElement.scrollHeight+'px'}catch(e){}};
new ResizeObserver(fit).observe(document.body);addEventListener('load',fit);fit();
}
loadThree(main, main);  /* main() also runs without Three.js: cards still show, just without 3D images */
</script></body></html>"""


def hero_html():
    """HTML for the live 3D hero car."""
    return _HERO_PAGE.replace("__THREE__", THREE_LOADER).replace("__SCENE__", _HERO_SCENE)


def viewer_payload(v, score=None, why=None):
    """Turn a catalogue vehicle into the small dict the 3D card page needs."""
    from matcher import display_name, price_text  # local import keeps viewer.py standalone-ish
    nv = "Not verified"
    return dict(
        name=display_name(v), price=price_text(v), mileage=v.get("mileage") or nv,
        ground=f"{v['ground_mm']} mm" if v.get("ground_mm") else nv,
        engine=v.get("engine") or nv, power=v.get("power") or nv,
        why=why if why is not None else v.get("why", []), score=score,
        art=v["art"], color=v["color"],
    )


def results_html(results):
    """HTML for 3D cards. `results` is a list of viewer_payload() dicts (score may be None)."""
    data = json.dumps(results, ensure_ascii=False).replace("</", "<\\/")
    return (_RESULTS_PAGE.replace("__THREE__", THREE_LOADER).replace("__BUILDER__", _BUILDER)
            .replace("__DATA__", data))
