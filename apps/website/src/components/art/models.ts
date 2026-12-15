/**
 * Geometry for the product art, ported from the prototype's 3D playground
 * (website-prototype/prototypes/playground/3d/models.js). Each model is
 * centred and scaled to a unit bounding sphere, and carries an `accent`
 * attribute (1 on parts drawn in signal orange).
 */
import * as THREE from "three";
import { SVGLoader } from "three/addons/loaders/SVGLoader.js";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import { phoenixGlyph } from "./phoenix-glyph";

export type ModelId = "phoenix" | "dial";

const BUILDERS: Record<ModelId, () => THREE.BufferGeometry> = {
  phoenix: buildPhoenix,
  dial: buildDial,
};

const cache = new Map<ModelId, THREE.BufferGeometry>();

export function loadModel(id: ModelId): THREE.BufferGeometry {
  let g = cache.get(id);
  if (!g) {
    g = normalise(BUILDERS[id]());
    cache.set(id, g);
  }
  return g;
}

/** A model with `userData.axial` set stays centred on its vertical axis, which it turns about. */
function normalise(g: THREE.BufferGeometry) {
  g.computeBoundingBox();
  const c = g.boundingBox!.getCenter(new THREE.Vector3());
  if (g.userData.axial) c.x = c.z = 0;
  g.translate(-c.x, -c.y, -c.z);
  g.computeBoundingSphere();
  const s = 1 / g.boundingSphere!.radius;
  g.scale(s, s, s);
  g.computeBoundingBox();
  g.computeBoundingSphere();
  return g;
}

/**
 * Like THREE.EdgesGeometry, but keeps every edge at or above minAngle together
 * with its dihedral angle in degrees (open boundaries count as 180).
 */
export function featureEdges(g: THREE.BufferGeometry, minAngle: number) {
  const pos = g.attributes.position as THREE.BufferAttribute;
  const idx = g.index?.array;
  const tris = (idx ? idx.length : pos.count) / 3;
  const vi = (t: number, k: number) => (idx ? idx[t * 3 + k] : t * 3 + k);
  const prec = 1e4;
  const keyOf = (i: number) => `${Math.round(pos.getX(i) * prec)},${Math.round(pos.getY(i) * prec)},${Math.round(pos.getZ(i) * prec)}`;
  const A = new THREE.Vector3(), B = new THREE.Vector3(), C = new THREE.Vector3();
  const normals = new Float32Array(tris * 3);
  const edges = new Map<string, { v0: number; v1: number; f1: number; f2?: number }>();
  for (let t = 0; t < tris; t++) {
    A.fromBufferAttribute(pos, vi(t, 0));
    B.fromBufferAttribute(pos, vi(t, 1));
    C.fromBufferAttribute(pos, vi(t, 2));
    C.sub(B);
    B.sub(A);
    B.cross(C);
    if (B.lengthSq() < 1e-20) continue;
    B.normalize();
    normals.set([B.x, B.y, B.z], t * 3);
    const keys = [keyOf(vi(t, 0)), keyOf(vi(t, 1)), keyOf(vi(t, 2))];
    for (let k = 0; k < 3; k++) {
      const a = keys[k], b = keys[(k + 1) % 3];
      if (a === b) continue;
      const ek = a < b ? `${a}|${b}` : `${b}|${a}`;
      const e = edges.get(ek);
      if (e) e.f2 ??= t;
      else edges.set(ek, { v0: vi(t, k), v1: vi(t, (k + 1) % 3), f1: t });
    }
  }
  const p: number[] = [], ang: number[] = [];
  for (const e of edges.values()) {
    let deg = 180;
    if (e.f2 !== undefined) {
      const d = normals[e.f1 * 3] * normals[e.f2 * 3] + normals[e.f1 * 3 + 1] * normals[e.f2 * 3 + 1] + normals[e.f1 * 3 + 2] * normals[e.f2 * 3 + 2];
      deg = (Math.acos(Math.min(1, Math.max(-1, d))) * 180) / Math.PI;
    }
    if (deg < minAngle) continue;
    p.push(pos.getX(e.v0), pos.getY(e.v0), pos.getZ(e.v0), pos.getX(e.v1), pos.getY(e.v1), pos.getZ(e.v1));
    ang.push(deg);
  }
  return { positions: new Float32Array(p), angles: new Float32Array(ang) };
}

