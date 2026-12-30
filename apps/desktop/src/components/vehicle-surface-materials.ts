import * as THREE from "three";
import type { BodyPaintPbr } from "@porsche981/domain";

// Visual approximations of woven hood fabric and basecoat/clearcoat paint.
// Porsche documents the colour families and layered paint, not measured BRDFs.
export const SOFT_TOP_PBR = { metalness: 0, roughness: 0.92 };
type Surface = "fabric" | "paint";
type SurfaceMaps = {
  weaveNormal: THREE.DataTexture;
  weaveRoughness: THREE.DataTexture;
  flakeNormal: THREE.DataTexture;
  flakeRoughness: THREE.DataTexture;
};
const mapsByViewer = new WeakMap<object, SurfaceMaps>();

function surfaceMaps(owner: object): SurfaceMaps {
  const existing = mapsByViewer.get(owner);
  if (existing) return existing;
  const size = 128;
  const weave = new Float32Array(size * size);
  const tau = Math.PI * 2;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const u = x / 8, v = y / 8;
      const warp = Math.pow(0.5 + 0.5 * Math.cos(tau * u), 2);
      const weft = Math.pow(0.5 + 0.5 * Math.cos(tau * v), 2);
      weave[y * size + x] = (Math.floor(u) + Math.floor(v)) % 2
        ? warp * 0.7 + weft * 0.3 : weft * 0.7 + warp * 0.3;
    }
  }
  function texture(name: string, repeat: number,
    pixel: (x: number, y: number) => [number, number, number]) {
    const data = new Uint8Array(size * size * 4);
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        const offset = (y * size + x) * 4;
        const rgb = pixel(x, y);
        data.set(rgb.map(n => Math.round(THREE.MathUtils.clamp(n, 0, 1) * 255)), offset);
        data[offset + 3] = 255;
      }
    }
    const map = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
    map.name = name;
    map.wrapS = map.wrapT = THREE.RepeatWrapping;
    map.repeat.set(repeat, repeat);
    map.magFilter = THREE.LinearFilter;
    map.minFilter = THREE.LinearMipmapLinearFilter;
    map.generateMipmaps = true;
    map.anisotropy = 8;
    map.needsUpdate = true;
    return map;
  }
  const height = (x: number, y: number) => weave[((y + size) % size) * size + (x + size) % size]!;
  const noise = (x: number, y: number) => {
    const hash = Math.imul(x + 1, 374761393) ^ Math.imul(y + 1, 668265263);
    return ((Math.imul(hash ^ (hash >>> 13), 1274126177) >>> 0) / 4294967295);
  };
  const maps: SurfaceMaps = {
    weaveNormal: texture("garage-fabric-weave-normal", 64, (x, y) => {
      const n = new THREE.Vector3(height(x - 1, y) - height(x + 1, y),
        height(x, y - 1) - height(x, y + 1), 1).normalize();
      return [n.x * 0.5 + 0.5, n.y * 0.5 + 0.5, n.z * 0.5 + 0.5];
    }),
    weaveRoughness: texture("garage-fabric-weave-roughness", 64, (x, y) => {
      const r = 0.9 + height(x, y) * 0.1;
      return [r, r, r];
    }),
    flakeNormal: texture("garage-paint-flake-normal", 96, (x, y) => {
      const n = new THREE.Vector3(noise(x, y) - 0.5, noise(y + 37, x + 19) - 0.5, 1).normalize();
      return [n.x * 0.5 + 0.5, n.y * 0.5 + 0.5, n.z * 0.5 + 0.5];
    }),
    flakeRoughness: texture("garage-paint-flake-roughness", 96, (x, y) => {
      const r = 0.75 + noise(x, y) * 0.25;
      return [r, r, r];
    }),
  };
  mapsByViewer.set(owner, maps);
  return maps;
}

export type CalibratedPaint3d = {
  colorHex: string;
  metalness: number;
  roughness: number;
  clearcoat: number;
  clearcoatRoughness: number;
  envMapIntensity: number;
  flakeNormalScale: number;
  useFlakes: boolean;
};

/**
 * Calibrate Porsche brochure paint hex + finish bucket for Three.js PMREM studio lighting
 * & ACES Filmic tone mapping so solid enamels, pearl whites, bright silvers, deep metallic
 * blues/greens/browns, and jet blacks match real 991.1 / 981 showroom photos.
 */
