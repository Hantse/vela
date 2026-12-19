// SPDX-License-Identifier: GPL-3.0-only
// Nominal cable routes for the assembly guide. Rigid CSI path, flexible
// pivot loop. The sleeve shape illustrates slack, not a cable simulation.
export function wiring(T,scene,pivot) {
  const V=T.Vector3;
  const strip=[];
  function at(x,y) { strip.push([x,y]); }
  at(-17.7,-254.9);
  for(let i=0;i<=24;i++) {
    const a=i*Math.PI/48;
    at(-115-22*Math.sin(a),-232.9-22*Math.cos(a));
  }
  for(let i=0;i<=24;i++) {
    const t=i/24;
    at(-137-19*t*t*(3-2*t),-179+42*t);
  }
  at(-156,-122.5);

  function ribbon(points) {
    const geometry=new T.BufferGeometry(), vertices=[], triangles=[];
    points.forEach(([x,y],i)=>{
      vertices.push(x,y,-8,x,y,8);
      const n=2*i;
      if(i) triangles.push(n-2,n-1,n,n,n-1,n+1);
    });
    geometry.setAttribute('position',new T.Float32BufferAttribute(vertices,3));
    geometry.setIndex(triangles);
    geometry.computeVertexNormals();
    const mesh=new T.Mesh(geometry,new T.MeshStandardMaterial({color:0xe9a455,side:T.DoubleSide}));
    mesh.position.z=pivot;
    scene.add(mesh);
    return mesh;
  }
  const full=ribbon(strip), exit=ribbon(strip.filter(([,y])=>y>=-196));
  const sleeve=new T.Mesh(new T.BufferGeometry(),new T.MeshStandardMaterial({color:0x344047,roughness:.78}));
  scene.add(sleeve);
  let pose;

  // Anchor the strain relief to the moving lid. Let the loop open to the
  // outside as the arm descends, keeping a constant illustrative length.
  function route(angle,offset) {
    const end=(y)=>new V(-173,y,-19).applyAxisAngle(new V(1,0,0),angle).add(new V(0,0,pivot));
    return new T.CatmullRomCurve3([
      new V(-83,-53,-75),new V(-110,-70,-81),new V(-141,-79,-77),
      new V(-176,-70,-53),new V(-190-offset,-47,-30),
      new V(-195-offset,-15,-9),new V(-188-offset*.6,2,7),
      end(-15),end(-29),end(-49)
    ]);
  }
  const length=route(-Math.PI/4,8).getLength();
  return function update(view,degrees) {
    full.visible=sleeve.visible=view===0;
    exit.visible=view===2;
    const angle=-degrees*Math.PI/180;
    full.rotation.x=exit.rotation.x=angle;
    if(!sleeve.visible || angle===pose) return;
    pose=angle;
    let low=0, high=65;
    for(let i=0;i<10;i++) {
      const t=(low+high)*.5;
      if(route(angle,t).getLength()<length) low=t;
      else high=t;
    }
    sleeve.geometry.dispose();
    sleeve.geometry=new T.TubeGeometry(route(angle,high),80,4.4,12,false);
  };
}
