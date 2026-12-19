// SPDX-License-Identifier: GPL-3.0-only
// Géométrie du scanner sous CERN-OHL-S-2.0. Les vues et les miniatures
// partagent un seul contexte WebGL, utilisé à la demande uniquement.
import * as T from './assets/three.module.min.js';
import {OrbitControls} from './assets/OrbitControls.js';
import {wiring} from './wiring.js';

export async function load(canvas, stepCanvas, thumbnails) {
  const renderer = new T.WebGLRenderer({antialias:true, alpha:true});
  const response = await fetch(new URL('./assets/scene.bin',import.meta.url));
  if (!response.ok) throw new Error('3D data unavailable');
  const bytes = await response.arrayBuffer();
  const scene = new T.Scene();
  const camera = new T.OrthographicCamera(-1,1,1,-1,.1,3500);
  camera.up.set(0,0,1);
  camera.position.set(-600,-420,500);
  const orbit = new OrbitControls(camera,canvas);
  orbit.enablePan = false;
  orbit.enableZoom = false;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  const sun = new T.DirectionalLight(0xfff9f0,1.9);
  sun.position.set(220,-280,570);
  sun.shadow.mapSize.set(1536,1536);
  Object.assign(sun.shadow.camera,{left:-320,right:320,top:320,bottom:-320,near:1,far:1300});
  sun.shadow.normalBias=.25;
  sun.shadow.bias=-.0002;
  sun.castShadow = true;
  const rim = new T.DirectionalLight(0xf1f6ff,2);
  rim.position.set(260,380,270);
  scene.add(sun,rim,new T.HemisphereLight(0xfffcf4,0xb8c3ce,1.9));

  const [pivot,center,lower,motor] = VELA.axes;
  const compound = ['E03','RE02','RE03'];
  const piStack = ['RS01','RS02','RS03','RS04','RS10','RS11','RS12','RS13'];
  const arm = ['B01','B02','B03','B04','RB01',...piStack];
  const meshes = VELA.model.map(({name,color,xyz,indices}) => {
    const id = name.split('_')[0];
    const g = new T.BufferGeometry();
    g.setAttribute('position',new T.BufferAttribute(new Float32Array(bytes,...xyz),3));
    g.setIndex(new T.BufferAttribute(new Uint32Array(bytes,...indices),1));
    g.computeVertexNormals();
    const m = new T.Mesh(g,new T.MeshStandardMaterial({color,roughness:.48,metalness:.1}));
    m.castShadow = id !== 'RS04';
    m.receiveShadow = true;
    if (id === 'RS04') Object.assign(m.material,{transparent:true,opacity:.32,depthWrite:false});
    m.name = id;
    if (id === 'E04' || arm.includes(id)) {
      m.position.z = pivot;
      m.userData.ratio = -1;
    } else if (compound.includes(id)) {
      m.position.z = center;
      m.userData.ratio = 6;
    } else if (id === 'E02') {
      m.position.z = lower;
      m.userData.ratio = -18;
    } else m.userData.ratio = 0;
    g.translate(...m.position.clone().negate().toArray());
    scene.add(m);
    return m;
  });
  const cables=wiring(T,scene,pivot);
  const mask = document.createElement('canvas');
  mask.width=mask.height=256;
  const pen=mask.getContext('2d');
  const shadow=pen.createRadialGradient(128,128,10,128,128,128);
  for (const [stop,a] of [[0,.45],[.50,.29],[.65,.17],[.8,.05],[1,0]]) {
    shadow.addColorStop(stop,`rgba(46,37,22,${a})`);
  }
  pen.fillStyle=shadow;
  pen.fillRect(0,0,256,256);
  const floor = new T.Mesh(new T.PlaneGeometry(342,342),
    new T.MeshBasicMaterial({map:new T.CanvasTexture(mask),transparent:true,depthWrite:false}));
  floor.position.z = Math.min(...meshes.map(m=>new T.Box3().setFromObject(m).min.z)) - .4;
  scene.add(floor);

  const views = [
    [()=>true,[1.05,-1.04,.7],36],
    [id=>!['P01','P05','E05',...arm].includes(id),[-2,-.69,.75],19],
    [id=>['B01','B03',...piStack].includes(id) && id!=='RS04',[-1,.85,.58],18]
  ];
  const guides = [
    [id=>id==='E02' || compound.includes(id),[-1,-.56,.54],0],
    [id=>['E01','S01','RE01'].includes(id) || /^RS1[4-7]$/.test(id),[-1.3,-1.3,-1.4],0],
    [id=>/^E0[1-4]$|^RE0[2-5]$/.test(id),[-2,-.5,.44],10],
    [id=>['E01','E04','RE06','RE07','B01','B02','RB01'].includes(id),[-1.34,.73,1.08],18],
    views[2],
    [id=>id.startsWith('P') || /^R0[1-5]$/.test(id) || id==='S01',[1.1,-.8,1.35],0]
  ];
  function frame([visible,vector,degrees],c,aspect,space) {
    const box=new T.Box3(), direction=new T.Vector3(...vector).normalize();
    const right=c.up.clone().cross(direction).normalize(), up=direction.clone().cross(right);
    const p=new T.Vector3();
    for (const mesh of meshes) {
      const id=mesh.name;
      mesh.visible=visible(id);
      if (!mesh.visible) continue;
      mesh.rotation.x=degrees*mesh.userData.ratio*Math.PI/180;
      mesh.updateMatrixWorld(true);
      const positions=mesh.geometry.attributes.position;
      for(let j=0;j<positions.count;j++) {
        p.fromBufferAttribute(positions,j).applyMatrix4(mesh.matrixWorld);
        box.expandByPoint(p.set(p.dot(right),p.dot(up),p.dot(direction)));
      }
    }
    const mid=box.getCenter(new T.Vector3()), size=box.getSize(new T.Vector3());
    const target=right.multiplyScalar(mid.x).addScaledVector(up,mid.y).addScaledVector(direction,mid.z);
    const r=Math.max(size.y,size.x/aspect)*space;
    Object.assign(c,{left:-r*aspect,right:r*aspect,top:r,bottom:-r});
    c.position.copy(target).addScaledVector(direction,860);
    c.lookAt(target);
    c.updateProjectionMatrix();
    return target;
  }
  let mode=0, step=0;
  function paint(destination, setup, interactive=false) {
    const dpr=Math.min(devicePixelRatio,2);
    const w=destination.dataset.id?440:Math.round(destination.clientWidth*dpr);
    const h=destination.dataset.id?250:Math.round(destination.clientHeight*dpr);
    if (!w || !h) return;
    if (w!==destination.width) destination.width=w;
    if (h!==destination.height) destination.height=h;
    if (renderer.domElement.width!==w || renderer.domElement.height!==h) renderer.setSize(w,h,false);
    floor.visible=renderer.shadowMap.enabled=interactive && mode===0;
    const c=interactive?camera:camera.clone();
    if (setup) {
      const point=frame(setup,c,w/h,interactive ? .567 : .59);
      if (interactive) { orbit.target.copy(point); orbit.update(); }
    } else {
      const [visible,,angle]=views[mode];
      for(const m of meshes) {
        const id=m.name;
        m.visible=visible(id);
        m.rotation.x=angle*m.userData.ratio*Math.PI/180;
      }
    }
    const active=setup || views[mode];
    cables(interactive ? mode : (active===views[2] ? 2 : -1),active[2]);
    renderer.render(scene,c);
    const ctx=destination.getContext('2d');
    ctx.clearRect(0,0,w,h);
    ctx.drawImage(renderer.domElement,0,0);
  }
  const present=i=>{ mode=i;paint(canvas,views[mode],true); };
  const assembly=i=>{ step=i;paint(stepCanvas,guides[step]); };
  let queued=false;
  orbit.addEventListener('change',()=>{
    if (!queued) requestAnimationFrame(()=>{queued=false;paint(canvas,null,true);});
    queued=true;
  });
  const resize=new ResizeObserver(entries=>{
    for(const entry of entries) {
      if (entry.target===canvas) present(mode);
      else assembly(step);
    }
  });
  resize.observe(canvas);
  resize.observe(stepCanvas);
  const once=new IntersectionObserver(entries=>{
    for (const {target,isIntersecting} of entries) if(isIntersecting) {
      const key=target.dataset.id;
      const vector=/^R?E/.test(key) || ['B01','B03','B04','RS10'].includes(key)
        ? [-1.8,-.7,.7] : [.4,-1,.85];
      paint(target,[id=>id===key,vector,0]);
      once.unobserve(target);
    }
  },{rootMargin:'500px'});
  thumbnails.forEach(c=>once.observe(c));
  return {present,assembly};
}