export function calibrateBodyPaintFor3d(
  hex: string | null | undefined,
  pbr: BodyPaintPbr,
): CalibratedPaint3d {
  const key = (hex || "").trim().toUpperCase();
  const isMetallic = pbr.metalness > 0.3;

  // Per-paint photorealistic overrides (sRGB albedo + automotive clearcoat/basecoat optics)
  const overrides: Record<string, Partial<CalibratedPaint3d>> = {
    // Solid & non-metallic special enamels (deep liquid wet clearcoat, zero flake; tuned for ACES Filmic)
    "#1A1A1C": { colorHex: "#070709", metalness: 0.0, roughness: 0.15, clearcoatRoughness: 0.030, envMapIntensity: 0.78, useFlakes: false },
    "#F5F5F2": { colorHex: "#EAEAE6", metalness: 0.0, roughness: 0.20, clearcoatRoughness: 0.038, envMapIntensity: 0.86, useFlakes: false },
    "#A01818": { colorHex: "#A60E0C", metalness: 0.0, roughness: 0.15, clearcoatRoughness: 0.032, envMapIntensity: 0.84, useFlakes: false },
    "#F0D010": { colorHex: "#CCA400", metalness: 0.0, roughness: 0.17, clearcoatRoughness: 0.034, envMapIntensity: 0.78, useFlakes: false },
    "#8A1018": { colorHex: "#7A0A12", metalness: 0.0, roughness: 0.15, clearcoatRoughness: 0.032, envMapIntensity: 0.86, useFlakes: false },
    "#7E1622": { colorHex: "#6A101D", metalness: 0.0, roughness: 0.15, clearcoatRoughness: 0.032, envMapIntensity: 0.86, useFlakes: false },
    "#D64218": { colorHex: "#C2340C", metalness: 0.0, roughness: 0.16, clearcoatRoughness: 0.034, envMapIntensity: 0.80, useFlakes: false },
    "#0093B2": { colorHex: "#007C9C", metalness: 0.0, roughness: 0.16, clearcoatRoughness: 0.034, envMapIntensity: 0.80, useFlakes: false },

    // Pearl / Mica White Metallic (Carrara White Metallic S9R — pearl sheen, NOT grey chrome!)
    "#E8E8E4": { colorHex: "#EAEAE6", metalness: 0.22, roughness: 0.22, clearcoatRoughness: 0.036, envMapIntensity: 0.92, flakeNormalScale: 0.028, useFlakes: true },

    // Bright Aluminum Silvers (Rhodium M7U, Platinum M7T/1H, GT Silver M7Z)
    "#C8CCD2": { colorHex: "#C7CCD3", metalness: 0.72, roughness: 0.23, clearcoatRoughness: 0.040, envMapIntensity: 1.04, flakeNormalScale: 0.038, useFlakes: true },
    "#B5B9BE": { colorHex: "#B6B9BC", metalness: 0.72, roughness: 0.24, clearcoatRoughness: 0.040, envMapIntensity: 1.04, flakeNormalScale: 0.038, useFlakes: true },
    "#A8ACB0": { colorHex: "#A4A8AD", metalness: 0.72, roughness: 0.24, clearcoatRoughness: 0.040, envMapIntensity: 1.04, flakeNormalScale: 0.040, useFlakes: true },

    // Metallic Blacks (Jet Black C9X, Basalt Black C9Z — obsidian depth without milky washout)
    "#0E0E10": { colorHex: "#0C0D10", metalness: 0.42, roughness: 0.22, clearcoatRoughness: 0.032, envMapIntensity: 1.08, flakeNormalScale: 0.035, useFlakes: true },
    "#121316": { colorHex: "#121418", metalness: 0.45, roughness: 0.23, clearcoatRoughness: 0.034, envMapIntensity: 1.06, flakeNormalScale: 0.038, useFlakes: true },

    // Metallic Greys, Browns & Golds (warm Agate vs cool Meteor, rich Mahogany/Anthracite/Cognac/Lime Gold)
    "#5A5E64": { colorHex: "#545355", metalness: 0.58, roughness: 0.25, clearcoatRoughness: 0.040, envMapIntensity: 1.02, flakeNormalScale: 0.042, useFlakes: true },
    "#4E5258": { colorHex: "#474E57", metalness: 0.60, roughness: 0.25, clearcoatRoughness: 0.040, envMapIntensity: 1.02, flakeNormalScale: 0.042, useFlakes: true },
    "#3A2A22": { colorHex: "#392921", metalness: 0.52, roughness: 0.25, clearcoatRoughness: 0.038, envMapIntensity: 1.02, flakeNormalScale: 0.042, useFlakes: true },
    "#4A2820": { colorHex: "#4B261C", metalness: 0.52, roughness: 0.25, clearcoatRoughness: 0.038, envMapIntensity: 1.02, flakeNormalScale: 0.042, useFlakes: true },
    "#7A4A2E": { colorHex: "#844D28", metalness: 0.56, roughness: 0.25, clearcoatRoughness: 0.038, envMapIntensity: 1.02, flakeNormalScale: 0.042, useFlakes: true },
    "#8A8A4A": { colorHex: "#948F4C", metalness: 0.58, roughness: 0.26, clearcoatRoughness: 0.040, envMapIntensity: 1.02, flakeNormalScale: 0.042, useFlakes: true },

    // Metallic Blues & Racing Green (rich saturated basecoat + bright clearcoat highlights)
    "#1A2848": { colorHex: "#142446", metalness: 0.50, roughness: 0.24, clearcoatRoughness: 0.035, envMapIntensity: 1.04, flakeNormalScale: 0.040, useFlakes: true },
    "#16233A": { colorHex: "#121E36", metalness: 0.48, roughness: 0.24, clearcoatRoughness: 0.035, envMapIntensity: 1.04, flakeNormalScale: 0.040, useFlakes: true },
    "#1E4A7A": { colorHex: "#134E92", metalness: 0.55, roughness: 0.24, clearcoatRoughness: 0.038, envMapIntensity: 1.02, flakeNormalScale: 0.042, useFlakes: true },
    "#1E5C8A": { colorHex: "#155B90", metalness: 0.54, roughness: 0.24, clearcoatRoughness: 0.038, envMapIntensity: 1.02, flakeNormalScale: 0.042, useFlakes: true },
    "#163828": { colorHex: "#113925", metalness: 0.48, roughness: 0.25, clearcoatRoughness: 0.036, envMapIntensity: 1.02, flakeNormalScale: 0.040, useFlakes: true },
  };

  const base: CalibratedPaint3d = isMetallic
    ? {
        colorHex: key || "#B6B9BC",
        metalness: Math.min(0.72, Math.max(0.45, pbr.metalness)),
        roughness: 0.25,
        clearcoat: 1.0,
        clearcoatRoughness: 0.040,
        envMapIntensity: 1.02,
        flakeNormalScale: 0.042,
        useFlakes: true,
      }
    : {
        colorHex: key || "#ECECE8",
        metalness: 0.0,
        roughness: 0.17,
        clearcoat: 1.0,
        clearcoatRoughness: 0.035,
        envMapIntensity: 0.92,
        flakeNormalScale: 0,
        useFlakes: false,
      };

  return { ...base, ...(overrides[key] ?? {}) };
}

