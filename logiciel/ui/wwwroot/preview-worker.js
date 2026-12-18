// Enveloppe visuelle du premier tour. Toutes les mesures sont relatives.
// X à droite, Y vertical, Z vers l'objectif à 0°. Rotation du plateau autour de +Y.
'use strict';

const tau = 2 * Math.PI;
const maskError = 'Silhouettes insuffisantes. Centre l’objet entier sur un plateau et un fond unis, contrastés.';
const shapeError = 'Les silhouettes ne concordent pas. Vérifie le centrage, la netteté et le contraste.';
const median = values => values.sort((a, b) => a - b)[values.length >> 1];

// Un seul JPEG décodé à la fois, sans charger les fichiers suivants en mémoire.
async function photograph(url) {
    const target = new URL(url, self.location.href);
    if (target.origin !== self.location.origin) throw new Error('Photo inaccessible.');
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 25000);
    try {
        const response = await fetch(target, {
            mode: 'same-origin', redirect: 'error', signal: controller.signal
        });
        if (!response.ok) throw new Error();
        const blob = await response.blob();
        const image = await createImageBitmap(blob, {resizeWidth: 320, resizeQuality: 'medium'});
        try {
            const ratio = 320 / Math.max(image.width, image.height);
            // La caméra est montée avec la nappe à gauche vue de dos. Redresser
            // la miniature de travail seulement, sans modifier le JPEG original.
            const rotate = image.width > image.height;
            const w = Math.round((rotate ? image.height : image.width) * ratio);
            const h = Math.round((rotate ? image.width : image.height) * ratio);
            const canvas = new OffscreenCanvas(w, h);
            const context = canvas.getContext('2d', {willReadFrequently: true});
            if (rotate) {
                context.translate(w, 0);
                context.rotate(Math.PI / 2);
                context.drawImage(image, 0, 0, h, w);
            } else {
                context.drawImage(image, 0, 0, w, h);
            }
            return context.getImageData(0, 0, w, h);
        } finally {
            image.close();
        }
    } catch {
        throw new Error('Lecture des photos impossible. Vérifie la connexion au Pi.');
    } finally {
        clearTimeout(timeout);
    }
}

// Estimation du fond à gauche et à droite de chaque ligne. L'interpolation
// compense un gradient d'éclairage. La teinte du plateau peut aussi être
// échantillonnée en bas si le plateau ne s'étend pas jusqu'aux bords.
function foreground({data, width: w, height: h}) {
    const mask = new Uint8Array(w * h);
    const strip = Math.round(w * 0.045);
    function sample(x, y, length) {
        const rgb = [[], [], []];
        for (let i = 0; i < length; i++) {
            const p = 4 * (y * w + x + i);
            for (let k = 0; k < 3; k++) rgb[k].push(data[p + k]);
        }
        return rgb.map(median);
    }
    function differs(p, r, g, b) {
        const dr = data[p] - r, dg = data[p + 1] - g, db = data[p + 2] - b;
        const max = Math.max(dr, dg, db), min = Math.min(dr, dg, db);
        // Écarte les ombres légères tout en gardant les couleurs saturées.
        return max - min > 35 || Math.max(max, -min) > Math.max(34, (r + g + b) * 0.064);
    }
    let floor = sample(Math.round(w / 2) - strip, h - 4, strip * 2);
    // Quand le disque se voit en entier, le dernier rang de pixels
    // appartient au fond. Chercher alors une bande commune aux deux
    // côtés du plateau, hors de la zone centrale occupée par l'objet.
    const bands = [];
    for (let y = Math.floor(h * 0.59); y < h - 4; y += 2) {
        const x = Math.round(w * 0.145);
        const left = sample(x - (strip >> 1), y, strip);
        const right = sample(w - x - (strip >> 1), y, strip);
        const edge = sample(1, y, strip);
        if (left.every((v, k) => Math.abs(v - right[k]) < 22) &&
            left.some((v, k) => Math.abs(v - edge[k]) > 25))
            bands.push(left.map((v, k) => (v + right[k]) / 2));
    }
    if (bands.length >= 4) floor = [0, 1, 2].map(k => median(bands.map(row => row[k])));
    for (let y = 0; y < h; y++) {
        const a = sample(1, y, strip), b = sample(w - strip - 1, y, strip);
        for (let x = 0; x < w; x++) {
            const i = y * w + x, t = x / (w - 1);
            if (differs(i * 4, a[0] * (1 - t) + b[0] * t,
                a[1] * (1 - t) + b[1] * t, a[2] * (1 - t) + b[2] * t)
                && (y < h * 0.52 || differs(i * 4, floor[0], floor[1], floor[2]))) mask[i] = 1;
        }
    }
    // Vote local pour retirer les points isolés et lisser les artefacts JPEG.
    const smooth = new Uint8Array(w * h);
    for (let y = 1; y < h - 1; y++) {
        for (let i = y * w + 1; i < (y + 1) * w - 1; i++) {
            let count = 0;
            for (let j = i - w; j <= i + w; j += w) count += mask[j - 1] + mask[j] + mask[j + 1];
            if (count >= 5) smooth[i] = 1;
        }
    }
    return {mask: smooth, w, h};
}

