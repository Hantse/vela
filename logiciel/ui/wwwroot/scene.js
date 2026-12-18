import * as T from './vendor/three.module.min.js';
import {OrbitControls} from './vendor/OrbitControls.js';
import {createRig,environment,destroyTree,lensField,pivotY,radius} from './rig.js';
import {previewController} from './preview.js';

const rad=Math.PI/180;
const center=new T.Vector3(0,110,85);
const focus=new T.Vector3(0,pivotY,0);
const axes={x:[1,0,0],y:[0,1,0],z:[0,0,1]};

export function create(host) {
    const find=s=>host.querySelector(s);
    const canvas=find('canvas.viewport');
    const space=find('.space');
    const loading=find('.scene-loading');
    const view=find('select');
    const gizmo=find('.gizmo');
    const wire=find('.wire');
    const expand=find('.expand-view');
    const help=find('.view-help');
    const helpButton=find('.help-view');
    const abort=new AbortController();
    const on=(el,type,fn)=>el.addEventListener(type,fn,{signal:abort.signal});
    let renderer;
    try {
        renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:true,powerPreference:'low-power'});
    } catch {
        loading.textContent='Vue 3D indisponible. Active WebGL 2 dans ton navigateur.';
        host.querySelectorAll('button,select,input').forEach(el=>el.disabled=true);
        return {sync(){},dispose(){}};
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1,1.8));
    renderer.shadowMap.enabled=true;
    renderer.shadowMap.type=T.PCFSoftShadowMap;
    renderer.shadowMap.autoUpdate=false;
    const scene=new T.Scene();
    scene.fog=new T.Fog(0x17222f,860,1800);
    const grid=environment(scene);
    const rig=createRig(scene);
    const perspective=new T.PerspectiveCamera(33,1,1,4500);
    const ortho=new T.OrthographicCamera(-1,1,1,-1,.1,4500);
    const lens=new T.PerspectiveCamera(lensField.vertical,1,2,3500);
    let camera=perspective,controls,width=0,height=0,frame=0,closed=false;
    let angle=0,elevation=0,animation=null,currentId=null,previousPose="";
    let edge=true,follow=true,framedAt=-1;
    const reduced=matchMedia('(prefers-reduced-motion: reduce)');
    const queue=()=>{if(!closed&&!frame)frame=requestAnimationFrame(draw);};
    const setMesh=positions=>{
        rig.setShape(positions);
        rig.showWire(edge);
        renderer.shadowMap.needsUpdate=true;
        queue();
    };
    setMesh(null);
    const preview=previewController(host,setMesh);

    function markAxes() {
        const inverse=camera.quaternion.clone().invert();
        for(const [name,xyz] of Object.entries(axes)){
            const v=new T.Vector3(...xyz).applyQuaternion(inverse);
            const x=45+v.x*32,y=45-v.y*32;
            const symbol=gizmo.querySelector('button.'+name);
            symbol.style.left=x+'px';
            symbol.style.top=y+'px';
            symbol.style.zIndex=Math.round(5+3*v.z);
            const line=gizmo.querySelector('line.'+name);
            line.setAttribute('x2',x);
            line.setAttribute('y2',y);
        }
        gizmo.dataset.init='true';
    }

    function draw(now) {
        frame=0;
        if(closed||!width||!height)return;
        if(animation) {
            const u=Math.max(0,Math.min(1,(now-animation.t)/animation.ms));
            const k=u*u*(3-2*u);
            angle=T.MathUtils.lerp(animation.a,animation.toA,k);
            elevation=T.MathUtils.lerp(animation.e,animation.toE,k);
            if(u>=1)animation=null;
            else queue();
            renderer.shadowMap.needsUpdate=true;
        }
        rig.setPose(angle,elevation);
        if(camera===perspective && follow && framedAt!==elevation) defaultFrame();
        if(camera===lens) {
            lens.position.set(0,pivotY+radius*Math.sin(elevation*rad),radius*Math.cos(elevation*rad));
            lens.lookAt(focus);
        }
        scene.fog.near=camera===ortho?1300:Math.max(500,camera.position.distanceTo(focus)+100);
        scene.fog.far=scene.fog.near+850;
        markAxes();
        renderer.render(scene,camera);
    }

    function distance(){return Math.max(458+elevation*5.9,810/(width/height));}
    // Cadrage du plateau et de la caméra sur toute la course, jusqu’à la première manipulation.
    function defaultFrame() {
        framedAt=elevation;
        controls.target.set(0,14+1.87*elevation,72-.6*elevation);
        camera.position.copy(controls.target).addScaledVector(new T.Vector3(-1,.52,-.43).normalize(),distance());
        controls.update();
    }
    function bounds() {
        const aspect=width/height;
        const span=Math.max(view.value==='top'?480:360,(view.value==='side'?445:270)/aspect);
        Object.assign(ortho,{left:-span*aspect/2,right:span*aspect/2,top:span/2,bottom:-span/2});
        ortho.updateProjectionMatrix();
    }
    function resize() {
        const w=space.clientWidth,h=space.clientHeight;
        if(w===width && h===height || !w || !h)return;
        const oldDistance=width&&height?distance():null;
        width=w;height=h;
        const aspect=w/h;
        renderer.setSize(w,h,false);
        perspective.aspect=lens.aspect=aspect;
        // Conserver au moins le champ de référence en orientation portrait.
        lens.fov=2*Math.atan(Math.max(Math.tan(lensField.vertical*rad/2),
            Math.tan(lensField.horizontal*rad/2)/aspect))/rad;
        bounds();
        for(const c of [perspective,ortho,lens])c.updateProjectionMatrix();
        if(oldDistance && camera===perspective) {
            const target=controls.target;
            camera.position.sub(target).multiplyScalar(distance()/oldDistance).add(target);
            controls.update();
        }
        queue();
    }

    function preset(mode) {
        controls?.dispose();
        view.value=mode;
        const isLens=mode==='lens';
        camera=isLens?lens:mode==='orbit'?perspective:ortho;
        rig.lensView(isLens);
        grid.visible=!isLens;
        find('.grid-label').textContent=isLens?'Vue virtuelle':'Grille 25 mm';
        camera.up.set(0,1,0);
        if(mode==='top')camera.up.set(0,0,-1);
        controls=new OrbitControls(camera,canvas);
        controls.addEventListener('start',()=>{follow=false;});
        controls.enabled=!isLens;
        controls.enableRotate=camera===perspective;
        controls.screenSpacePanning=true;
        controls.minDistance=75;
        controls.maxDistance=2000;
        controls.maxZoom=8;
        controls.minZoom=.42;
        controls.zoomSpeed=1.1;
        controls.panSpeed=.88;
        controls.rotateSpeed=.75;
        controls.target.copy(center);
        camera.zoom=1;
        follow=camera===perspective;
        if(camera===perspective) {
            defaultFrame();
        } else if(camera===ortho) {
            controls.mouseButtons.LEFT=T.MOUSE.PAN;
            controls.touches.ONE=T.TOUCH.PAN;
            const direction=mode==='top'?axes.y:mode==='side'?axes.x:axes.z;
            bounds();
            camera.position.copy(center).addScaledVector(new T.Vector3(...direction),900);
        }
        camera.updateProjectionMatrix();
        controls.update();
        controls.addEventListener('change',queue);
        canvas.style.cursor=isLens?'default':'grab';
        queue();
    }

    function frameObject() {
        if(camera!==perspective)preset('orbit');
        follow=false;
        const direction=camera.position.clone().sub(controls.target).normalize();
        controls.target.copy(focus);
        camera.position.copy(focus).addScaledVector(direction,Math.max(300,315/(width/height)));
        controls.update();queue();
    }

    function showHelp(value) {
        help.hidden=!value;
        helpButton.setAttribute('aria-expanded',String(value));
    }
    function enlarged(value) {
        host.classList.toggle('expanded',value);
        expand.setAttribute('aria-pressed',String(value));
        resize();
    }
    function toggleExpand() {
        const next=!host.classList.contains('expanded');
        enlarged(next);
        // Le bouton d’arrêt du scanner reste accessible pendant le plein écran.
        if(next && !document.fullscreenElement)document.documentElement.requestFullscreen?.().catch(()=>{});
        else if(!next && document.fullscreenElement)document.exitFullscreen().catch(()=>{});
    }
    on(document,'fullscreenchange',()=>{if(!document.fullscreenElement)enlarged(false);});
    on(expand,'click',toggleExpand);
    on(view,'change',()=>preset(view.value));
    on(find('.home-view'),'click',()=>preset('orbit'));
    on(helpButton,'click',()=>showHelp(help.hidden));
    on(canvas,'pointerdown',()=>showHelp(false));
    on(canvas,'dblclick',frameObject);
    on(wire,'click',()=>{
        edge=!edge;wire.setAttribute('aria-pressed',String(edge));rig.showWire(edge);queue();
    });
    for(const [axis,mode] of Object.entries({x:'side',y:'top',z:'front'}))
        on(gizmo.querySelector('button.'+axis),'click',()=>preset(mode));
    on(document,'keydown',e=>{
        if(e.key==='Escape'){
            if(!help.hidden)showHelp(false);
            else if(host.classList.contains('expanded'))toggleExpand();
            else if(host.contains(document.activeElement))preset('orbit');
        }
    });
    on(canvas,'keydown',e=>{
        const key=e.key.toLowerCase();
        if(key==='home')preset('orbit');
        else if(key==='f')frameObject();
        else if(['x','y','z'].includes(key))preset(({x:'side',y:'top',z:'front'})[key]);
        else if(camera===perspective && ['arrowup','arrowdown','arrowleft','arrowright','+','-','='].includes(key)){
            follow=false;
            const delta=camera.position.clone().sub(controls.target);
            const s=new T.Spherical().setFromVector3(delta);
            if(key==='arrowup')s.phi-=.13;
            if(key==='arrowdown')s.phi+=.13;
            if(key==='arrowleft')s.theta-=.13;
            if(key==='arrowright')s.theta+=.13;
            if(key==='-'||key==='+'||key==='=')s.radius*=key==='-'?1.12:.9;
            s.makeSafe();
            camera.position.setFromSpherical(s).add(controls.target);controls.update();queue();
        } else return;
        e.preventDefault();
    });
    on(canvas,'webglcontextlost',event=>{
        event.preventDefault();
        loading.textContent='Vue 3D interrompue. Le scan peut continuer sur le Pi.';
        loading.hidden=false;
    });
    on(canvas,'webglcontextrestored',()=>{
        loading.hidden=true;
        renderer.shadowMap.needsUpdate=true;queue();
    });

    resize();preset('orbit');
    const observer=new ResizeObserver(resize);
    observer.observe(space);
    fetch(new URL('./scanner.bin',import.meta.url),{signal:abort.signal})
        .then(response=>{if(!response.ok)throw Error('Modèle du scanner absent');return response.arrayBuffer();})
        .then(data=>{
            if(closed)return;
            rig.load(data);
            renderer.shadowMap.needsUpdate=true;
            loading.hidden=true;
            host.dataset.ready='true';
            queue();
        }).catch(error=>{
            if(!closed) {
                loading.textContent='Modèle 3D indisponible. Recharge la page.';
                console.error(error);
            }
        });

    return {
        sync(id,simulation,views,first,ring,taken,state,azimuth,tilt) {
            rig.setViews(views);
            preview.update({id,simulation,views,first,ring,taken,state});
            const stamp=[id,views,ring,taken,state,azimuth,tilt].join('/');
            if(previousPose===stamp)return;
            previousPose=stamp;
            const completed=ring && taken>=ring*views && azimuth===0;
            const toA=azimuth+360*Math.max(0,ring-1+(completed?1:0));
            if(currentId!==id || reduced.matches || state!=='running') {
                animation=null;angle=toA;elevation=tilt;
                renderer.shadowMap.needsUpdate=true;
            } else if((animation?.toA??angle)!==toA || (animation?.toE??elevation)!==tilt) {
                animation={a:angle,e:elevation,toA,toE:tilt,t:performance.now(),ms:simulation?480:320};
            }
            currentId=id;
            queue();
        },
        dispose() {
            closed=true;abort.abort();preview.dispose();
            observer.disconnect();controls.dispose();cancelAnimationFrame(frame);
            destroyTree(scene);renderer.dispose();
        }
    };
}
