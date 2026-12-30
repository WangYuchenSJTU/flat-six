/**
 * Extract verified 981 <-> 991.1 shared interior 3D parts from local 981 GLB assets
 * and align them into 1:1 991.1 Carrera S Car Space (+X Left, +Y Up, +Z Front, metres).
 *
 * Strictly excludes all 981-only geometry (3-dial cluster, 981 upper dash & vents,
 * 982 steering wheel, Boxster/Spyder badges, clutch pedal, roadster roof console,
 * roll hoops, rear trunk, 981-only frunk carpet tub).
 *
 * Outputs under `.local/garage-models/991/`:
 *   - shared-console-991.glb    (10 OEM sub-parts, interiorZone: console)
 *   - shared-doors-991.glb      (5 OEM sub-parts, interiorZone: door-trim)
 *   - shared-seats-991.glb      (3 OEM sub-parts, interiorZone: seats)
 *   - shared-frunk-trim-991.glb (7 OEM sub-parts, interiorZone: liner)
 *
 * Run: node scripts/build_991_shared_from_981.mjs
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as THREE from "three";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dirname, "..");
const outDir = path.join(root, ".local", "garage-models", "991");
fs.mkdirSync(outDir, { recursive: true });

// Rigid translation from 981 boxster-primary Car Space -> 991.1 Car Space
// Derived from biw-991.glb floorpan/firewall/sills & carrera-s-991-1.glb greenhouse:
//   981 tires minY=-0.095 -> 991 tires minY=0.000, BIW floorpan Y=0.194, Sw1Mtl Y=0.215..1.243
const CABIN_OFFSET = new THREE.Vector3(0, 0.115, -0.025);
const FRUNK_OFFSET = new THREE.Vector3(0, 0.115, 0.045);

// ─── Minimal GLB reader (zero browser DOM dependencies) ───────────────────────
function readGlbFile(absPath) {
  const buf = fs.readFileSync(absPath);
  if (buf.toString("ascii", 0, 4) !== "glTF") {
    throw new Error(`Not a GLB: ${absPath}`);
  }
  const jsonLen = buf.readUInt32LE(12);
  const gltf = JSON.parse(buf.subarray(20, 20 + jsonLen).toString("utf8"));
  const binStart = 20 + jsonLen;
  const binLen = buf.readUInt32LE(binStart);
  const bin = buf.subarray(binStart + 8, binStart + 8 + binLen);

  const nodes = gltf.nodes || [];
  const parent = new Array(nodes.length).fill(-1);
  nodes.forEach((n, i) => (n.children || []).forEach((c) => (parent[c] = i)));

  const worldMats = new Array(nodes.length);
  function getWorld(i) {
    if (worldMats[i]) return worldMats[i];
    const n = nodes[i];
    const local = new THREE.Matrix4();
    if (n.matrix) {
      local.fromArray(n.matrix);
    } else {
      local.compose(
        new THREE.Vector3(...(n.translation || [0, 0, 0])),
        new THREE.Quaternion(...(n.rotation || [0, 0, 0, 1])),
        new THREE.Vector3(...(n.scale || [1, 1, 1])),
      );
    }
    worldMats[i] = parent[i] >= 0 ? getWorld(parent[i]).clone().multiply(local) : local;
    return worldMats[i];
  }

  function readAccessor(idx) {
    const acc = gltf.accessors[idx];
    const bv = gltf.bufferViews[acc.bufferView];
    const byteOffset = (bv.byteOffset || 0) + (acc.byteOffset || 0);
    const numComp = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }[acc.type];
    const compSize = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 }[acc.componentType];
    const stride = bv.byteStride || numComp * compSize;
    const out = new Float32Array(acc.count * numComp);
    for (let i = 0; i < acc.count; i++) {
      const base = byteOffset + i * stride;
      for (let c = 0; c < numComp; c++) {
        const o = base + c * compSize;
        let v = 0;
        switch (acc.componentType) {
          case 5126: v = bin.readFloatLE(o); break;
          case 5125: v = bin.readUInt32LE(o); break;
          case 5123: v = bin.readUInt16LE(o); break;
          case 5121: v = bin.readUInt8(o); break;
          case 5122: v = bin.readInt16LE(o); break;
          case 5120: v = bin.readInt8(o); break;
        }
        out[i * numComp + c] = v;
      }
    }
    return { data: out, count: acc.count, numComp };
  }

  const meshesByName = new Map();
  for (let i = 0; i < nodes.length; i++) {
    const n = nodes[i];
    if (n.mesh == null) continue;
    const mesh = gltf.meshes[n.mesh];
    const name = n.name || mesh.name || `mesh_${i}`;
    const world = getWorld(i);
    const prims = [];
    for (const pr of mesh.primitives || []) {
      if (pr.attributes?.POSITION == null) continue;
      const pos = readAccessor(pr.attributes.POSITION);
      const norm = pr.attributes.NORMAL != null ? readAccessor(pr.attributes.NORMAL) : null;
      const idx = pr.indices != null ? readAccessor(pr.indices) : null;
      prims.push({
        pos: pos.data,
        norm: norm?.data || null,
        idx: idx ? Uint32Array.from(idx.data) : null,
      });
    }
    const list = meshesByName.get(name) || [];
    list.push({ name, world, node: n, prims });
    meshesByName.set(name, list);
  }
  return { gltf, meshesByName };
}

// ─── Geometry helpers ─────────────────────────────────────────────────────────
function transformPrimitives(prims, matrix, mirrorX = false) {
  const mat = mirrorX
    ? new THREE.Matrix4().makeScale(-1, 1, 1).multiply(matrix)
    : matrix.clone();
  const detNeg = mat.determinant() < 0;
  const normalMat = new THREE.Matrix3().getNormalMatrix(mat);
  const v = new THREE.Vector3();
  const nrm = new THREE.Vector3();

  const outPositions = [];
  const outNormals = [];
  const outIndices = [];
  let vOff = 0;

  for (const pr of prims) {
    const count = pr.pos.length / 3;
    for (let i = 0; i < count; i++) {
      v.set(pr.pos[i * 3], pr.pos[i * 3 + 1], pr.pos[i * 3 + 2]).applyMatrix4(mat);
      outPositions.push(v.x, v.y, v.z);
      if (pr.norm) {
        nrm.set(pr.norm[i * 3], pr.norm[i * 3 + 1], pr.norm[i * 3 + 2])
          .applyMatrix3(normalMat)
          .normalize();
        outNormals.push(nrm.x, nrm.y, nrm.z);
      } else {
        outNormals.push(0, 1, 0);
      }
    }
    if (pr.idx) {
      for (let i = 0; i < pr.idx.length; i += 3) {
        const a = vOff + pr.idx[i];
        const b = vOff + pr.idx[i + 1];
        const c = vOff + pr.idx[i + 2];
        if (detNeg) outIndices.push(a, c, b);
        else outIndices.push(a, b, c);
      }
    } else {
      for (let i = 0; i < count; i += 3) {
        const a = vOff + i;
        const b = vOff + i + 1;
        const c = vOff + i + 2;
        if (detNeg) outIndices.push(a, c, b);
        else outIndices.push(a, b, c);
      }
    }
    vOff += count;
  }

  // Recompute clean vertex normals if source lacked them
  if (prims.some((p) => !p.norm)) {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(outPositions, 3));
    geo.setIndex(outIndices);
    geo.computeVertexNormals();
    const na = geo.getAttribute("normal");
    return {
      positions: new Float32Array(outPositions),
      normals: new Float32Array(na.array),
      indices: new Uint32Array(outIndices),
    };
  }
  return {
    positions: new Float32Array(outPositions),
    normals: new Float32Array(outNormals),
    indices: new Uint32Array(outIndices),
  };
}

function mergeChunks(chunks) {
  let totalVerts = 0;
  let totalIdx = 0;
  for (const c of chunks) {
    totalVerts += c.positions.length / 3;
    totalIdx += c.indices.length;
  }
  const positions = new Float32Array(totalVerts * 3);
  const normals = new Float32Array(totalVerts * 3);
  const indices = new Uint32Array(totalIdx);
  let vOff = 0;
  let iOff = 0;
  for (const c of chunks) {
    positions.set(c.positions, vOff * 3);
    normals.set(c.normals, vOff * 3);
    for (let k = 0; k < c.indices.length; k++) {
      indices[iOff + k] = c.indices[k] + vOff;
    }
    vOff += c.positions.length / 3;
    iOff += c.indices.length;
  }
  return { positions, normals, indices };
}

function boxMeshChunk(w, h, d, cx, cy, cz, rx = 0) {
  const geo = new THREE.BoxGeometry(w, h, d);
  if (rx) geo.rotateX(rx);
  geo.translate(cx, cy, cz);
  const pos = geo.getAttribute("position");
  const nrm = geo.getAttribute("normal");
  const idx = geo.getIndex();
  return {
    positions: new Float32Array(pos.array),
    normals: new Float32Array(nrm.array),
    indices: new Uint32Array(idx.array),
  };
}

function cylMeshChunk(rt, rb, h, cx, cy, cz, rx = 0) {
  const geo = new THREE.CylinderGeometry(rt, rb, h, 24);
  if (rx) geo.rotateX(rx);
  geo.translate(cx, cy, cz);
  const pos = geo.getAttribute("position");
  const nrm = geo.getAttribute("normal");
  const idx = geo.getIndex();
  return {
    positions: new Float32Array(pos.array),
    normals: new Float32Array(nrm.array),
    indices: new Uint32Array(idx.array),
  };
}

// ─── Minimal glTF 2.0 binary GLB writer ───────────────────────────────────────
function writeGlb(outPath, parts, materials) {
  const binChunks = [];
  let byteLength = 0;
  function pushBuf(typedArr) {
    const raw = Buffer.from(typedArr.buffer, typedArr.byteOffset, typedArr.byteLength);
    const pad = (4 - (raw.length % 4)) % 4;
    const offset = byteLength;
    binChunks.push(raw);
    if (pad) binChunks.push(Buffer.alloc(pad));
    byteLength += raw.length + pad;
    return { byteOffset: offset, byteLength: raw.length };
  }

  const bufferViews = [];
  const accessors = [];
  const meshes = [];
  const nodes = [];
  const matIndexByName = new Map(materials.map((m, i) => [m.name, i]));

  for (const part of parts) {
    const prims = [];
    for (const seg of part.segments) {
      if (seg.positions.length === 0 || seg.indices.length === 0) continue;
      let minX = Infinity, minY = Infinity, minZ = Infinity;
      let maxX = -Infinity, maxY = -Infinity, maxZ = -Infinity;
      for (let i = 0; i < seg.positions.length; i += 3) {
        const x = seg.positions[i], y = seg.positions[i + 1], z = seg.positions[i + 2];
        if (x < minX) minX = x; if (x > maxX) maxX = x;
        if (y < minY) minY = y; if (y > maxY) maxY = y;
        if (z < minZ) minZ = z; if (z > maxZ) maxZ = z;
      }
      const bvPos = pushBuf(seg.positions);
      const posBvIdx = bufferViews.length;
      bufferViews.push({ buffer: 0, ...bvPos, target: 34962 });
      const posAccIdx = accessors.length;
      accessors.push({
        bufferView: posBvIdx,
        componentType: 5126,
        count: seg.positions.length / 3,
        type: "VEC3",
        min: [minX, minY, minZ],
        max: [maxX, maxY, maxZ],
      });

      const bvNrm = pushBuf(seg.normals);
      const nrmBvIdx = bufferViews.length;
      bufferViews.push({ buffer: 0, ...bvNrm, target: 34962 });
      const nrmAccIdx = accessors.length;
      accessors.push({
        bufferView: nrmBvIdx,
        componentType: 5126,
        count: seg.normals.length / 3,
        type: "VEC3",
      });

      const bvIdx = pushBuf(seg.indices);
      const idxBvIdx = bufferViews.length;
      bufferViews.push({ buffer: 0, ...bvIdx, target: 34963 });
      const idxAccIdx = accessors.length;
      accessors.push({
        bufferView: idxBvIdx,
        componentType: 5125,
        count: seg.indices.length,
        type: "SCALAR",
      });

      prims.push({
        attributes: { POSITION: posAccIdx, NORMAL: nrmAccIdx },
        indices: idxAccIdx,
        material: matIndexByName.get(seg.material) ?? 0,
      });
    }
    const meshIdx = meshes.length;
    meshes.push({ name: part.name, primitives: prims });
    nodes.push({ name: part.name, mesh: meshIdx });
  }

  const gltf = {
    asset: { version: "2.0", generator: "flat-six/build_991_shared_from_981.mjs" },
    scene: 0,
    scenes: [{ name: "Scene", nodes: nodes.map((_, i) => i) }],
    nodes,
    meshes,
    materials: materials.map((m) => ({
      name: m.name,
      doubleSided: m.doubleSided ?? true,
      pbrMetallicRoughness: {
        baseColorFactor: m.color,
        metallicFactor: m.metallic,
        roughnessFactor: m.roughness,
      },
    })),
    buffers: [{ byteLength }],
    bufferViews,
    accessors,
  };

  const jsonBuf = Buffer.from(JSON.stringify(gltf), "utf8");
  const jsonPad = (4 - (jsonBuf.length % 4)) % 4;
  const jsonChunk = jsonPad ? Buffer.concat([jsonBuf, Buffer.alloc(jsonPad, 0x20)]) : jsonBuf;
  const binChunk = Buffer.concat(binChunks);

  const totalLength = 12 + 8 + jsonChunk.length + 8 + binChunk.length;
  const header = Buffer.alloc(12);
  header.write("glTF", 0, "ascii");
  header.writeUInt32LE(2, 4);
  header.writeUInt32LE(totalLength, 8);

  const jsonHead = Buffer.alloc(8);
  jsonHead.writeUInt32LE(jsonChunk.length, 0);
  jsonHead.write("JSON", 4, "ascii");

  const binHead = Buffer.alloc(8);
  binHead.writeUInt32LE(binChunk.length, 0);
  binHead.write("BIN\0", 4, "ascii");

  const glb = Buffer.concat([header, jsonHead, jsonChunk, binHead, binChunk]);
  fs.writeFileSync(outPath, glb);

  // Report stats
  const overall = new THREE.Box3();
  let totalTris = 0;
  for (const acc of accessors) {
    if (acc.min && acc.max) {
      overall.expandByPoint(new THREE.Vector3(...acc.min));
      overall.expandByPoint(new THREE.Vector3(...acc.max));
    }
    if (acc.type === "SCALAR") totalTris += acc.count / 3;
  }
  console.log(
    `Wrote ${path.relative(root, outPath)} (${(glb.length / 1024).toFixed(1)} KB, ${parts.length} parts, ${totalTris} tris) ` +
    `bbox X[${overall.min.x.toFixed(3)},${overall.max.x.toFixed(3)}] Y[${overall.min.y.toFixed(3)},${overall.max.y.toFixed(3)}] Z[${overall.min.z.toFixed(3)},${overall.max.z.toFixed(3)}]`,
  );
}

// ─── BR/970 Black & Platinum Grey Two-Tone PBR Palette ────────────────────────
function hexToLinearRgba(hex) {
  const c = new THREE.Color(hex);
  return [c.r, c.g, c.b, 1];
}
const MATERIALS = [
  { name: "BR970_BlackLeather", color: hexToLinearRgba("#1D1F23"), metallic: 0.02, roughness: 0.62 },
  { name: "BR970_PlatinumGrey", color: hexToLinearRgba("#8A8E94"), metallic: 0.02, roughness: 0.64 },
  { name: "Trim_GalvanoSilver", color: hexToLinearRgba("#B8BCC2"), metallic: 0.78, roughness: 0.28 },
  { name: "Trim_BurmesterAlu", color: hexToLinearRgba("#D2D6DC"), metallic: 0.86, roughness: 0.24 },
  { name: "Plastic_SatinBlack", color: hexToLinearRgba("#17181B"), metallic: 0.05, roughness: 0.56 },
  { name: "Screen_PCMGlass", color: hexToLinearRgba("#0D1218"), metallic: 0.15, roughness: 0.18 },
  { name: "Mirror_Glass", color: hexToLinearRgba("#B5C4CC"), metallic: 0.65, roughness: 0.12 },
  { name: "Hardware_Steel", color: hexToLinearRgba("#7B7F86"), metallic: 0.85, roughness: 0.34 },
  { name: "Reflector_Red", color: hexToLinearRgba("#B8141C"), metallic: 0.12, roughness: 0.26 },
  { name: "Frunk_DarkTrim", color: hexToLinearRgba("#222428"), metallic: 0.04, roughness: 0.72 },
];

// ─── Load source 981 GLB assets ───────────────────────────────────────────────
console.log("Loading 981 source GLB assets...");
const boxster = readGlbFile(path.join(root, ".local", "garage-models", "boxster-primary.glb"));
const shiftPdk = readGlbFile(path.join(root, "apps", "desktop", "src", "assets", "shift-981-pdk.glb"));
const doorHw = readGlbFile(path.join(root, "apps", "desktop", "src", "assets", "door-981-left.glb"));
const frunk807 = readGlbFile(path.join(root, ".local", "petka-models", "807-000.glb"));

const cabinShiftMat = new THREE.Matrix4().makeTranslation(CABIN_OFFSET.x, CABIN_OFFSET.y, CABIN_OFFSET.z);
const frunkShiftMat = new THREE.Matrix4().makeTranslation(FRUNK_OFFSET.x, FRUNK_OFFSET.y, FRUNK_OFFSET.z);

function collectFrom(src, names, extraMat = cabinShiftMat, mirrorX = false) {
  const chunks = [];
  for (const nm of names) {
    const entries = src.meshesByName.get(nm);
    if (!entries) continue;
    for (const e of entries) {
      const m = extraMat.clone().multiply(e.world);
      chunks.push(transformPrimitives(e.prims, m, mirrorX));
    }
  }
  return chunks.length ? mergeChunks(chunks) : null;
}

function makePart(name, segSpecs) {
  const segments = [];
  for (const s of segSpecs) {
    if (!s.chunk) continue;
    segments.push({ material: s.material, ...s.chunk });
  }
  if (!segments.length) throw new Error(`No geometry extracted for ${name}`);
  return { name, segments };
}

// Helpers for 981 mesh prefix strings
const C = "Cabin__console__centerConsole__interior_";
const CP = (id) => `${C}009__01__part_${String(id).padStart(3, "0")}`;
const D = "Cabin__dashboard__dashboard__interior_";
const S = (id) => `Cabin__dashboard__Source__hq_body_116_T__part_${id}`;
const spanIds = (spans) => {
  const out = [];
  for (const sp of spans) {
    const [a, b] = typeof sp === "number" ? [sp, sp] : sp;
    for (let i = a; i <= b; i++) out.push(CP(i));
  }
  return out;
};

// ═════════════════════════════════════════════════════════════════════════════
// 1. shared-console-991.glb (10 verified 981 <-> 991.1 shared parts)
// ═════════════════════════════════════════════════════════════════════════════
const pcmHeadNames = spanIds([
  8, 15, 17, 20, [22, 23], 25, [27, 28], 93, [98, 99], [126, 127], 129, 132, 141, [147, 157],
  170, [174, 178], [180, 182], [184, 216], [224, 228], [230, 262], [264, 266], [268, 272], 276,
  [289, 299], 304, 313, [316, 318], 342, 345, 350, [410, 411], 413, [415, 416], 419, 422, 429, [431, 432],
]);
const pcmKnobNames = [
  ...spanIds([[30, 49], [51, 54], [59, 64], [67, 72], [74, 79], [82, 92], [94, 97], [100, 107], [109, 114], [116, 125], [130, 131], [133, 140], [142, 145]]),
  ...spanIds([[300, 303], [305, 312], [314, 315], [319, 334], [336, 341], [343, 344], [346, 349], [351, 361], [364, 371], [373, 376], [379, 388], [390, 409]]),
];
const climateNames = [
  `${C}006__01`, `${C}010__01`, `${C}061__01`,
  "Cabin__dashboard__Source__hq_body_119_T__part_002",
  ...["015", "030", "031", "032", "042", "085"].map(S),
  ...spanIds([
    [5, 6], [9, 14], 16, [18, 19], 21, 24, 26, 29, 50, [55, 58], [65, 66], 73, [80, 81],
    [158, 159], 165, 168, [222, 223], 279, 281, [287, 288], [362, 363], 372, [377, 378],
    389, 412, 414, [417, 418], [420, 421], [423, 428], [433, 434],
  ]),
];
const switchStripNames = [
  CP(220), `${C}086__01`,
  "Cabin__console__centerConsole__hazardLockButtons__assembly",
  ...[280, 274, 164, 163, 172, 179, 277, 183, 278, 282, 263, 284, 166, 283, 160, 273, 169, 275, 171, 267, 286, 146, 115, 128, 335, 108, 173, 167, 162, 285, 161].map(CP),
  ...["123", "124", "125", "126", "127"].map(S),
];

// Smoker package (PR 583) ashtray + lighter built cleanly at console-ashtray-981.ts pose (0, 0.406, 0) + CABIN_OFFSET
const ashY = 0.406 + CABIN_OFFSET.y;
const ashZ = 0.0 + CABIN_OFFSET.z;
const ashTilt = -Math.atan(0.317);
const smokerBodyChunk = mergeChunks([
  boxMeshChunk(0.072, 0.028, 0.078, 0, ashY - 0.012, ashZ, ashTilt),
  boxMeshChunk(0.064, 0.004, 0.068, 0, ashY + 0.002, ashZ, ashTilt),
]);
const smokerChromeChunk = mergeChunks([
  boxMeshChunk(0.068, 0.003, 0.006, 0, ashY + 0.006, ashZ + 0.032, ashTilt),
  cylMeshChunk(0.011, 0.011, 0.014, 0.012, ashY + 0.004, ashZ + 0.008, ashTilt),
]);

const consoleParts = [
  makePart("Shared991__pdk_shifter", [
    { material: "BR970_BlackLeather", chunk: collectFrom(shiftPdk, ["Shift981__grip"]) },
    { material: "Trim_GalvanoSilver", chunk: collectFrom(shiftPdk, ["Shift981__stem", "Shift981__sleeve", "Shift981__bezel", "Shift981__slide", "Shift981__position"]) },
    { material: "Plastic_SatinBlack", chunk: collectFrom(shiftPdk, ["Shift981__side", "Shift981__release", "Shift981__gate", "Shift981__well"]) },
  ]),
  makePart("Shared991__pcm31_headunit", [
    { material: "Screen_PCMGlass", chunk: collectFrom(boxster, [`${C}091__01`]) },
    { material: "Plastic_SatinBlack", chunk: collectFrom(boxster, pcmHeadNames) },
    { material: "Trim_GalvanoSilver", chunk: collectFrom(boxster, pcmKnobNames) },
  ]),
  makePart("Shared991__climate_panel", [
    { material: "Plastic_SatinBlack", chunk: collectFrom(boxster, climateNames) },
  ]),
  makePart("Shared991__console_switches", [
    { material: "Plastic_SatinBlack", chunk: collectFrom(boxster, switchStripNames) },
  ]),
  makePart("Shared991__console_body_armrest", [
    { material: "Trim_GalvanoSilver", chunk: collectFrom(boxster, [`${C}041__01`]) },
    { material: "BR970_BlackLeather", chunk: collectFrom(boxster, [`${C}046__01`, CP(7), CP(430), `${D}011__01`, `${D}064__corrected__part_010`, `${D}064__corrected__part_011`, S("079"), S("113"), S("131"), `${D}086__01__part_015`]) },
    { material: "BR970_PlatinumGrey", chunk: collectFrom(boxster, [`${C}079__01`, S("018"), S("036"), CP(3), CP(4), CP(435), CP(436)]) },
  ]),
  makePart("Shared991__smoker_ashtray", [
    { material: "Plastic_SatinBlack", chunk: smokerBodyChunk },
    { material: "Trim_GalvanoSilver", chunk: smokerChromeChunk },
  ]),
  makePart("Shared991__dash_trim_cupholder", [
    {
      material: "Trim_GalvanoSilver",
      chunk: collectFrom(boxster, [
        `${D}041__01__分块01`, `${D}041__01__分块02`, `${D}041__01__分块03_04_05`, `${D}041__01__分块06`,
        `${D}064__corrected__part_002`, `${D}083__01__part_001`, `${D}083__01__part_020`,
      ]),
    },
  ]),
  makePart("Shared991__dash_lower_glovebox", [
    {
      material: "BR970_PlatinumGrey",
      chunk: collectFrom(boxster, [
        `${D}079__part_01`, `${D}079__part_02`, `${D}057__01`,
        `${D}079__part_05`, `${D}079__part_06`, `${D}056__01`, S("057"), `${D}092__01__part_003`,
        "Cabin__door-trim__leftDoorTrim__interior_064__corrected__part_004",
        "Cabin__door-trim__rightDoorTrim__interior_064__corrected__part_004",
        "Cabin__door-trim__leftDoorTrim__interior_079__01",
        "Cabin__door-trim__rightDoorTrim__interior_079__01",
      ]),
    },
    {
      material: "Plastic_SatinBlack",
      chunk: collectFrom(boxster, [
        `${D}055__01`, `${D}064__corrected__part_008`, `${D}064__corrected__part_009`,
        `${D}064__corrected__part_016`, `${D}064__corrected__part_017`,
        `${D}092__01__part_006`, `${D}092__01__part_009`, `${D}062__01`,
      ]),
    },
  ]),
  makePart("Shared991__driver_controls_column", [
    {
      material: "Plastic_SatinBlack",
      chunk: collectFrom(boxster, [
        "Cabin__dashboard__steeringWheel__interior_063__01",
        "Cabin__dashboard__steeringWheel__interior_006__01",
        `${D}064__corrected__part_014`, `${D}008__01`, S("009"), S("093"), S("095"), S("100"), S("101"),
        // Stalks (left/right/display)
        S("006"), S("001"), S("003"), S("060"), S("075"), S("076"), S("078"), S("087"), S("088"), S("114"), S("115"), S("116"),
        "Cabin__dashboard__steeringWheel__interior_085__01",
        "Cabin__dashboard__steeringColumnStalkBase__left__source115",
        "Cabin__dashboard__steeringColumnStalkBase__rightUpper__source115",
        "Cabin__dashboard__steeringColumnStalkBase__rightLower__source115",
        // Headlight switch, ignition switch, EPB switch
        `${D}092__01__part_004`, `${D}092_096_097_104__assembly`, `${D}098__01`, `${D}101__01`,
        `${D}105__01`, `${D}106__01`, `${D}107__01`, `${D}006__01`, `${D}086__01__part_004`, `${D}083__01__part_002`,
      ]),
    },
  ]),
  makePart("Shared991__pedals_pdk", [
    {
      material: "Plastic_SatinBlack",
      chunk: collectFrom(boxster, [
        "Cabin__dashboard__cabinFloor__interior_092__01", S("041"), S("058"),
        "Cabin__dashboard__pedalAssembly__interior_077__01",
        "Cabin__dashboard__pedalAssembly__interior_078__01",
        S("029"),
      ]),
    },
  ]),
  makePart("Shared991__interior_mirror", [
    {
      material: "Plastic_SatinBlack",
      chunk: collectFrom(boxster, [
        S("016"), S("064"), S("062"), S("077"), S("105"), S("052"), S("022"), S("081"), S("082"),
        "Cabin__dashboard__Source__hq_body_119_T__part_003",
      ]),
    },
    { material: "Mirror_Glass", chunk: collectFrom(boxster, ["Cabin__dashboard__Source__hq_body_284"]) },
  ]),
];
writeGlb(path.join(outDir, "shared-console-991.glb"), consoleParts, MATERIALS);

// ═════════════════════════════════════════════════════════════════════════════
// 2. shared-doors-991.glb (5 verified 981 <-> 991.1 shared door assemblies)
// ═════════════════════════════════════════════════════════════════════════════
const LD = "Cabin__door-trim__leftDoorTrim__";
const RD = "Cabin__door-trim__rightDoorTrim__";

const leftDoorUpperNames = [
  `${LD}interior_065__01`, `${LD}interior_009__01__part_004`, `${LD}interior_009__01__part_029`,
  S("045"), S("061"),
];
const leftDoorLowerNames = [
  `${LD}interior_013__01`, `${LD}interior_043__01`, `${LD}interior_044__01`, `${LD}interior_054__01`,
  `${LD}interior_092__01__part_009`, `${LD}hq_body_116_T__from_part_004__mirrored`,
  `${LD}interior_064__corrected__part_002`, `${LD}interior_064__corrected__part_003`,
  `${LD}interior_064__corrected__part_005`, `${LD}interior_064__corrected__part_006`,
  `${LD}interior_064__corrected__part_009`, `${LD}interior_064__corrected__part_010`,
  `${LD}interior_064__corrected__part_011`, `${LD}interior_009__01__part_019`,
  `${LD}interior_009__01__part_031`, `${LD}interior_009__01__part_032`,
];
const leftDoorSwitchesNames = [
  `${LD}mainPanel__assembly`, `${LD}interior_039__01`, `${LD}interior_086__01__part_008`,
  ...[5, 7, 15, 24, 25, 27, 28, 34, 35].map((n) => `${LD}interior_009__01__part_${String(n).padStart(3, "0")}`),
  ...["047", "055", "063", "099", "102", "121", "122"].map(S),
];
const leftDoorReflectorNames = [
  "Cabin__liner__981__courtesyLamp__L", `${LD}interior_048__01`, `${LD}interior_090__01`,
  `${LD}interior_164__01`, `${LD}interior_064__corrected__part_007`,
];

const rightDoorUpperNames = [
  `${RD}interior_065__01`, S("025"), S("046"), S("059"),
];
const rightDoorLowerNames = [
  `${RD}interior_013__01`, `${RD}interior_043__01`, `${RD}interior_044__01`, `${RD}interior_054__01`,
  `${RD}interior_092__01`, `${RD}interior_009__from_left_part_019__mirrored`, S("004"),
  `${RD}interior_064__corrected__part_002`, `${RD}interior_064__corrected__part_003`,
  `${RD}interior_064__corrected__part_005`, `${RD}interior_064__corrected__part_006`,
  `${RD}interior_064__corrected__part_008`, `${RD}interior_064__corrected__part_009`,
  `${RD}interior_064__corrected__part_010`,
];
const rightDoorSwitchesNames = [
  `${RD}hq_body_115__passengerButtons__assembly`,
];
const rightDoorReflectorNames = [
  "Cabin__liner__981__courtesyLamp__R", `${RD}interior_048__01`, `${RD}interior_090__01`,
  `${RD}interior_164__01`, `${RD}interior_064__corrected__part_007`,
];

const hwSharedDoorMeshes = [
  "Door981__upper", "Door981__upper_bearing", "Door981__upper_swing",
  "Door981__lower", "Door981__lower_bearing", "Door981__lower_swing",
  "Door981__check", "Door981__check_dark", "Door981__check_swing", "Door981__check_rubber", "Door981__check_arm",
  "Door981__striker", "Door981__striker_bearing",
  "Door981__lock", "Door981__lock_swing", "Door981__lock_rubber",
];

const doorParts = [
  makePart("Shared991__door_panel_left", [
    { material: "BR970_BlackLeather", chunk: collectFrom(boxster, leftDoorUpperNames) },
    { material: "BR970_PlatinumGrey", chunk: collectFrom(boxster, leftDoorLowerNames) },
    { material: "Trim_GalvanoSilver", chunk: mergeChunks([collectFrom(boxster, [`${LD}interior_041__01`]), collectFrom(doorHw, ["Door981__lever"])].filter(Boolean)) },
    { material: "Trim_BurmesterAlu", chunk: collectFrom(doorHw, ["Door981__burmester", "Door981__frame"]) },
    { material: "Plastic_SatinBlack", chunk: collectFrom(doorHw, ["Door981__airbag", "Door981__releaseCap"]) },
    { material: "Reflector_Red", chunk: collectFrom(boxster, leftDoorReflectorNames) },
  ]),
  makePart("Shared991__door_switches_left", [
    { material: "Plastic_SatinBlack", chunk: collectFrom(boxster, leftDoorSwitchesNames) },
  ]),
  makePart("Shared991__door_panel_right", [
    { material: "BR970_BlackLeather", chunk: collectFrom(boxster, rightDoorUpperNames) },
    { material: "BR970_PlatinumGrey", chunk: collectFrom(boxster, rightDoorLowerNames) },
    { material: "Trim_GalvanoSilver", chunk: mergeChunks([collectFrom(boxster, [`${RD}interior_041__01`]), collectFrom(doorHw, ["Door981__lever"], cabinShiftMat, true)].filter(Boolean)) },
    { material: "Trim_BurmesterAlu", chunk: collectFrom(doorHw, ["Door981__burmester", "Door981__frame"], cabinShiftMat, true) },
    { material: "Plastic_SatinBlack", chunk: collectFrom(doorHw, ["Door981__airbag", "Door981__releaseCap"], cabinShiftMat, true) },
    { material: "Reflector_Red", chunk: collectFrom(boxster, rightDoorReflectorNames) },
  ]),
  makePart("Shared991__door_switches_right", [
    { material: "Plastic_SatinBlack", chunk: collectFrom(boxster, rightDoorSwitchesNames) },
  ]),
  makePart("Shared991__door_hinges_hardware", [
    {
      material: "Hardware_Steel",
      chunk: mergeChunks([
        collectFrom(doorHw, hwSharedDoorMeshes, cabinShiftMat, false),
        collectFrom(doorHw, hwSharedDoorMeshes, cabinShiftMat, true),
      ].filter(Boolean)),
    },
  ]),
];
writeGlb(path.join(outDir, "shared-doors-991.glb"), doorParts, MATERIALS);

// ═════════════════════════════════════════════════════════════════════════════
// 3. shared-seats-991.glb (3 verified 981 <-> 991.1 shared seat assemblies)
// ═════════════════════════════════════════════════════════════════════════════
const seatParts = [
  makePart("Shared991__front_seat_left", [
    {
      material: "BR970_PlatinumGrey",
      chunk: collectFrom(boxster, [
        "Cabin__seats__leftSeat__assembly",
        "Cabin__seats__leftSeat__base__assembly",
        "Cabin__seats__leftSeat__interior_013__01",
      ]),
    },
    {
      material: "Plastic_SatinBlack",
      chunk: collectFrom(boxster, [
        "Cabin__seats__leftSeat__interior_062__01",
        "Cabin__seats__leftSeat__interior_080__01",
        "Cabin__seats__leftSeat__interior_083__01",
      ]),
    },
  ]),
  makePart("Shared991__front_seat_right", [
    {
      material: "BR970_PlatinumGrey",
      chunk: collectFrom(boxster, [
        "Cabin__seats__rightSeat__assembly",
        "Cabin__seats__rightSeat__base__assembly",
        "Cabin__seats__rightSeat__interior_013__01",
      ]),
    },
    {
      material: "Plastic_SatinBlack",
      chunk: collectFrom(boxster, [
        "Cabin__seats__rightSeat__interior_062__01",
        "Cabin__seats__rightSeat__interior_080__01",
        "Cabin__seats__rightSeat__interior_083__01",
      ]),
    },
  ]),
  makePart("Shared991__seatbelt_buckles_front", [
    {
      material: "Plastic_SatinBlack",
      chunk: collectFrom(boxster, [
        "Cabin__seats__leftSeat__interior_009__01",
        "Cabin__seats__leftSeat__interior_082__01",
        "Cabin__seats__rightSeat__interior_009__01",
        "Cabin__seats__rightSeat__interior_009__01__mirrored_from_left",
        "Cabin__seats__rightSeat__interior_082__01",
        `${C}009__01__part_437`, `${C}009__01__part_438`,
      ]),
    },
  ]),
];
writeGlb(path.join(outDir, "shared-seats-991.glb"), seatParts, MATERIALS);

// ═════════════════════════════════════════════════════════════════════════════
// 4. shared-frunk-trim-991.glb (7 verified 991.* shared covers from 807-000.glb)
//    Explicitly excludes tripo_part_0 (981.551.045) & tripo_part_3 (981.551.051)
// ═════════════════════════════════════════════════════════════════════════════
const tf807 = JSON.parse(
  fs.readFileSync(path.join(root, "data", "seed", "xray", "transforms.template.json"), "utf8"),
).layers["pm-807-000"];
const ms807 = JSON.parse(
  fs.readFileSync(path.join(root, "data", "seed", "xray", "mesh-state.template.json"), "utf8"),
).layers["pm-807-000"].meshes;

const wrap807 = new THREE.Matrix4().compose(
  new THREE.Vector3(...tf807.position),
  new THREE.Quaternion().setFromEuler(new THREE.Euler(...tf807.rotationEuler, "XYZ")),
  new THREE.Vector3(...tf807.scale),
);

function collectFrunk807(tripoNames) {
  const chunks = [];
  for (const nm of tripoNames) {
    const entries = frunk807.meshesByName.get(nm);
    if (!entries) continue;
    for (const e of entries) {
      const o = new THREE.Object3D();
      if (e.node.translation) o.position.fromArray(e.node.translation);
      if (e.node.rotation) o.quaternion.fromArray(e.node.rotation);
      if (e.node.scale) o.scale.fromArray(e.node.scale);
      const ov = ms807[nm]?.transform;
      if (ov) {
        o.position.x += ov.position[0]; o.position.y += ov.position[1]; o.position.z += ov.position[2];
        o.rotation.x += ov.rotationEuler[0]; o.rotation.y += ov.rotationEuler[1]; o.rotation.z += ov.rotationEuler[2];
        o.scale.x *= ov.scale[0]; o.scale.y *= ov.scale[1]; o.scale.z *= ov.scale[2];
      }
      o.updateMatrix();
      const total = frunkShiftMat.clone().multiply(wrap807).multiply(o.matrix);
      chunks.push(transformPrimitives(e.prims, total, false));
    }
  }
  return chunks.length ? mergeChunks(chunks) : null;
}

const frunkParts = [
  makePart("Shared991__frunk_upper_cover", [
    { material: "Frunk_DarkTrim", chunk: collectFrunk807(["tripo_part_1"]) },
  ]),
  makePart("Shared991__cowl_plenum_cover", [
    { material: "Frunk_DarkTrim", chunk: collectFrunk807(["tripo_part_2"]) },
  ]),
  makePart("Shared991__frunk_fender_cover_left", [
    { material: "Frunk_DarkTrim", chunk: collectFrunk807(["tripo_part_6"]) },
  ]),
  makePart("Shared991__frunk_fender_cover_right", [
    { material: "Frunk_DarkTrim", chunk: collectFrunk807(["tripo_part_5"]) },
  ]),
  makePart("Shared991__compressor_cover_bracket", [
    { material: "Frunk_DarkTrim", chunk: collectFrunk807(["tripo_part_4", "tripo_part_8"]) },
  ]),
  makePart("Shared991__sealant_cover", [
    { material: "Frunk_DarkTrim", chunk: collectFrunk807(["tripo_part_7"]) },
  ]),
  makePart("Shared991__frunk_lock_trim", [
    { material: "Frunk_DarkTrim", chunk: collectFrunk807(["tripo_part_9"]) },
  ]),
];
writeGlb(path.join(outDir, "shared-frunk-trim-991.glb"), frunkParts, MATERIALS);
console.log("Done! All 4 shared 981 <-> 991.1 3D interior GLBs generated.");