// Données de démonstration uniquement. Chaque ellipsoïde est projeté sur
// le plan de la caméra. Le maillage est ensuite reconstruit comme en réel.
function demoMask(c, s, ce, se) {
    const w = 256, h = 256, scale = 210;
    const mask = new Uint8Array(w * h);
    function ellipsoid(x, y, z, rx, ry, rz, tilt = 0) {
        const a = Math.cos(tilt), b = Math.sin(tilt);
        const u = [c * a * rx, -c * b * ry, s * rz];
        const v = [(-s * se * a - ce * b) * rx, (s * se * b - ce * a) * ry, c * se * rz];
        const dot = (p, q) => p[0] * q[0] + p[1] * q[1] + p[2] * q[2];
        const uu = dot(u, u), uv = dot(u, v), vv = dot(v, v);
        const x0 = w / 2 + scale * (x * c + z * s);
        const y0 = h / 2 + scale * ((z * c - x * s) * se - (y - 0.36) * ce);
        for (let j = 0; j < h; j++) {
            const dy = (j - y0) / scale;
            if (dy * dy >= vv) continue;
            const center = x0 + scale * uv / vv * dy;
            const radius = scale * Math.sqrt((uu - uv * uv / vv) * (1 - dy * dy / vv));
            mask.fill(1, w * j + Math.ceil(center - radius), w * j + Math.floor(center + radius) + 1);
        }
    }
    ellipsoid(-0.035, 0.225, 0, 0.35, 0.23, 0.25);
    ellipsoid(-0.311, 0.302, 0, 0.17, 0.07, 0.145, -0.5);
    ellipsoid(0.17, 0.528, 0, 0.188, 0.187, 0.183);
    ellipsoid(0.35, 0.487, 0, 0.135, 0.051, 0.119);
    for (const z of [-0.173, 0.173]) ellipsoid(-0.091, 0.232, z, 0.19, 0.117, 0.096, -0.2);
    return {mask, w, h};
}

// Conserve la composante connexe dominante en ignorant les petites taches.
function largest(mask, neighbors) {
    const queue = new Int32Array(mask.length);
    let winner = null;
    for (let seed = 0; seed < mask.length; seed++) {
        if (!mask[seed]) continue;
        mask[seed] = 0;
        queue[0] = seed;
        let size = 1;
        for (let i = 0; i < size; i++) {
            for (const n of neighbors) {
                const j = queue[i] + n;
                if (mask[j]) {
                    queue[size++] = j;
                    mask[j] = 0;
                }
            }
        }
        if (!winner || size > winner.length) winner = queue.slice(0, size);
    }
    return winner;
}

function silhouette({mask, w, h}) {
    const pixels = largest(mask, [1, -1, w, -w]);
    if (!pixels || pixels.length < w * h * 0.007 || pixels.length > w * h * 0.79) return null;
    let x0 = w, y0 = h, x1 = 0, y1 = 0;
    for (const i of pixels) {
        const x = i % w, y = Math.floor(i / w);
        x0 = Math.min(x0, x); x1 = Math.max(x1, x);
        y0 = Math.min(y0, y); y1 = Math.max(y1, y);
        mask[i] = 1;
    }
    if (x0 < 2 || x1 > w - 3 || y0 < 2 || y1 > h - 3 || x1 - x0 < 10 || y1 - y0 < 10) return null;
    const x = (x0 + x1) / 2, y = (y0 + y1) / 2;
    if (Math.abs(x - w / 2) > w * 0.32 || Math.abs(y - h / 2) > h * 0.32) return null;
    return {mask, w, h, x, y, span: Math.max(x1 - x0, y1 - y0), area: pixels.length};
}