export function applyVehicleSurfaceMaterial(
  mesh: THREE.Mesh,
  surface: Surface,
  owner: object,
  pbr: BodyPaintPbr = SOFT_TOP_PBR,
  paintHex?: string | null,
) {
  const cal = surface === "paint" ? calibrateBodyPaintFor3d(paintHex, pbr) : null;
  const source = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
  const next = source.map(raw => {
    let mat = raw as THREE.MeshPhysicalMaterial;
    if (!mat.isMeshPhysicalMaterial || mat.userData.garageVehicleSurface !== surface) {
      const replacement = new THREE.MeshPhysicalMaterial();
      // MeshPhysicalMaterial.copy expects a physical source; the standard copy
      // preserves common render settings for both source types.
      THREE.MeshStandardMaterial.prototype.copy.call(replacement, raw);
      replacement.defines = { STANDARD: "", PHYSICAL: "" };
      replacement.userData.garageVehicleSurface = surface;
      mat = replacement;
      raw.dispose();
    }
    const fabric = surface === "fabric";
    const flakes = !fabric && Boolean(cal?.useFlakes);
    const maps = surfaceMaps(owner);
    const uv = Boolean(mesh.geometry.getAttribute("uv"));
    // Remove baked pigment/finish maps so a saved source colour cannot stain
    // the vehicle colour. Geometry, AO, opacity and mesh placement are retained.
    mat.map = mat.metalnessMap = mat.bumpMap = null;
    mat.clearcoatMap = mat.clearcoatRoughnessMap = mat.clearcoatNormalMap = null;
    mat.normalMap = uv ? (fabric ? maps.weaveNormal : flakes ? maps.flakeNormal : null) : null;
    mat.roughnessMap = uv ? (fabric ? maps.weaveRoughness : flakes ? maps.flakeRoughness : null) : null;
    mat.normalScale.setScalar(fabric ? 0.22 : (cal?.flakeNormalScale ?? 0.04));
    mat.metalness = fabric ? pbr.metalness : (cal?.metalness ?? pbr.metalness);
    mat.roughness = fabric ? pbr.roughness : (cal?.roughness ?? pbr.roughness);
    mat.clearcoat = fabric ? 0 : (cal?.clearcoat ?? 1);
    mat.clearcoatRoughness = fabric ? 0.09 : (cal?.clearcoatRoughness ?? 0.04);
    mat.sheen = fabric ? 0.25 : 0;
    mat.sheenColor.set(0x6b6b6b);
    mat.sheenRoughness = 0.95;
    mat.ior = 1.5;
    mat.specularIntensity = fabric ? 0.35 : 1;
    mat.envMapIntensity = fabric ? 0.5 : (cal?.envMapIntensity ?? 1);
    mat.transmission = 0;
    mat.needsUpdate = true;
    return mat;
  });
  mesh.material = Array.isArray(mesh.material) ? next : next[0]!;
}

export function disposeVehicleSurfaceMaps(owner: object) {
  const maps = mapsByViewer.get(owner);
  if (!maps) return;
  Object.values(maps).forEach(map => map.dispose());
  mapsByViewer.delete(owner);
}
