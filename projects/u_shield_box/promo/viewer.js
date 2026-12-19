import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { gunzipSync } from 'fflate';

const byId = id => document.getElementById(id);
const stage = byId('stage');
const loading = byId('loading');
const viewer = byId('viewer');
const ui = Object.fromEntries(['demo', 'assembled', 'parts', 'reset', 'play', 'slide', 'state'].map(id => [id, byId(id)]));
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const asset = name => new URL('./'+name,import.meta.url).href;

async function bytes(name) {
  const response=await fetch(asset(name),{signal:AbortSignal.timeout(30000)});
  if (!response.ok) throw Error('asset unavailable');
  return Uint8Array.from(atob(await response.text()),letter=>letter.charCodeAt(0));
}

function readMesh(packed) {
  const data=gunzipSync(packed);
  const view=new DataView(data.buffer,data.byteOffset,data.byteLength);
  const vertexCount=view.getUint32(0,true);
  const indexCount=view.getUint32(4,true);
  const indexSize=vertexCount<=65536?2:4;
  if (!vertexCount || indexCount%3 || 8+vertexCount*9+indexCount*indexSize!==data.byteLength) {
    throw Error('invalid display mesh');
  }
  const positions=new Float32Array(vertexCount*3);
  const normals=new Float32Array(vertexCount*3);
  let offset=8;
  for(let vertex=0;vertex<vertexCount;vertex++,offset+=9){
    for(let axis=0;axis<3;axis++){
      positions[vertex*3+axis]=view.getInt16(offset+axis*2,true)*.002;
      normals[vertex*3+axis]=view.getInt8(offset+6+axis)/127;
    }
  }
  const indices=indexSize===2?new Uint16Array(indexCount):new Uint32Array(indexCount);
  for(let i=0;i<indexCount;i++,offset+=indexSize){
    indices[i]=indexSize===2?view.getUint16(offset,true):view.getUint32(offset,true);
  }
  const mesh=new THREE.BufferGeometry();
  mesh.setAttribute('position',new THREE.BufferAttribute(positions,3));
  mesh.setAttribute('normal',new THREE.BufferAttribute(normals,3));
  mesh.setIndex(new THREE.BufferAttribute(indices,1));
  return mesh;
}

const downloadButtons=[...document.querySelectorAll('[data-print]')];
const downloadStatus=byId('download-status');
let hideStatus;
function downloadMessage(message){
  clearTimeout(hideStatus);
  downloadStatus.hidden=false;
  downloadStatus.textContent=message;
}
for(const button of downloadButtons){
  button.addEventListener('click',async()=>{
    downloadButtons.forEach(el=>{ el.disabled=true; });
    downloadMessage('正在准备 3MF 下载…');
    try {
      const file=await bytes('print-project.txt');
      const url=URL.createObjectURL(new Blob([file],{type:'application/vnd.ms-package.3dmanufacturing-3dmodel+xml'}));
      const link=document.createElement('a');
      link.href=url;
      link.download='scroll-lid-box-p2s.3mf';
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(()=>URL.revokeObjectURL(url),45000);
      downloadMessage('已启动 3MF 下载。');
    } catch {
      downloadMessage('3MF 下载失败，请检查网络后重试。');
    } finally {
      downloadButtons.forEach(el=>{ el.disabled=false; });
      hideStatus=setTimeout(()=>{ downloadStatus.hidden=true; },5000);
    }
  });
}

function rail(c) {
  const half = c.NET_W / 2;
  const r = c.RADIUS;
  const z = c.PATH_TOP;
  const axis = z - r;
  const vertical = axis - c.TRACK_BOTTOM;
  const arc = Math.PI * r / 2;
  const start = vertical + arc;
  const cross = start + c.NET_W;
  const end = cross + arc;
  return {
    open: start,
    closed: end + axis - c.RIGHT_FLOOR - c.CLOSED_STOP_CLEARANCE,
    at(s) {
      if (s <= vertical) return [-half-r, c.TRACK_BOTTOM+s, -1, 0];
      if (s <= start) {
        const t=(s-vertical)/r, x=Math.cos(t), y=Math.sin(t);
        return [-half-r*x, axis+r*y, -x, y];
      }
      if (s <= cross) return [-half+s-start, z, 0, 1];
      if (s <= end) {
        const t=(s-cross)/r, x=Math.sin(t), y=Math.cos(t);
        return [half+r*x, axis+r*y, x, y];
      }
      return [half+r, axis-s+end, 1, 0];
    }
  };
}