// Distance signée au bord de la silhouette. Son interpolation adoucit
// la surface entre deux pixels lors de la projection des voxels.
function distances({mask, w, h}) {
    const d = new Float32Array(mask.length).fill(w + h);
    for (let i = 0; i < d.length; i++) {
        if (mask[i] !== mask[i - 1] || mask[i] !== mask[i + 1]
            || mask[i] !== mask[i - w] || mask[i] !== mask[i + w]) d[i] = 0.5;
    }
    for (let i = w + 1; i < d.length; i++)
        d[i] = Math.min(d[i], d[i - 1] + 1, d[i - w] + 1, d[i - w - 1] + 1.414, d[i - w + 1] + 1.414);
    for (let i = d.length - w - 2; i >= 0; i--)
        d[i] = Math.min(d[i], d[i + 1] + 1, d[i + w] + 1, d[i + w + 1] + 1.414, d[i + w - 1] + 1.414);
    for (let i = 0; i < d.length; i++) if (!mask[i]) d[i] = -d[i];
    return d;
}

const N = 54, plane = N * N, size = plane * N;
function visualHull(views, ce, se, simulation) {
    // Axe de rotation estimé avec la moyenne des contours d'un tour complet.
    const mean = f => views.reduce((sum, v) => sum + f(v), 0) / views.length;
    const px = mean(v => v.x), py = mean(v => v.y);
    // Compensation de l'excentration au premier harmonique.
    const offsetX = 2 * mean(v => (v.x - px) * v.c);
    const offsetZ = 2 * mean(v => (v.x - px) * v.s);
    const step = Math.max(...views.map(v => v.span)) * 1.32 / (N - 1);
    const mid = (N - 1) / 2;
    const field = new Float32Array(size).fill(Infinity);
    // Une silhouette bruitée peut rogner les autres. Pour une série dense,
    // écarter au plus une mesure aberrante par voxel.
    const second = !simulation && views.length >= 11 ? new Float32Array(size).fill(Infinity) : null;
    for (const view of views) {
        const {c, s, w, h} = view;
        const x0 = px + offsetX * c + offsetZ * s;
        const y0 = py + se * (-offsetX * s + offsetZ * c);
        const d = distances(view);
        for (let z = 1; z < N - 1; z++) {
            const dz = step * (z - mid);
            for (let y = 1; y < N - 1; y++) {
                const base = y0 - ce * step * (y - mid) + se * c * dz;
                for (let x = 1; x < N - 1; x++) {
                    const i = x + N * y + plane * z;
                    const dx = step * (x - mid);
                    const u = x0 + c * dx + s * dz;
                    const v = base - se * s * dx;
                    let value = -step;
                    if (u >= 0 && u < w - 1 && v >= 0 && v < h - 1) {
                        const a = u | 0, b = v | 0;
                        const p = b * w + a, fu = u - a, fv = v - b;
                        value = (d[p] * (1 - fu) + d[p + 1] * fu) * (1 - fv)
                            + (d[p + w] * (1 - fu) + d[p + w + 1] * fu) * fv;
                    }
                    if (value < field[i]) {
                        if (second) second[i] = field[i];
                        field[i] = value;
                    } else if (second && value < second[i]) second[i] = value;
                }
            }
        }
    }
    const mask = new Uint8Array(size);
    for (let i = 0; i < size; i++) {
        if (!Number.isFinite(field[i])) field[i] = -step;
        else {
            if (second) field[i] = second[i];
            if (!simulation) field[i] += step * 0.18;
            if (field[i] > 0) mask[i] = 1;
        }
    }
    const component = largest(mask, [-1, 1, -N, N, -plane, plane]);
    if (!component || component.length < 60) throw new Error(shapeError);
    for (const i of component) mask[i] = 1;
    for (let i = 0; i < size; i++) if (!mask[i] && field[i] > 0) field[i] = -step;
    return field;
}

