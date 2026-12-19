// Test local, sans navigateur, sans équipement et sans paquet npm.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as T from './ui/wwwroot/vendor/three.module.min.js';
import {createRig, destroyTree} from './ui/wwwroot/rig.js';

const bytes = readFileSync(new URL('./ui/wwwroot/scanner.bin', import.meta.url));
const scene = new T.Scene();
const rig = createRig(scene);
rig.load(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength));
const marks = (vector, expected) => assert.ok(
    vector.distanceTo(new T.Vector3(...expected)) < 0.0001, vector.toArray().join(', ')
);
const bounds = obj => new T.Box3().setFromObject(obj, true);
const platter = scene.getObjectByName('Platter');
const lens = scene.getObjectByName('lens');
const camera = new T.Box3();
for (const part of lens.parent.children) if (part.isMesh) camera.union(bounds(part));
marks(camera.getSize(new T.Vector3()), [35.12, 40.12, 14.9]);
marks(bounds(platter).min, [-105, -6, -105]);
marks(bounds(platter).max, [105, 0, 105]);
for (const tilt of [0, 5, 15, 30, 45]) {
    const phi = tilt * Math.PI / 180;
    rig.setPose(90, tilt);
    scene.updateMatrixWorld(true);
    marks(platter.localToWorld(new T.Vector3(0, 0, 105)), [105, 0, 0]);
    marks(lens.localToWorld(new T.Vector3(0, 0, 245)), [0, 40 + 245*Math.sin(phi), 245*Math.cos(phi)]);
}
// Supply a decoded image in memory so the worker runs its normal segmentation path.
globalThis.self = {location: new URL('http://localhost/')};
const urls = Array.from({length: 8}, (_, i) => '/frame-' + i + '.jpg');
const requests = [];
globalThis.fetch = async url => {
    requests.push(url.pathname);
    return {ok: true, blob: async () => new Blob()};
};
globalThis.createImageBitmap = async () => ({width: 240, height: 320, close() {}});
globalThis.OffscreenCanvas = class {
    getContext() { return this; }
    drawImage() {}
    getImageData(x, y, width, height) {
        const data = new Uint8ClampedArray(width * height * 4).fill(255);
        for (let row = 75; row < 245; row++)
            data.fill(0, 4 * (width * row + 60), 4 * (width * row + 180));
        return {width, height, data};
    }
};
await import('./ui/wwwroot/preview-worker.js');
let result;
self.postMessage = item => { if (item.type !== 'progress') result = item; };
await self.onmessage({data:{id:'test', elevation:15}});
assert.equal(result.type, 'error');
await self.onmessage({data:{id:'test', urls, elevation:15}});
assert.equal(result.type, 'mesh', result.message);
assert.deepEqual(requests, urls);
assert.ok(result.positions.length > 0 && result.positions.every(Number.isFinite));
rig.setShape(result.positions);
rig.showWire(false);
destroyTree(scene);
console.log('Dimensions, rotations et aperçu Low vérifiés.');
