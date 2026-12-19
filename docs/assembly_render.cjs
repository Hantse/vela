// SPDX-License-Identifier: GPL-3.0-only
// CPU-only orthographic renderer. Geometry by Vela contributors (CERN-OHL-S-2.0).
// One JSON request per line on stdin, then w × h RGB triples on stdout.
const fs = require('node:fs');
const page = fs.readFileSync('Visite.html', 'utf8');
const start = page.indexOf('of [', page.indexOf('for(const {name,color,xyz,indices}')) + 3;
const shapes = {};
for (const {name, xyz, indices} of JSON.parse(page.slice(start, page.indexOf('}]', start)+2))) {
  function values(s, T) {
    const b = Buffer.from(s, 'base64');
    return new T(b.buffer, b.byteOffset, b.byteLength/4);
  }
  shapes[name.split('_')[0]] = [values(xyz, Float32Array), values(indices, Uint32Array)];
}

function picture({width:w, height:h, parts, basis, origin, scale, bg}) {
  const size = w*h;
  const pixels = Buffer.alloc(size*3, Buffer.from(bg));
  const depth = new Float32Array(size).fill(-Infinity);
  const surface = new Uint8Array(size);
  const [u,v,t] = basis;
  let index = 0;
  for (const [part, offset, rgb] of parts) {
    ++index;
    const [xyz, tri] = typeof part === 'string' ? shapes[part] : part;
    const p = new Float32Array(xyz.length);
    for (let i=0; i<xyz.length; i+=3) {
      const x=xyz[i]+offset[0], y=xyz[i+1]+offset[1], z=xyz[i+2]+offset[2];
      p[i] = w/2 + scale*(u[0]*x + u[1]*y + u[2]*z - origin[0]);
      p[i+1] = h/2 - scale*(v[0]*x + v[1]*y + v[2]*z - origin[1]);
      p[i+2] = scale*(t[0]*x + t[1]*y + t[2]*z);
    }
    for (let i=0; i<tri.length; i+=3) {
      const a=3*tri[i], b=3*tri[i+1], c=3*tri[i+2];
      const x=p[a], y=p[a+1], z=p[a+2];
      const l=Math.max(0, Math.ceil(Math.min(x,p[b],p[c])));
      const r=Math.min(w-1, Math.floor(Math.max(x,p[b],p[c])));
      const top=Math.max(0, Math.ceil(Math.min(y,p[b+1],p[c+1])));
      const bot=Math.min(h-1, Math.floor(Math.max(y,p[b+1],p[c+1])));
      if (l > r || top > bot) continue;
      const bx=p[b]-x, by=p[b+1]-y, bz=p[b+2]-z;
      const cx=p[c]-x, cy=p[c+1]-y, cz=p[c+2]-z;
      const nz=bx*cy-cx*by;
      if (nz >= -1e-8) continue;  // image y points down
      const nx=by*cz-cy*bz, ny=cx*bz-bx*cz;
      const norm=Math.sqrt(nx*nx+ny*ny+nz*nz);
      const light=.78+.30*Math.max(-.55,(.4*nx+.70*ny-.57*nz)/norm);
      const red=Math.min(255,rgb[0]*light);
      const green=Math.min(255,rgb[1]*light);
      const blue=Math.min(255,rgb[2]*light);
      for (let j=top; j<=bot; ++j) {
        const dy=j-y;
        for (let k=l, m=j*w+l; k<=r; ++k,++m) {
          const dx=k-x;
          const s=dx*cy-dy*cx, t=dy*bx-dx*by;
          if (s>1e-6 || t>1e-6 || s+t<nz-1e-6) continue;
          const d=z+(s*bz+t*cz)/nz;
          if (depth[m] >= d) continue;
          depth[m]=d;
          surface[m]=index;
          pixels[m*3]=red;
          pixels[m*3+1]=green;
          pixels[m*3+2]=blue;
        }
      }
    }
  }
  // Depth and part edges outline the CAD silhouettes without drawing hidden wires.
  for (let i=w+1;i<size-w-1;++i) {
    if (!surface[i]) continue;
    const d = depth[i], s = surface[i];
    const edge = surface[i-1]!==s || surface[i+1]!==s || surface[i-w]!==s || surface[i+w]!==s ||
      d - Math.min(depth[i-1],depth[i+1],depth[i-w],depth[i+w]) > 5;
    const ao = (depth[i-4]>d+6)+(depth[i+4]>d+6)+(depth[i-4*w]>d+6)+(depth[i+4*w]>d+6);
    const f=edge ? .38 : 1-ao*.09;
    if(f<1) for(let j=3*i;j<3*i+3;j++) pixels[j]*=f;
  }
  return pixels;
}

require('node:readline').createInterface({input:process.stdin})
  .on('line', line => process.stdout.write(picture(JSON.parse(line))));