interface Placement { x?: number; y?: number; z?: number; rx?: number; ry?: number; rz?: number }

function kit() {
  const parts: THREE.BufferGeometry[] = [];
  const add = (geo: THREE.BufferGeometry, accent = 0, { x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0 }: Placement = {}) => {
    geo.deleteAttribute("uv");
    geo.rotateX(rx).rotateY(ry).rotateZ(rz).translate(x, y, z);
    geo.setAttribute("accent", new THREE.BufferAttribute(new Float32Array(geo.attributes.position.count).fill(accent), 1));
    parts.push(geo);
  };
  return { add, done: () => mergeGeometries(parts) };
}

/**
 * The Phoenix glyph extruded from its SVG paths. The translucent paths of the
 * flat mark are extruded shallower and set back.
 */
function buildPhoenix() {
  const { add, done } = kit();
  const { paths } = new SVGLoader().parse(`<svg xmlns="http://www.w3.org/2000/svg">${phoenixGlyph}</svg>`);
  for (const path of paths) {
    const style = path.userData?.style as { opacity?: number } | undefined;
    const soft = (style?.opacity ?? 1) < 1;
    const depth = soft ? 4 : 7;
    for (const shape of path.toShapes()) {
      const geo = new THREE.ExtrudeGeometry(shape, { depth, curveSegments: 10, bevelEnabled: false });
      add(geo, 0, { rx: Math.PI, z: soft ? -1.5 : 0 });
    }
  }
  return done();
}


/**
 * A trace as a flame graph wound into a ring, for a dial scene to turn. Angle
 * is time, and each level of the span tree is a ring outside its parent's,
 * stepping up like a bowl so the far side faces the reader. The innermost ring
 * is unbroken: the conventions every trace is recorded on. On it, three
 * agent runs, each with its model and tool calls, and under the tools their
 * retrieval and other steps.
 */
const DIAL_RINGS = [
  { r0: 1.5, r1: 2, h: 0.2 },
  { r0: 2.06, r1: 2.5, h: 0.36 },
  { r0: 2.56, r1: 2.92, h: 0.5 },
  { r0: 2.98, r1: 3.28, h: 0.62 },
];
/** Spans as [ring, start°, end°], three runs a turn. */
const DIAL_SPANS: [ring: number, start: number, end: number][] = [
  [1, 2, 112], [2, 5, 30], [2, 33, 80], [3, 36, 55], [3, 58, 77], [2, 83, 109],
  [1, 122, 232], [2, 125, 160], [2, 163, 229], [3, 166, 195], [3, 198, 226],
  [1, 242, 352], [2, 245, 262], [2, 265, 298], [2, 301, 349], [3, 304, 322],
];
const RAD = Math.PI / 180;

function buildDial() {
  const { add, done } = kit();
  // Facets about 2° wide, under the edge levels' threshold, so arcs draw smooth.
  const extrude = (shape: THREE.Shape, deg: number, h: number) =>
    add(new THREE.ExtrudeGeometry(shape, { depth: h, curveSegments: Math.max(2, Math.ceil(deg / 4)), bevelEnabled: false }), 0, { rx: Math.PI / 2, y: h });
  const base = DIAL_RINGS[0];
  const ring = new THREE.Shape().absarc(0, 0, base.r1, 0, Math.PI * 2, false);
  ring.holes.push(new THREE.Path().absarc(0, 0, base.r0, 0, Math.PI * 2, true));
  extrude(ring, 360, base.h);
  for (const [level, start, end] of DIAL_SPANS) {
    const { r0, r1, h } = DIAL_RINGS[level];
    const s = new THREE.Shape().absarc(0, 0, r1, start * RAD, end * RAD, false);
    s.absarc(0, 0, r0, end * RAD, start * RAD, true);
    extrude(s, end - start, h);
  }
  const g = done();
  g.userData.axial = true;
  return g;
}
