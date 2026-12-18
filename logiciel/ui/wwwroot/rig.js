import * as T from './vendor/three.module.min.js';

const radians = Math.PI / 180;
export const radius = 245;
export const pivotY = 40;
// Champ indicatif en portrait pour l'IMX519 B0371.
export const lensField = {horizontal:49.5, vertical:66};
const palette = { Platter:0x394d65, abs:0x66798e, lid:0x52667c, lens:0x040a14 };

function line(points,color,opacity=1,segments=false) {
    const geometry=new T.BufferGeometry().setFromPoints(points.map(p=>new T.Vector3(...p)));
    const material=new T.LineBasicMaterial({color,transparent:opacity<1,opacity,depthWrite:false});
    return segments ? new T.LineSegments(geometry,material) : new T.Line(geometry,material);
}

function dial(table,views) {
    // Une encoche par prise de vue. Le repère long est solidaire du plateau.
    const marks=[];
    for (let i=0;i<views;i++) {
        const a=i*2*Math.PI/views;
        for (const r of [i===0?78:90,99]) marks.push([Math.sin(a)*r,0.65,Math.cos(a)*r]);
    }
    const group=new T.Group();
    group.add(line(marks,0xa7d9de,.86,true));
    const marker=new T.Mesh(new T.BoxGeometry(4,1.3,17),new T.MeshBasicMaterial({color:0x52f6ce}));
    marker.position.set(0,.95,91.5);
    group.add(marker);
    const rim=new T.Mesh(new T.RingGeometry(99.5,100.8,128),new T.MeshBasicMaterial({color:0x53bfb4}));
    rim.rotation.x=-Math.PI/2;rim.position.y=.6;
    group.add(rim);
    table.add(group);
    return group;
}

// Le centre de visée se trouve à 40 mm au-dessus du plan du plateau.
// Le cône tronqué illustre la direction optique, sans calibration de l’objectif.
function makeOptics(arm) {
    const eye=new T.Group();
    eye.position.z=radius;
    arm.add(eye);
    const cone=new T.Group();
    eye.add(cone);
    const apex=[0,0,-1];
    const w=95*Math.tan(lensField.horizontal*radians/2);
    const h=95*Math.tan(lensField.vertical*radians/2);
    const corners=[[-w,-h,-96],[w,-h,-96],[w,h,-96],[-w,h,-96]];
    const triangles=[];
    for(let i=0;i<4;i++) {
        cone.add(line([apex,corners[i]],0x55e6e3,.9));
        triangles.push(...apex,...corners[i],...corners[(i+1)%4]);
    }
    const g=new T.BufferGeometry();
    g.setAttribute('position',new T.Float32BufferAttribute(triangles,3));
    cone.add(new T.Mesh(g,new T.MeshBasicMaterial({color:0x45efe1,side:T.DoubleSide,
        transparent:true,opacity:.055,depthWrite:false})));
    cone.add(line([...corners,corners[0]],0x65fff2,.8));
    const axis=new T.Line(new T.BufferGeometry().setFromPoints([new T.Vector3(),new T.Vector3(0,0,-radius)]),
        new T.LineDashedMaterial({color:0xb8ffec,dashSize:6,gapSize:4,transparent:true,opacity:.72}));
    axis.computeLineDistances();
    cone.add(axis);
    const rim=new T.Mesh(new T.RingGeometry(2.6,3.8,32),new T.MeshBasicMaterial({color:0x44efd2,side:T.DoubleSide}));
    rim.position.z=-.5;
    cone.add(rim);
    return cone;
}

export function destroyTree(root) {
    const materials=new Set();
    root.traverse(obj=>{
        obj.geometry?.dispose();
        if (obj.material) materials.add(obj.material);
        obj.shadow?.dispose();
    });
    for(const material of materials) material.dispose();
    root.removeFromParent();
}