// Surface nets. Un sommet par cellule traversée, une face par arête
// coupée. Les normales pointent vers l'extérieur du volume.
function surface(field) {
    const offsets = [1, N, plane], cells = new Int32Array(size);
    const corners = [0, 1, N, N + 1, plane, plane + 1, plane + N, plane + N + 1];
    let points = [];
    const faces = [];
    for (let z = 0; z < N - 1; z++) {
        for (let y = 0; y < N - 1; y++) {
            for (let x = 0; x < N - 1; x++) {
                const i = x + y * N + z * plane;
                let flags = 0;
                for (let j = 0; j < 8; j++) if (field[i + corners[j]] > 0) flags |= 1 << j;
                if (flags === 0 || flags === 255) continue;
                let sx = 0, sy = 0, sz = 0, count = 0;
                for (let j = 0; j < 8; j++) {
                    const p = i + corners[j], a = field[p];
                    for (let axis = 0; axis < 3; axis++) {
                        if (j & (1 << axis)) continue;
                        const b = field[p + offsets[axis]];
                        if ((a > 0) === (b > 0)) continue;
                        const t = a / (a - b);
                        sx += (j & 1) + (axis === 0 ? t : 0);
                        sy += ((j >> 1) & 1) + (axis === 1 ? t : 0);
                        sz += (j >> 2) + (axis === 2 ? t : 0);
                        count++;
                    }
                }
                const id = points.length / 3;
                cells[i] = id;
                points.push(x + sx / count, y + sy / count, z + sz / count);
                for (let k = 0; k < 3; k++) {
                    const inside = field[i] > 0;
                    if (inside === (field[i + offsets[k]] > 0)) continue;
                    const a = offsets[(k + 1) % 3], b = offsets[(k + 2) % 3];
                    const left = cells[i - a], right = cells[i - b], opposite = cells[i - a - b];
                    const j = inside ? left : right, l = inside ? right : left;
                    faces.push(id, j, opposite, id, opposite, l);
                }
            }
        }
    }
    // Léger lissage du bruit de discrétisation.
    for (let pass = 0; pass < 3; pass++) {
        const accum = new Float32Array(points.length), weights = new Uint16Array(points.length / 3);
        for (let i = 0; i < faces.length; i++) {
            const a = faces[i], b = faces[i % 3 === 2 ? i - 2 : i + 1];
            weights[a]++;
            for (let k = 0; k < 3; k++) accum[a * 3 + k] += points[b * 3 + k];
        }
        for (let i = 0; i < points.length; i++)
            points[i] = 0.58 * points[i] + 0.42 * accum[i] / weights[Math.floor(i / 3)];
    }
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < points.length; i++) {
        lo[i % 3] = Math.min(lo[i % 3], points[i]);
        hi[i % 3] = Math.max(hi[i % 3], points[i]);
    }
    const scale = Math.max(...hi.map((n, k) => n - lo[k]));
    if (!Number.isFinite(scale) || scale < 1) throw new Error(shapeError);
    const origin = [(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2];
    const positions = new Float32Array(3 * faces.length);
    for (let i = 0; i < faces.length; i++)
        for (let k = 0; k < 3; k++)
            positions[3 * i + k] = (points[3 * faces[i] + k] - origin[k]) / scale;
    return positions;
}

self.onmessage = async ({data}) => {
    const {id, urls, elevation} = data;
    const simulation = data.simulation === true;
    try {
        const count = simulation ? (data.views || urls?.length || 24) : urls?.length;
        if (!Number.isInteger(count) || count < 8 || count > 72 ||
            !Number.isFinite(elevation) || elevation < 0 || elevation > 45)
            throw new Error('Données du premier tour incomplètes.');
        if (!simulation && (typeof OffscreenCanvas === 'undefined' || typeof createImageBitmap === 'undefined'))
            throw new Error('La prévisualisation des photos nécessite un navigateur plus récent.');
        const ce = Math.cos(elevation * tau / 360), se = Math.sin(elevation * tau / 360);
        const total = Math.min(24, count);
        const views = [];
        for (let i = 0; i < total; i++) {
            const index = Math.floor(i * count / total);
            const theta = index * tau / count, c = Math.cos(theta), s = Math.sin(theta);
            const image = simulation ? demoMask(c, s, ce, se) : foreground(await photograph(urls[index]));
            const view = silhouette(image);
            if (view) views.push({...view, c, s, index});
            self.postMessage({id, type: 'progress', done: i + 1, total});
        }
        if (views.length < total * 0.8) throw new Error(maskError);
        const area = median(views.map(v => v.area));
        const good = views.filter(v => v.area > area * 0.25 && v.area < area * 4);
        const tooWide = good.some((v, i) => {
            const next = i + 1 < good.length ? good[i + 1].index : good[0].index + count;
            return next - v.index > count / 4;
        });
        if (good.length < total * 0.8 || tooWide) throw new Error(maskError);
        const positions = surface(visualHull(good, ce, se, simulation));
        self.postMessage({id, type: 'mesh', positions, used: good.length}, [positions.buffer]);
    } catch (error) {
        self.postMessage({id, type: 'error', message: error.message || shapeError});
    }
};