function makeTongue(c, path) {
  const pitch = c.SLAT_L+c.WEB_L;
  const count = Math.floor((c.TONGUE_L+c.WEB_L)/pitch);
  const margin = (c.TONGUE_L-count*pitch+c.WEB_L)/2;
  const marks=[[0,c.WEB_T]];
  for (let i=0;i<count;i++) {
    const start=margin+i*pitch, end=start+c.SLAT_L;
    marks.push([start,c.WEB_T],[start+c.SLAT_BEVEL,c.SLAT_T],
               [end-c.SLAT_BEVEL,c.SLAT_T],[end,c.WEB_T]);
  }
  marks.push([c.TONGUE_L,c.WEB_T]);
  const samples = marks.slice(1).flatMap(([x,t],i) => {
    const [start,thickness] = marks[i];
    const steps = Math.ceil((x-start)/.17);
    return Array.from({length:steps},(_,j)=>[start+(x-start)*j/steps,thickness+(t-thickness)*j/steps]);
  });
  samples.push(marks.at(-1));
  const positions=new THREE.BufferAttribute(new Float32Array(samples.length*12),3);
  positions.setUsage(THREE.DynamicDrawUsage);
  const faces=[];
  for(let k=0;k<samples.length-1;k++){
    const base=k*4;
    for(let i=0;i<4;i++){
      const a=base+i,b=base+(i+1)%4;
      faces.push(a,b,b+4,a,b+4,a+4);
    }
  }
  const n=samples.length*4;
  faces.push(0,2,1,0,3,2,n-4,n-3,n-2,n-4,n-2,n-1);
  const mesh=new THREE.BufferGeometry();
  mesh.setIndex(faces);
  mesh.setAttribute('position',positions);
  const half=c.SLAT_T/2;
  return { mesh, update(open, flat) {
    const start=THREE.MathUtils.lerp(path.closed,path.open,open)-c.TONGUE_L;
    samples.forEach(([offset,thickness],i)=>{
      const [x,z,nx,nz]=flat ? [offset-c.TONGUE_L/2,half,0,1] : path.at(start+offset);
      const width=c.TONGUE_W/2;
      positions.setXYZ(i*4,x-nx*half,-width,z-nz*half);
      positions.setXYZ(i*4+1,x-nx*half,width,z-nz*half);
      positions.setXYZ(i*4+2,x+nx*(thickness-half),width,z+nz*(thickness-half));
      positions.setXYZ(i*4+3,x+nx*(thickness-half),-width,z+nz*(thickness-half));
    });
    positions.needsUpdate=true;
    mesh.computeVertexNormals();
    mesh.computeBoundingSphere();
  } };
}

function makeShadow() {
  const image=document.createElement('canvas');
  image.width=image.height=96;
  const ctx=image.getContext('2d');
  const grad=ctx.createRadialGradient(48,48,1,48,48,47);
  grad.addColorStop(0,'rgba(4,12,10,.53)');
  grad.addColorStop(.45,'rgba(4,12,10,.30)');
  grad.addColorStop(1,'rgba(4,12,10,0)');
  ctx.fillStyle=grad;
  ctx.fillRect(0,0,96,96);
  const texture=new THREE.CanvasTexture(image);
  const shadow=new THREE.Mesh(new THREE.PlaneGeometry(77,51),
    new THREE.MeshBasicMaterial({map:texture,transparent:true,depthWrite:false}));
  shadow.position.z=-.4;
  return shadow;
}