export function createRig(scene) {
    const groups={};
    for (const [name,xyz] of Object.entries({
        table:[0,0,0],arm:[0,pivotY,0]
    })) {
        const group=new T.Group();
        group.position.set(...xyz);
        groups[name]=group;
        scene.add(group);
    }
    const cone=makeOptics(groups.arm);
    const part=new T.Group();
    groups.table.add(part);
    let divisions=0,marks;
    return {
        load(data) {
            // Formes générées par generate_scene.py à 0°, en millimètres.
            const length=new DataView(data).getUint32(0,true);
            const parts=JSON.parse(new TextDecoder().decode(new Uint8Array(data,4,length)));
            let offset=4+length;
            const materials=new Map();
            for(const {name,group,vertices,indices} of parts) {
                const parent=groups[group];
                const geometry=new T.BufferGeometry();
                geometry.setAttribute('position',new T.BufferAttribute(new Float32Array(data,offset,3*vertices),3));
                offset+=12*vertices;
                geometry.setIndex(new T.BufferAttribute(new Uint32Array(data,offset,indices),1));
                offset+=4*indices;
                if (!parent || !Object.hasOwn(palette,name)) continue;
                geometry.translate(...parent.position.clone().negate().toArray());
                const color=palette[name]??0x899cae;
                if(!materials.has(color)) materials.set(color,new T.MeshPhongMaterial({
                    color,specular:0x1b2533,shininess:25,flatShading:true
                }));
                const mesh=new T.Mesh(geometry,materials.get(color));
                mesh.name=name;mesh.receiveShadow=mesh.castShadow=true;
                parent.add(mesh);
            }
            if(offset!==data.byteLength) throw Error('Modèle du scanner incomplet.');
        },
        setPose(angle,elevation) {
            groups.table.rotation.y=angle*radians;
            groups.arm.rotation.x=-elevation*radians;
        },
        setViews(views) {
            if(views===divisions)return;
            if(marks)destroyTree(marks);
            marks=dial(groups.table,views);
            divisions=views;
        },
        lensView(active){cone.visible=!active;},
        setShape(positions) {
            for(const child of [...part.children]) destroyTree(child);
            const geo=positions ? new T.BufferGeometry() : new T.CylinderGeometry(36,36,80,32,5);
            if(positions) {
                geo.setAttribute('position',new T.BufferAttribute(positions,3));
                geo.scale(116,116,116);
                geo.computeVertexNormals();
            } else geo.translate(0,40,0);
            const solid=new T.Mesh(geo,new T.MeshPhongMaterial({
                color:0x2db196,emissive:0x05342d,specular:0x40655f,
                flatShading:!!positions,polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1
            }));
            solid.castShadow=solid.receiveShadow=true;
            part.add(solid);
            const wire=new T.LineSegments(new T.WireframeGeometry(geo),
                new T.LineBasicMaterial({color:positions?0x063b3d:0x91ffe6,transparent:true,opacity:positions ? .25 : .45}));
            wire.name='wire';
            part.add(wire);
        },
        showWire(visible){part.getObjectByName('wire').visible=visible;}
    };
}

export function environment(scene) {
    const grid=new T.Group();
    scene.add(grid);
    // Segments courts pour garder le quadrillage lisible même en vue rapprochée.
    const minor=[],major=[],xAxis=[],zAxis=[];
    for(let i=-40;i<=40;i++) {
        const path=i%4 ? minor : major;
        for(let n=-1000;n<1000;n+=100) {
            (i===0?xAxis:path).push([n,0,25*i],[n+100,0,25*i]);
            (i===0?zAxis:path).push([25*i,0,n],[25*i,0,n+100]);
        }
    }
    grid.add(line(minor,0x71879f,.20,true),line(major,0x8c9fb1,.36,true),
        line(xAxis,0xff6368,.76,true),line(zAxis,0x528eff,.88,true));
    grid.position.y=-6.25;
    const floor=new T.Mesh(new T.PlaneGeometry(2000,2000),new T.ShadowMaterial({opacity:.34}));
    floor.rotation.x=-Math.PI/2;floor.position.y=-6.1;
    floor.receiveShadow=true;
    scene.add(floor);
    scene.add(new T.HemisphereLight(0xdcf1ff,0x899ab8,1.55));
    const key=new T.DirectionalLight(0xfff6e8,2.1);
    key.position.set(250,580,340);key.castShadow=true;
    key.shadow.mapSize.set(1024,1024);
    Object.assign(key.shadow.camera,{left:-410,right:410,top:410,bottom:-410,near:80,far:1500});
    key.shadow.normalBias=.45;key.shadow.bias=-.0002;
    const fill=new T.DirectionalLight(0x9fe0ff,1.45);
    fill.position.set(-500,160,-180);
    scene.add(key,fill);
    return grid;
}