async function main() {
  const config = fetch(asset('motion.json'),{signal:AbortSignal.timeout(15000)})
    .then(response=>{ if(!response.ok) throw Error('motion data unavailable'); return response.json(); });
  const model = bytes('model.txt').then(readMesh);
  const [params,geometry]=await Promise.all([config,model]);
  const renderer=new THREE.WebGLRenderer({alpha:true,antialias:true,powerPreference:'high-performance'});
  renderer.setPixelRatio(Math.min(devicePixelRatio,1.65));
  renderer.toneMapping=THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure=1.15;
  const camera=new THREE.OrthographicCamera(-60,60,50,-50,1,450);
  camera.up.set(0,0,1);
  const initial=new THREE.Vector3(76,-123,102);
  camera.position.copy(initial);
  const controls=new OrbitControls(camera,renderer.domElement);
  controls.target.set(0,0,25);
  controls.enableDamping=true;
  controls.enablePan=false;
  controls.minZoom=.75;
  controls.maxZoom=2;
  controls.maxPolarAngle=Math.PI*.73;
  controls.update();

  const scene=new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xe6f8e7,0x52635a,2.05));
  const key=new THREE.DirectionalLight(0xfff3dc,3.0);
  key.position.set(-95,-70,145);
  scene.add(key);
  const fill=new THREE.DirectionalLight(0xa8e6cf,1.6);
  fill.position.set(75,55,90);
  scene.add(fill);
  const shadow=makeShadow();
  scene.add(shadow);
  const material=new THREE.MeshStandardMaterial({color:0x94ae98,roughness:.47,metalness:.09});
  const lensMaterial=new THREE.MeshStandardMaterial({color:0xc5ab82,roughness:.62,side:THREE.DoubleSide});

  const body=new THREE.Mesh(geometry,material);
  scene.add(body);
  const path=rail(params);
  const tambour=makeTongue(params,path);
  const lid=new THREE.Mesh(tambour.mesh,lensMaterial);
  scene.add(lid);
  renderer.domElement.setAttribute('aria-label','收纳盒 3D 模型，拖动可旋转');
  stage.append(renderer.domElement);
  Object.values(ui).forEach(element=>{ if ('disabled' in element) element.disabled=false; });

  let progress=0;
  let previous=-1;
  let parts=false;
  let playing=!reducedMotion.matches;
  let phase=0;
  let lastTime=performance.now();
  let visible=true;
  let frame=0;

  function layout(){
    const w=stage.clientWidth;
    const h=stage.clientHeight;
    const aspect=w/h;
    const height=parts ? Math.max(97,119/aspect) : Math.max(98,70/aspect);
    camera.left=-height*aspect/2;
    camera.right=height*aspect/2;
    camera.top=height/2;
    camera.bottom=-height/2;
    camera.updateProjectionMatrix();
    renderer.setSize(w,h,false);
    render();
  }
  function paintControls(){
    ui.play.textContent=playing?'暂停':'播放';
    ui.slide.value=Math.round(progress*100);
    ui.state.value=parts?'分件':progress<.005?'全闭':progress>.995?'全开':Math.round(progress*100)+'%';
  }
  function draw(){
    if(previous!==progress){
      previous=progress;
      tambour.update(progress,parts);
      paintControls();
    }
    controls.update();
    renderer.render(scene,camera);
    if (loading.hidden === false) {
      loading.hidden=true;
      viewer.dataset.ready='true';
    }
  }
  function render(){
    if(!frame&&visible) frame=requestAnimationFrame(loop);
  }
  function loop(now){
    frame=0;
    const dt=Math.min(.05,(now-lastTime)/1000);
    lastTime=now;
    if(playing&&!parts){
      phase=(phase+dt)%8;
      const lerp=(value)=>{ const p=THREE.MathUtils.clamp(value,0,1); return p*p*(3-2*p); };
      progress=phase<4?lerp((phase-.85)/2.25):1-lerp((phase-4.75)/2.15);
    }
    draw();
    if(playing&&!parts) render();
  }
  function mode(next){
    parts=next;
    body.position.x=parts?-27:0;
    lid.position.x=parts?28:0;
    shadow.position.x=body.position.x;
    ui.assembled.setAttribute('aria-pressed',String(!parts));
    ui.parts.setAttribute('aria-pressed',String(parts));
    ui.play.disabled=parts;
    ui.slide.disabled=parts;
    playing=false;
    previous=-1;
    layout();
    paintControls();
  }
  ui.parts.addEventListener('click',()=>mode(true));
  ui.assembled.addEventListener('click',()=>mode(false));
  ui.demo.addEventListener('click',()=>{
    mode(false);
    if (reducedMotion.matches) { progress=progress>.5?0:1; }
    else { phase=.65; playing=true; }
    paintControls();
    viewer.scrollIntoView({behavior:reducedMotion.matches?'auto':'smooth',block:'nearest'});
    render();
  });
  ui.play.addEventListener('click',()=>{
    phase=.85+2.25*(.5-Math.sin(Math.asin(1-2*progress)/3));
    playing=!playing;
    paintControls();
    render();
  });
  ui.slide.addEventListener('input',()=>{
    playing=false;
    progress=Number(ui.slide.value)/100;
    paintControls();
    render();
  });
  ui.reset.addEventListener('click',()=>{
    camera.position.copy(initial);
    camera.zoom=1;
    camera.updateProjectionMatrix();
    controls.target.set(0,0,25);
    controls.update();
    render();
  });
  controls.addEventListener('change',render);
  const resize=new ResizeObserver(layout);
  resize.observe(stage);
  new IntersectionObserver(([entry])=>{
    visible=entry.isIntersecting;
    if(visible) render();
  }).observe(viewer);
  reducedMotion.addEventListener('change',()=>{
    if (reducedMotion.matches) { playing=false; paintControls(); }
  });
  paintControls();
  layout();
}

main().catch(()=>{
  loading.textContent='实时 3D 暂时无法显示。页面下方仍可查看结构说明、下载打印文件。';
  viewer.dataset.ready='error';
});
