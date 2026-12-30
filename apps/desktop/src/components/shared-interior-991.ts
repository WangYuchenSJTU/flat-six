import * as THREE from "three";
import { resolveInteriorAppearance, type InteriorAppearance } from "@porsche981/domain";
import { defaultFrontFit, type FrontFit } from "./exterior-981";
import { prepareMedia } from "./console-media-981";
import { prepareShift, selectorUrl } from "./console-shift-981";
import { prepareAshtray } from "./console-ashtray-981";
import { prepareControls } from "./console-controls-981";
import { prepareSteer, steerUrl } from "./console-steer-981";
import { prepareStalks } from "./console-stalk-981";
import { prepareMirror } from "./console-mirror-981";
import { prepareTrim } from "./console-trim-981";
import { prepareStorage, splitFootCovers } from "./console-storage-981";
import { prepareDashboard } from "./console-dashboard-981";
import { fitDoorDetails, leftDoorUrl, prepareDoors } from "./door-981";
import {
  applyReviewedInteriorMaterials,
  prepareBeltCaps,
  prepareSeatBelts,
  prepareSeatHardware,
  prepareSeatLocks,
  splitSeatCovers,
  splitSeatShoulders,
} from "./reviewed-interior-materials";

export type Shared991InteriorLayerId =
  | "pm991-int-console"
  | "pm991-int-doors"
  | "pm991-int-seats";

export function isShared991InteriorLayer(id: string): id is Shared991InteriorLayerId {
  return (
    id === "pm991-int-console" ||
    id === "pm991-int-doors" ||
    id === "pm991-int-seats"
  );
}

// Rigid alignment from 981 Car Space -> 991.1 Car Space (+X Left, +Y Up, +Z Front, metres)
const CABIN_OFFSET = new THREE.Vector3(0, 0.115, -0.025);

const BOXSTER_PRIMARY_REL = "garage-models/boxster-primary.glb";
const SEAT_AUGMENT_991_REL = "garage-models/991/seat-augment-991.glb";
const DOOR_SEALS_991_REL = "garage-models/991/door-seals-991.glb";

// ─── Verified 981 <-> 991.1 Shared Whitelist Classification ──────────────────
const C = "Cabin__console__centerConsole__interior_";
const CP = (id: number) => `${C}009__01__part_${String(id).padStart(3, "0")}`;
const D = "Cabin__dashboard__dashboard__interior_";
const S = (id: string) => `Cabin__dashboard__Source__hq_body_116_T__part_${id}`;
const LD = "Cabin__door-trim__leftDoorTrim__";
const RD = "Cabin__door-trim__rightDoorTrim__";

function spanCP(spans: ReadonlyArray<number | readonly [number, number]>): string[] {
  const out: string[] = [];
  for (const sp of spans) {
    if (typeof sp === "number") out.push(CP(sp));
    else for (let i = sp[0]; i <= sp[1]; i++) out.push(CP(i));
  }
  return out;
}

const PCM_SET = new Set<string>([
  `${C}091__01`,
  ...spanCP([
    8, 15, 17, 20, [22, 23], 25, [27, 28], 93, [98, 99], [126, 127], 129, 132, 141, [147, 157],
    170, [174, 178], [180, 182], [184, 216], [224, 228], [230, 262], [264, 266], [268, 272], 276,
    [289, 299], 304, 313, [316, 318], 342, 345, 350, [410, 411], 413, [415, 416], 419, 422, 429,
    [431, 432],
    // Knurled left/right PCM knobs
    [30, 49], [51, 54], [59, 64], [67, 72], [74, 79], [82, 92], [94, 97], [100, 107],
    [109, 114], [116, 125], [130, 131], [133, 140], [142, 145],
    [300, 303], [305, 312], [314, 315], [319, 334], [336, 341], [343, 344], [346, 349],
    [351, 361], [364, 371], [373, 376], [379, 388], [390, 409],
  ]),
]);

const CLIMATE_SET = new Set<string>([
  `${C}006__01`,
  `${C}010__01`,
  `${C}061__01`,
  "Cabin__dashboard__Source__hq_body_119_T__part_002",
  ...["015", "030", "031", "032", "042", "085"].map(S),
  ...spanCP([
    [5, 6], [9, 14], 16, [18, 19], 21, 24, 26, 29, 50, [55, 58], [65, 66], 73, [80, 81],
    [158, 159], 165, 168, [222, 223], 279, 281, [287, 288], [362, 363], 372, [377, 378],
    389, 412, 414, [417, 418], [420, 421], [423, 428], [433, 434],
  ]),
]);

const CONSOLE_SWITCHES_SET = new Set<string>([
  CP(220),
  `${C}086__01`,
  `${LD}switchPanel__assembly`,
  ...[
    280, 274, 164, 163, 172, 179, 277, 183, 278, 282, 263, 284, 166, 283, 160, 273, 169, 275,
    171, 267, 286, 146, 115, 128, 335, 108, 173, 167, 162, 285, 161,
  ].map(CP),
  ...["123", "124", "125", "126", "127"].map(S),
]);

const CONSOLE_BODY_SET = new Set<string>([
  `${C}041__01`,
  `${C}046__01`,
  `${C}079__01`,
  CP(3),
  CP(4),
  CP(7),
  CP(430),
  CP(435),
  CP(436),
  S("018"),
  S("036"),
  S("079"),
  S("113"),
  S("131"),
  `${D}011__01`,
  `${D}011__01__right`,
  `${D}064__corrected__part_010`,
  `${D}064__corrected__part_011`,
  `${D}086__01__part_015`,
]);

const DASH_TRIM_SET = new Set<string>([
  `${D}041__01__分块01`,
  `${D}041__01__分块02`,
  `${D}041__01__分块03_04_05`,
  `${D}064__corrected__part_002`,
  `${D}083__01__part_001`,
  `${D}083__01__part_020`,
]);

const DASH_LOWER_SET = new Set<string>([
  `${D}079__part_01`,
  `${D}079__part_02`,
  `${D}057__01`,
  `${D}079__part_05`,
  `${D}079__part_06`,
  `${D}056__01`,
  `${D}lowerPassenger__098`,
  S("057"),
  `${D}092__01__part_003`,
  `${D}092__01__part_006`,
  `${D}092__01__part_009`,
]);

const DRIVER_CONTROLS_SET = new Set<string>([
  "Cabin__dashboard__steeringWheel__interior_063__01",
  "Cabin__dashboard__steeringWheel__interior_006__01",
  "Cabin__dashboard__steeringWheel__interior_085__01",
  "Cabin__dashboard__steeringColumnStalkBase__left__source115",
  "Cabin__dashboard__steeringColumnStalkBase__rightUpper__source115",
  "Cabin__dashboard__steeringColumnStalkBase__rightLower__source115",
  `${D}064__corrected__part_014`,
  `${D}008__01`,
  ...["009", "093", "095", "100", "101", "006", "001", "003", "060", "075", "076", "078", "087", "088", "114", "115", "116"].map(S),
  `${D}092__01__part_004`,
  `${D}092_096_097_104__assembly`,
  `${D}098__01`,
  `${D}101__01`,
  `${D}105__01`,
  `${D}106__01`,
  `${D}107__01`,
  `${D}006__01`,
  `${D}086__01__part_004`,
  `${D}083__01__part_002`,
]);

const PEDALS_PDK_SET = new Set<string>([
  "Cabin__dashboard__cabinFloor__interior_092__01",
  S("041"),
  S("058"),
  "Cabin__dashboard__pedalAssembly__interior_077__01",
  "Cabin__dashboard__pedalAssembly__interior_078__01",
  S("029"),
]);

const MIRROR_SET = new Set<string>([
  ...["016", "064", "062", "077", "105", "052", "022", "081", "082"].map(S),
  "Cabin__dashboard__Source__hq_body_119_T__part_003",
  "Cabin__dashboard__Source__hq_body_284",
]);

const DOOR_LEFT_PANEL_SET = new Set<string>([
  `${LD}interior_065__01`,
  `${LD}interior_009__01__part_003`,
  `${LD}interior_009__01__part_004`,
  `${LD}interior_009__01__part_029`,
  `${LD}interior_013__01`,
  `${LD}interior_041__01`,
  `${LD}interior_043__01`,
  `${LD}interior_044__01`,
  `${LD}interior_048__01`,
  `${LD}interior_054__01`,
  `${LD}interior_090__01`,
  `${LD}interior_092__01__part_009`,
  `${LD}hq_body_116_T__from_part_004__mirrored`,
  `${LD}interior_064__corrected__part_002`,
  `${LD}interior_064__corrected__part_003`,
  `${LD}interior_064__corrected__part_005`,
  `${LD}interior_064__corrected__part_006`,
  `${LD}interior_064__corrected__part_007`,
  `${LD}interior_064__corrected__part_009`,
  `${LD}interior_064__corrected__part_010`,
  `${LD}interior_064__corrected__part_011`,
  `${LD}interior_009__01__part_031`,
  `${LD}interior_009__01__part_032`,
  S("045"),
  S("061"),
]);

const DOOR_LEFT_SWITCHES_SET = new Set<string>([
  `${LD}mainPanel__assembly`,
  `${LD}interior_039__01`,
  `${LD}interior_086__01__part_008`,
  ...[5, 7, 15, 24, 25, 27, 28, 34, 35].map((n) => `${LD}interior_009__01__part_${String(n).padStart(3, "0")}`),
  ...["047", "055", "063", "099", "102", "121", "122"].map(S),
]);

const DOOR_RIGHT_PANEL_SET = new Set<string>([
  `${RD}interior_065__01`,
  `${RD}interior_013__01`,
  `${RD}interior_041__01`,
  `${RD}interior_043__01`,
  `${RD}interior_044__01`,
  `${RD}interior_048__01`,
  `${RD}interior_054__01`,
  `${RD}interior_090__01`,
  `${RD}interior_092__01`,
  `${RD}interior_064__corrected__part_002`,
  `${RD}interior_064__corrected__part_003`,
  `${RD}interior_064__corrected__part_005`,
  `${RD}interior_064__corrected__part_006`,
  `${RD}interior_064__corrected__part_007`,
  `${RD}interior_064__corrected__part_008`,
  `${RD}interior_064__corrected__part_009`,
  `${RD}interior_064__corrected__part_010`,
  S("004"),
  S("021"),
  S("025"),
  S("046"),
  S("059"),
]);

const DOOR_RIGHT_SWITCHES_SET = new Set<string>([
  `${RD}hq_body_115__passengerButtons__assembly`,
]);

const DOOR_SHARED_PANEL_TAGS = new Set([
  "lever",
  "releaseCap",
  "burmester",
  "frame",
  "airbag",
  "pocket",
  "rail",
]);

const DOOR_SHARED_HW_TAGS = new Set([
  "upper",
  "lower",
  "check",
  "striker",
  "lock",
]);

type RouteResult = {
  layerId: Shared991InteriorLayerId;
  subpartName: string;
} | null;

function classifySharedMesh(mesh: THREE.Mesh, fit: FrontFit): RouteResult {
  const n = mesh.name;
  const d = mesh.userData;
  const gp = typeof d.garagePartName === "string" ? d.garagePartName : "";

  // Strictly exclude 981-only geometry, temporary 982 steering wheel (replaced by 991.1 PR 840 int-steering-991.glb),
  // and 981 dash end-caps! Keep steering column upper/lower shrouds (interior_063, interior_006, interior_085) & stalks!
  const isLegacySteerWheel =
    n.startsWith("Steer982__") ||
    (n.startsWith("Cabin__dashboard__steeringWheel__") &&
      !n.includes("interior_063") &&
      !n.includes("interior_006") &&
      !n.includes("interior_085"));
  if (
    isLegacySteerWheel ||
    n.startsWith("Exterior__") ||
    n.startsWith("Letter981__") ||
    n.startsWith("Saddle981__") ||
    n === "Mirror981__roofRight" ||
    n.includes("__gloveSide") ||
    n.startsWith("Cabin__door-trim__leftDoorTrim__interior_079") ||
    n.startsWith("Cabin__door-trim__rightDoorTrim__interior_079") ||
    d.doorRetired ||
    d.replacedDoorMesh ||
    d.spyderOnly ||
    d.bankRoof ||
    d.shiftPDK === false ||
    (typeof d.steerVisible === "function" && !d.steerVisible(fit))
  ) {
    return null;
  }

  // 1) Console & Lower Dash (11 shared subparts; steering wheel now provided by 991.1 PR 840 pm991-int-steering)
  if (n.startsWith("Shift981__")) {
    return { layerId: "pm991-int-console", subpartName: "Shared991__pdk_shifter" };
  }
  if (n.startsWith("Smoker981__")) {
    return { layerId: "pm991-int-console", subpartName: "Shared991__smoker_ashtray" };
  }
  if (n.startsWith("Mirror981__") || MIRROR_SET.has(n)) {
    return { layerId: "pm991-int-console", subpartName: "Shared991__interior_mirror" };
  }
  if (
    n.startsWith("Stalk981__") ||
    DRIVER_CONTROLS_SET.has(n) ||
    DRIVER_CONTROLS_SET.has(gp)
  ) {
    return { layerId: "pm991-int-console", subpartName: "Shared991__driver_controls_column" };
  }
  if (PCM_SET.has(n)) {
    return { layerId: "pm991-int-console", subpartName: "Shared991__pcm31_headunit" };
  }
  if (CLIMATE_SET.has(n)) {
    return { layerId: "pm991-int-console", subpartName: "Shared991__climate_panel" };
  }
  if (CONSOLE_SWITCHES_SET.has(n) || CONSOLE_SWITCHES_SET.has(gp)) {
    return { layerId: "pm991-int-console", subpartName: "Shared991__console_switches" };
  }
  if (CONSOLE_BODY_SET.has(n) || CONSOLE_BODY_SET.has(gp)) {
    return { layerId: "pm991-int-console", subpartName: "Shared991__console_body_armrest" };
  }
  if (DASH_TRIM_SET.has(n) || DASH_TRIM_SET.has(gp)) {
    return { layerId: "pm991-int-console", subpartName: "Shared991__dash_trim_cupholder" };
  }
  if (DASH_LOWER_SET.has(n) || DASH_LOWER_SET.has(gp)) {
    return { layerId: "pm991-int-console", subpartName: "Shared991__dash_lower_glovebox" };
  }
  if (PEDALS_PDK_SET.has(n)) {
    return { layerId: "pm991-int-console", subpartName: "Shared991__pedals_pdk" };
  }

  // 2) Doors & Hardware (5 subparts) — exclude 981 seal/scraper/bose/loop/return/jamb
  if (n.startsWith("Door981__")) {
    const right = n.startsWith("Door981__R_");
    const partTag = typeof d.part === "string" ? d.part : "";
    if (DOOR_SHARED_PANEL_TAGS.has(partTag)) {
      return {
        layerId: "pm991-int-doors",
        subpartName: right ? "Shared991__door_panel_right" : "Shared991__door_panel_left",
      };
    }
    if (DOOR_SHARED_HW_TAGS.has(partTag)) {
      return { layerId: "pm991-int-doors", subpartName: "Shared991__door_hinges_hardware" };
    }
    return null;
  }
  if (DOOR_LEFT_PANEL_SET.has(n)) {
    return { layerId: "pm991-int-doors", subpartName: "Shared991__door_panel_left" };
  }
  if (DOOR_RIGHT_PANEL_SET.has(n)) {
    return { layerId: "pm991-int-doors", subpartName: "Shared991__door_panel_right" };
  }
  if (DOOR_LEFT_SWITCHES_SET.has(n)) {
    return { layerId: "pm991-int-doors", subpartName: "Shared991__door_switches_left" };
  }
  if (DOOR_RIGHT_SWITCHES_SET.has(n)) {
    return { layerId: "pm991-int-doors", subpartName: "Shared991__door_switches_right" };
  }

  // 3) Front Seats & Seatbelt Buckles (3 subparts)
  // Exclude 981-low floor-piercing rail/cap meshes (replaced cleanly by 991.1 floor-mounted seat-augment-991.glb!)
  if (
    n.endsWith("__seatFrame") ||
    n.endsWith("__outerRailCap") ||
    n.endsWith("__innerRailCap")
  ) {
    return null;
  }
  if (
    n === `${C}009__01__part_437` ||
    n === `${C}009__01__part_438` ||
    n.includes("__interior_009__01") && n.startsWith("Cabin__seats__") ||
    n.includes("__interior_082__01") && n.startsWith("Cabin__seats__") ||
    n.startsWith("SeatLock981__") ||
    n.startsWith("BeltCap981__") ||
    (n.startsWith("Cabin__seats__") && /belt|lock|buckle|anchor/i.test(n))
  ) {
    return { layerId: "pm991-int-seats", subpartName: "Shared991__seatbelt_buckles_front" };
  }
  if (n.startsWith("Cabin__seats__leftSeat__") || n.startsWith("Seat981__L_") || (gp.startsWith("Cabin__seats__leftSeat__"))) {
    return { layerId: "pm991-int-seats", subpartName: "Shared991__front_seat_left" };
  }
  if (n.startsWith("Cabin__seats__rightSeat__") || n.startsWith("Seat981__R_") || (gp.startsWith("Cabin__seats__rightSeat__"))) {
    return { layerId: "pm991-int-seats", subpartName: "Shared991__front_seat_right" };
  }

  return null;
}

export type Calibrated991InteriorPbr = {
  appearance: InteriorAppearance;
  primaryLeatherHex: string;
  secondaryLeatherHex: string;
  lowerTrimLeatherHex: string;
  rearSeatLeatherHex: string;
  steeringLeatherHex: string;
  carpetHex: string;
  darkCarpetHex: string;
  alcantaraHex: string;
  stitchHex: string;
  burmesterFlushHex: string;
  leatherRoughness: number;
  leatherEnvIntensity: number;
};

/**
 * Calibrate raw brochure Porsche interior hexes for Three.js studio lighting
 * (ambient + hemi + 3 directional lights + RoomEnvironment + cabinFill 0.9 + ACES Filmic)
 * so every solid, two-tone, package, natural-leather, and GTS Alcantara cabin matches
 * real Porsche 991.1 cabin photography with zero chalky washout or color seams between
 * shared 981 assemblies and 991.1 exclusive Blender GLBs.
 */
const LEATHER_CALIBRATION_991: Record<string, string> = {
  "#1a1a1c": "#19191b", // Black smooth leather (BR/A11/DTO/BM/BG photo-verified)
  "#141416": "#18191b", // GTS Black leather/Alcantara base
  "#8a8e94": "#454544", // Platinum Grey (BR/9B0/DJ6 photo-verified on img_025/033/036)
  "#c8b8a0": "#785e3d", // Luxor Beige (rich warm Porsche sand-tan, never washed-out cream)
  "#5a5e64": "#343230", // Agate Grey (warm dark taupe-charcoal)
  "#b7b2aa": "#706c64", // Pebble Grey (crisp stone-putty without studio blowout)
  "#b8793b": "#6c3915", // Amber Orange (deep saddle terracotta)
  "#b7b578": "#615d32", // Lime Gold (muted olive-champagne)
  "#3a2820": "#291a12", // Espresso Natural Leather (deep dark roast chocolate)
  "#9e633a": "#613418", // Cognac Natural Leather (rich heritage saddle tan)
  "#8a1820": "#4e0d12", // Carrera Red Natural Leather (velvety Porsche crimson-oxblood)
  "#6e1824": "#3e0b14", // Garnet Red (deep burgundy-wine)
  "#1e3a5a": "#13233b", // Yachting Blue (deep nautical navy)
};

const CARPET_CALIBRATION_991: Record<string, string> = {
  "#1a1a1c": "#1a1b1d",
  "#141416": "#191a1c",
  "#8a8e94": "#32312e", // Platinum Grey stone carpet (BR photo-verified)
  "#c8b8a0": "#5e4a30", // Luxor Beige warm sand carpet
  "#5a5e64": "#282624", // Agate Grey carpet
  "#b7b2aa": "#595650", // Pebble Grey carpet
  "#b8793b": "#522c10", // Amber carpet
  "#b7b578": "#494626", // Lime Gold carpet
  "#3a2820": "#20140e", // Espresso carpet
  "#9e633a": "#4a2914", // Cognac carpet
  "#8a1820": "#380a0d", // Carrera Red deep crimson carpet
  "#6e1824": "#30090f", // Garnet Red carpet
  "#1e3a5a": "#0f1c2e", // Yachting Blue navy carpet
};

function calibrateLeatherHex991(hex: string, isLeatherette = false): string {
  const key = hex.trim().toLowerCase();
  const mapped = LEATHER_CALIBRATION_991[key];
  if (mapped) {
    if (isLeatherette && key === "#1a1a1c") return "#1c1d20";
    return mapped;
  }
  const c = new THREE.Color(hex);
  c.multiplyScalar(0.45);
  return `#${c.getHexString()}`;
}

function calibrateCarpetHex991(hex: string): string {
  const key = hex.trim().toLowerCase();
  const mapped = CARPET_CALIBRATION_991[key];
  if (mapped) return mapped;
  const c = new THREE.Color(hex);
  c.multiplyScalar(0.35);
  return `#${c.getHexString()}`;
}

function mixHex(aHex: string, bHex: string, t: number): string {
  const a = new THREE.Color(aHex);
  const b = new THREE.Color(bHex);
  a.lerp(b, t);
  return `#${a.getHexString()}`;
}

export function resolveCalibrated991InteriorPbr(
  interiorSpec: string | null | undefined,
): Calibrated991InteriorPbr {
  const app = resolveInteriorAppearance(interiorSpec || "BR");
  const isLeatherette = app.upholstery === "leatherette";
  const primaryLeatherHex = calibrateLeatherHex991(app.primaryHex, isLeatherette);
  const secondaryLeatherHex = calibrateLeatherHex991(app.secondaryHex, isLeatherette);
  const carpetHex = calibrateCarpetHex991(app.carpetHex);

  // Two-tone applies secondary color to lower dash, tunnel, lower doors, rear quarters & seats;
  // Leatherette "package" keeps lower dash/quarters primary and accents seats/inserts.
  const lowerTrimLeatherHex = app.layout === "two-tone" ? secondaryLeatherHex : primaryLeatherHex;
  const rearSeatLeatherHex =
    app.layout === "two-tone" || app.layout === "package"
      ? secondaryLeatherHex
      : primaryLeatherHex;

  // Steering wheel matches upper/primary cabin leather (Black for BR/DTO/BM/BG/GTS, colored for solid/FZ/Agate)
  const steeringLeatherHex = primaryLeatherHex;

  // Headliner / A-B-C pillar Alcantara & rear parcel shelf / floor mats harmonize with solid colored cabins
  let alcantaraHex = "#202124";
  let darkCarpetHex = "#1c1d20";
  if (app.code === "7J0" || app.code === "DM5") {
    alcantaraHex = "#6b583e";
    darkCarpetHex = "#57442d";
  } else if (app.code === "9B0" || app.code === "DJ6") {
    alcantaraHex = "#4c4e51";
    darkCarpetHex = "#32312e";
  } else if (app.code === "OA1") {
    alcantaraHex = "#343332";
    darkCarpetHex = "#282624";
  } else if (app.code === "6J0" || app.code === "FZ") {
    alcantaraHex = "#241914";
    darkCarpetHex = "#20140e";
  } else if (app.code === "N12") {
    alcantaraHex = "#221b1c";
    darkCarpetHex = "#380a0d";
  } else if (app.code === "6A0" || app.code === "OV5") {
    alcantaraHex = "#182233";
    darkCarpetHex = "#0f1c2e";
  } else if (["GMG", "GNG", "GPG", "GMJ", "GNJ", "GPJ"].includes(app.code)) {
    alcantaraHex = "#2a2928";
    darkCarpetHex = "#262524";
  }

  // Contrast / deviated stitching
  let stitchHex: string;
  if (app.code === "DSN") {
    stitchHex = "#b81822";
  } else if (app.code === "DJS") {
    stitchHex = "#aeb4bc";
  } else if (app.layout === "two-tone" || app.layout === "package") {
    stitchHex = mixHex(secondaryLeatherHex, "#d4d4d2", 0.24);
  } else {
    stitchHex = mixHex(primaryLeatherHex, "#b8b8b6", 0.16);
  }

  // PR 682 Burmester flush perforated grilles are color-matched satin painted metal
  // slightly darker than the adjacent lower door / rear quarter leather (perforation depth).
  const burmesterFlushHex =
    app.code === "BR"
      ? "#585b60"
      : mixHex(lowerTrimLeatherHex, "#141517", 0.16);

  return {
    appearance: app,
    primaryLeatherHex,
    secondaryLeatherHex,
    lowerTrimLeatherHex,
    rearSeatLeatherHex,
    steeringLeatherHex,
    carpetHex,
    darkCarpetHex,
    alcantaraHex,
    stitchHex,
    burmesterFlushHex,
    leatherRoughness: isLeatherette ? 0.62 : 0.57,
    leatherEnvIntensity: app.primaryHex.toLowerCase() === "#1a1a1c" ? 0.11 : 0.13,
  };
}

/**
 * Live-recolor any 991.1 exclusive Blender interior GLB (upper dash, rear 2+2 cabin,
 * cabin liner/pillars/carpets, door Burmester grilles, SportDesign steering wheel)
 * to match the active interior color spec with exact PBR calibration.
 */
export function apply991CustomInteriorColors(
  root: THREE.Object3D,
  interiorSpec: string | null | undefined,
  bases?: Map<string, { color: THREE.Color; metalness: number; roughness: number }>,
): void {
  const cal = resolveCalibrated991InteriorPbr(interiorSpec);
  root.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    const mats = (Array.isArray(o.material) ? o.material : o.material ? [o.material] : []) as THREE.MeshStandardMaterial[];
    const meshName = o.name || "";
    const parentName = o.parent?.name || "";
    const isFrunkMesh = meshName.startsWith("Frunk991__") || parentName.startsWith("Frunk991__");
    const isRearSeatMesh = meshName.startsWith("Rear991__seat_") || parentName.startsWith("Rear991__seat_");

    for (const std of mats) {
      if (!std || !("envMapIntensity" in std)) continue;
      const mn = std.name || "";
      if (std instanceof THREE.MeshPhysicalMaterial) {
        std.sheen = 0;
      }
      if (mn.startsWith("OEM991_BR_Leather_Black")) {
        std.color.set(cal.primaryLeatherHex);
        std.metalness = 0;
        std.roughness = cal.leatherRoughness;
        std.envMapIntensity = cal.leatherEnvIntensity;
        if (std.normalScale) std.normalScale.setScalar(0.26);
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_BR_Leather_PlatinumGrey")) {
        std.color.set(isRearSeatMesh ? cal.rearSeatLeatherHex : cal.lowerTrimLeatherHex);
        std.metalness = 0;
        std.roughness = cal.leatherRoughness;
        std.envMapIntensity = 0.13;
        if (std.normalScale) std.normalScale.setScalar(0.24);
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Steer_Leather")) {
        std.color.set(cal.steeringLeatherHex);
        std.metalness = 0;
        std.roughness = 0.54;
        std.envMapIntensity = 0.12;
        if (std.normalScale) std.normalScale.setScalar(0.22);
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Stitch_")) {
        std.color.set(cal.stitchHex);
        std.metalness = 0;
        std.roughness = 0.78;
        std.envMapIntensity = 0.08;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Alcantara_")) {
        std.color.set(cal.alcantaraHex);
        std.metalness = 0;
        std.roughness = 0.94;
        std.envMapIntensity = 0.11;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Carpet_Dark")) {
        std.color.set(isFrunkMesh ? "#1c1d20" : cal.darkCarpetHex);
        std.metalness = 0;
        std.roughness = 0.95;
        std.envMapIntensity = 0.10;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Carpet_Cabin")) {
        std.color.set(cal.carpetHex);
        std.metalness = 0;
        std.roughness = 0.96;
        std.envMapIntensity = 0.08;
        std.needsUpdate = true;
      } else if (
        mn.startsWith("OEM991_Trim_1E0_") ||
        mn.startsWith("OEM991_EPDM_") ||
        mn.startsWith("OEM991_Seatbelt_")
      ) {
        std.metalness = 0;
        std.envMapIntensity = 0.11;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Seat_RearPocket")) {
        // Harmonized Volcano-charcoal rear backrest map-pocket matching refined backrest hard shell
        std.color.set(mixHex("#24262b", cal.rearSeatLeatherHex, 0.16));
        std.metalness = 0.04;
        std.roughness = 0.50;
        std.envMapIntensity = 0.15;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Seat_ThighWelt")) {
        // Subtle recessed 14-way front thigh-bolster parting seam shadow derived from active seat leather
        std.color.set(mixHex(cal.rearSeatLeatherHex, "#08090a", 0.72));
        std.metalness = 0;
        std.roughness = 0.76;
        std.envMapIntensity = 0.06;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Seat_RailSteel")) {
        std.color.set("#22252a");
        std.metalness = 0.72;
        std.roughness = 0.36;
        std.envMapIntensity = 0.22;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Seat_MotorAlu")) {
        std.color.set("#b6bcc4");
        std.metalness = 0.88;
        std.roughness = 0.28;
        std.envMapIntensity = 0.34;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Seat_Leadscrew")) {
        std.color.set("#9ca2aa");
        std.metalness = 0.86;
        std.roughness = 0.30;
        std.envMapIntensity = 0.30;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Seat_AirbagPlugYellow")) {
        std.color.set("#e5b512");
        std.metalness = 0;
        std.roughness = 0.42;
        std.envMapIntensity = 0.14;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Burmester_FlushPlatinumMesh")) {
        std.color.set(cal.burmesterFlushHex);
        std.metalness = 0.10;
        std.roughness = 0.50;
        std.envMapIntensity = 0.14;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Burmester_FlushDarkMesh")) {
        const isRearQuarter =
          meshName.startsWith("Rear991__burmester_quarter_") ||
          parentName.startsWith("Rear991__burmester_quarter_");
        std.color.set(
          isRearQuarter ? mixHex(cal.lowerTrimLeatherHex, "#121315", 0.40) : "#26282c",
        );
        std.metalness = 0.12;
        std.roughness = 0.56;
        std.envMapIntensity = 0.12;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Burmester_AluBezel")) {
        std.color.set("#8b9097");
        std.metalness = 0.84;
        std.roughness = 0.28;
        std.envMapIntensity = 0.24;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Burmester_")) {
        std.color.set("#1c1d20");
        std.metalness = 0.04;
        std.roughness = 0.54;
        std.envMapIntensity = 0.12;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Sill_CarreraS")) {
        std.color.set("#8c9198");
        std.envMapIntensity = 0.18;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_FrunkTrim_GT3_")) {
        std.color.set("#C8CCD2");
        std.metalness = 0.08;
        std.roughness = 0.48;
        std.envMapIntensity = 0.34;
        if (std.normalScale) std.normalScale.setScalar(1.65);
        std.side = THREE.DoubleSide;
        std.needsUpdate = true;
      } else if (mn.startsWith("OEM991_Silver_V08")) {
        std.envMapIntensity = 0.32;
        std.needsUpdate = true;
      }
    }

    const base = bases?.get(o.uuid);
    const first = mats[0];
    if (base && first && "color" in first) {
      base.color.copy(first.color);
      base.metalness = first.metalness ?? base.metalness;
      base.roughness = first.roughness ?? base.roughness;
    }
  });
}

/** Build a 991.1 Carrera S Coupe FrontFit for 981 shared interior detail modules. */
function build991SharedFit(
  interiorSpec: string | null | undefined,
): FrontFit {
  const cal = resolveCalibrated991InteriorPbr(interiorSpec);
  const cabin: InteriorAppearance = {
    ...cal.appearance,
    primaryHex: cal.primaryLeatherHex,
    secondaryHex: cal.secondaryLeatherHex,
    carpetHex: cal.carpetHex,
    stitchHex: cal.stitchHex,
  };
  return {
    ...defaultFrontFit,
    cabin,
    year: 2012,
    media: "665",
    period: "IY1",
    climate: "573",
    navigation: true,
    bluetooth: true,
    changer: null,
    heated: false,
    ventilated: false,
    powerSeat: "P06",
    chrono: "640",
    doorAudio: "682",
    floorMats: "810",
    windbreak: false,
    rollBar: null,
    frontConsole: true,
    slush: false,
    wheelPr: "423-340",
    steering: "855",
    multiWheel: false,
    sillLeather: false,
    entryGuard: null,
    columnLeather: false,
    bagLeather: false,
    clusterLeather: false,
    clusterRegion: null,
    dashTrim: null,
    paintKey: "M7T",
    consoleTrim: null,
    consolePad: null,
    smoker: true,
    shiftSuede: false,
    columnPr: null,
    pasm: true,
    padm: true,
    japan: false,
    homeLink: null,
    visor: null,
    visorMarket: null,
    lightPack: true,
    interiorMirror: "276",
    mirrorMode: null,
    leftGlass: null,
    radio: null,
    omitModel: false,
    keyless: false,
    version: "boxster",
    sportExhaust: false,
    chromeTip: true,
    washer: true,
    plate: "075",
    cruise: false,
    acc: false,
    voice: false,
  };
}

function disposeTempObject(obj: THREE.Object3D) {
  obj.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    m.geometry?.dispose();
    const mats = Array.isArray(m.material) ? m.material : m.material ? [m.material] : [];
    for (const mat of mats) mat.dispose();
  });
}

function trimForwardBackingTriangles(mesh: THREE.Mesh, maxWorldZ: number): void {
  const geom = mesh.geometry;
  const pos = geom.getAttribute("position");
  if (!pos) return;
  mesh.updateMatrixWorld(true);
  const idx = geom.getIndex();
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  const c = new THREE.Vector3();
  const kept: number[] = [];
  const triCount = idx ? Math.floor(idx.count / 3) : Math.floor(pos.count / 3);
  for (let t = 0; t < triCount; t++) {
    const i0 = idx ? idx.getX(t * 3) : t * 3;
    const i1 = idx ? idx.getX(t * 3 + 1) : t * 3 + 1;
    const i2 = idx ? idx.getX(t * 3 + 2) : t * 3 + 2;
    a.fromBufferAttribute(pos, i0).applyMatrix4(mesh.matrixWorld);
    b.fromBufferAttribute(pos, i1).applyMatrix4(mesh.matrixWorld);
    c.fromBufferAttribute(pos, i2).applyMatrix4(mesh.matrixWorld);
    if ((a.z + b.z + c.z) / 3 > maxWorldZ) continue;
    kept.push(i0, i1, i2);
  }
  if (kept.length > 0 && kept.length < triCount * 3) {
    geom.setIndex(kept);
    geom.clearGroups();
    geom.addGroup(0, kept.length, 0);
    geom.computeBoundingBox();
    geom.computeBoundingSphere();
  }
}

function calibrate991SharedPbr(
  root: THREE.Object3D,
  fit: FrontFit,
  bases?: Map<string, { color: THREE.Color; metalness: number; roughness: number }>,
) {
  const cal = resolveCalibrated991InteriorPbr(fit.cabin.code);
  const isLeatherette = cal.appearance.upholstery === "leatherette";
  const isDashLowerFascia = (nm: string) =>
    nm === `${D}079__part_01` ||
    nm === `${D}079__part_02` ||
    nm === `${D}057__01` ||
    nm === `${D}079__part_06` ||
    nm === `${D}056__01`;
  const isDoorTrimMesh = (nm: string) =>
    nm.startsWith(LD) || nm.startsWith(RD);
  const isDoorBakedLeather = (o: THREE.Object3D) => {
    const nm = o.name;
    const part = o.userData?.part as string | undefined;
    return (
      nm === `${LD}interior_065__01` ||
      nm === `${RD}interior_065__01` ||
      nm === `${LD}interior_054__01` ||
      nm === `${RD}interior_054__01` ||
      nm === `${LD}interior_064__corrected__part_002` ||
      nm === `${RD}interior_064__corrected__part_002` ||
      nm === `${LD}interior_092__01__part_009` ||
      nm === `${RD}interior_092__01` ||
      part === "pocket"
    );
  };
  const dashLowerColor = new THREE.Color(cal.lowerTrimLeatherHex);
  const dashLowerLum = 0.2126 * dashLowerColor.r + 0.7152 * dashLowerColor.g + 0.0722 * dashLowerColor.b;
  const calibratedDashLowerHex =
    dashLowerLum > 0.035
      ? mixHex(cal.lowerTrimLeatherHex, "#19191b", 0.26)
      : cal.lowerTrimLeatherHex;

  root.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    const isUnderShield = o.name === `${D}lowerPassenger__098`;
    const isPcmScreen = o.name === `${C}091__01`;
    const isDoor = isDoorTrimMesh(o.name);
    const isDoorLeather = isDoorBakedLeather(o);
    const isDashLower = isDashLowerFascia(o.name);
    const mats = (Array.isArray(o.material) ? o.material : o.material ? [o.material] : []) as THREE.MeshStandardMaterial[];
    for (const mat of mats) {
      if (!mat || !("color" in mat)) continue;
      if (isPcmScreen) {
        mat.emissiveMap = null;
        mat.emissive.setHex(0x000000);
        mat.emissiveIntensity = 0;
        mat.color.set("#B0B6BC");
        mat.roughness = 0.18;
        mat.metalness = 0.04;
        mat.envMapIntensity = 0.16;
        mat.needsUpdate = true;
        continue;
      }
      if (isUnderShield) {
        mat.color.set("#18191B");
        mat.metalness = 0;
        mat.roughness = 0.92;
        mat.envMapIntensity = 0.08;
        mat.needsUpdate = true;
        continue;
      }
      // Door-panel leather meshes from boxster-primary.glb have heavily stretched UV channel 0;
      // door-981.ts paints clean world-projected grain+stitching on uv2 (map.channel===2).
      // Strip the stretched channel-0 normalMap to eliminate blotchy marbling & diagonal streaks,
      // and avoid double-multiplying mat.color when door-981.ts already baked calibrated hex into map!
      if (isDoorLeather && mat.map && (mat.map as THREE.Texture).channel === 2) {
        if (mat instanceof THREE.MeshPhysicalMaterial) {
          mat.sheen = 0;
        }
        mat.normalMap = null;
        mat.color.setHex(0xffffff);
        mat.metalness = 0;
        mat.roughness = isLeatherette ? 0.62 : 0.56;
        mat.envMapIntensity = 0.12;
        mat.needsUpdate = true;
        continue;
      }
      // Keep old 981 door speaker recess backing dark behind custom 991.1 Burmester door grilles
      if (o.name === `${LD}interior_043__01` || o.name === `${RD}interior_043__01`) {
        mat.normalMap = null;
        mat.color.set(cal.burmesterFlushHex);
        mat.metalness = 0.08;
        mat.roughness = 0.58;
        mat.envMapIntensity = 0.10;
        mat.needsUpdate = true;
        continue;
      }
      // Lower dashboard & glovebox lid: compensate for direct cabin-fill incidence so Platinum Grey /
      // lower cabin leather matches front/rear seats & door cards 1:1 with zero chalky blowout.
      if (isDashLower) {
        if (mat instanceof THREE.MeshPhysicalMaterial) {
          mat.sheen = 0;
        }
        mat.map = null;
        mat.normalMap = null;
        mat.emissiveMap = null;
        mat.emissive.setHex(0x000000);
        mat.emissiveIntensity = 0;
        mat.color.set(calibratedDashLowerHex);
        mat.metalness = 0;
        mat.roughness = isLeatherette ? 0.64 : 0.58;
        mat.envMapIntensity = 0.11;
        mat.needsUpdate = true;
        continue;
      }
      // 991.1 14-way Power Sport Seat (PR P06) material calibration verified against real OEM photos 05/07/08/12/13:
      //  - Outer switch valance (`switchCover`) & hinge covers (`hingeInner`/`hingeOuter`) are interior-color-matched
      //    satin automotive polymer (NOT bare silver aluminum!)
      //  - 14-way switches have deep satin-black recess pocket (`powerSwitch__base`), crisp galvanic-silver rims
      //    (`powerSwitch__trim`), and satin pewter-silver tactile faces (`powerSwitch`)
      //  - Rear backrest hard shell (`carrier`) has rich satin Volcano-charcoal finish matching rear map pocket
      if (
        o.name.endsWith("__switchCover") ||
        o.name.endsWith("__hingeInner") ||
        o.name.endsWith("__hingeOuter")
      ) {
        if (mat instanceof THREE.MeshPhysicalMaterial) mat.sheen = 0;
        mat.normalMap = null;
        mat.color.set(mixHex(cal.rearSeatLeatherHex, "#191a1c", 0.14));
        mat.metalness = 0.03;
        mat.roughness = 0.50;
        mat.envMapIntensity = 0.14;
        mat.needsUpdate = true;
        continue;
      }
      if (o.name.endsWith("__powerSwitch__base")) {
        mat.color.set("#131417");
        mat.metalness = 0.04;
        mat.roughness = 0.48;
        mat.envMapIntensity = 0.12;
        mat.needsUpdate = true;
        continue;
      }
      if (o.name.endsWith("__powerSwitch__trim")) {
        mat.color.set("#d2d6dc");
        mat.metalness = 0.85;
        mat.roughness = 0.22;
        mat.envMapIntensity = 0.36;
        mat.needsUpdate = true;
        continue;
      }
      if (o.name.endsWith("__powerSwitch")) {
        mat.color.set("#828790");
        mat.metalness = 0.52;
        mat.roughness = 0.34;
        mat.envMapIntensity = 0.24;
        mat.needsUpdate = true;
        continue;
      }
      if (o.name.endsWith("__carrier")) {
        if (mat instanceof THREE.MeshPhysicalMaterial) mat.sheen = 0;
        mat.color.set(mixHex("#26282d", cal.rearSeatLeatherHex, 0.16));
        mat.metalness = 0.06;
        mat.roughness = 0.46;
        mat.envMapIntensity = 0.16;
        mat.needsUpdate = true;
        continue;
      }
      const surf = mat.userData?.garageInteriorSurface as { finish?: string; hex?: string; region?: string } | undefined;
      if (surf) {
        if (mat instanceof THREE.MeshPhysicalMaterial) {
          mat.sheen = 0;
        }
        const rawHex = surf.hex || "";
        if (surf.finish === "carpet") {
          mat.color.set(calibrateCarpetHex991(rawHex));
          mat.metalness = 0;
          mat.roughness = 0.96;
          mat.envMapIntensity = 0.08;
          mat.needsUpdate = true;
        } else if (surf.finish === "alcantara") {
          const alHex =
            rawHex.toLowerCase() === "#141416" || rawHex.toLowerCase() === "#1a1a1c"
              ? "#202124"
              : calibrateLeatherHex991(rawHex, false);
          mat.color.set(alHex);
          mat.metalness = 0;
          mat.roughness = 0.94;
          mat.envMapIntensity = 0.11;
          mat.needsUpdate = true;
        } else if (surf.finish === "leather" || surf.finish === "leatherette") {
          const calibrated = calibrateLeatherHex991(rawHex, isLeatherette || surf.finish === "leatherette");
          mat.color.set(calibrated);
          if (isDoor) mat.normalMap = null;
          mat.metalness = 0;
          mat.roughness = surf.finish === "leatherette" ? 0.62 : 0.57;
          mat.envMapIntensity = rawHex.toLowerCase() === "#1a1a1c" || rawHex.toLowerCase() === "#141416" ? 0.11 : 0.13;
          mat.needsUpdate = true;
        } else if (surf.finish === "polymer" && surf.region !== "belt-release" && surf.region !== "belt-latch" && rawHex) {
          // Lower door/console polymer trim pieces harmonize with calibrated lower cabin tone
          const isFixedBlack = rawHex.toLowerCase() === "#1a1a1c" || rawHex.toLowerCase() === "#171719";
          mat.color.set(isFixedBlack ? "#191a1c" : calibrateLeatherHex991(rawHex, true));
          if (isDoor) mat.normalMap = null;
          mat.metalness = 0;
          mat.roughness = 0.62;
          mat.envMapIntensity = 0.11;
          mat.needsUpdate = true;
        }
      } else if (!mat.map && mat.color.getHexString().toLowerCase() === "c8b8a0") {
        // console-storage-981.ts sets raw "#c8b8a0" for 4H0 Luxor Beige console lower skirt/extension
        mat.color.set(cal.secondaryLeatherHex);
        mat.metalness = 0;
        mat.roughness = 0.68;
        mat.envMapIntensity = 0.12;
        mat.needsUpdate = true;
      }
    }
    const base = bases?.get(o.uuid);
    const first = mats[0];
    if (base && first && "color" in first) {
      base.color.copy(first.color);
      base.metalness = first.metalness ?? base.metalness;
      base.roughness = first.roughness ?? base.roughness;
    }
  });
}

function applyAll981Finishes(
  root: THREE.Object3D,
  fit: FrontFit,
  bodyPaintHex: string | null | undefined,
) {
  root.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    const d = o.userData;
    const mats = (Array.isArray(o.material) ? o.material : o.material ? [o.material] : []) as THREE.MeshStandardMaterial[];
    for (const mat of mats) {
      if (!mat || !("color" in mat)) continue;
      d.mediaFinish?.(mat);
      d.shiftFinish?.(mat, fit);
      d.trimFinish?.(mat, fit, bodyPaintHex);
      d.dashboardFinish?.(mat, fit);
      d.controlFinish?.(mat);
      d.steerFinish?.(mat, fit);
      d.stalkFinish?.(mat, fit);
      d.mirrorFinish?.(mat);
      d.storageFinish?.(mat, fit, bodyPaintHex);
    }
    d.finish981?.(true, fit);
  });
  calibrate991SharedPbr(root, fit);
  // Keep PCM 3.1 touchscreen glass deep glossy off-state black (boxster-primary.glb has
  // emissiveFactor=[0.35,0.35,0.35] which otherwise makes the screen glow uniform light grey!)
  root.traverse((o) => {
    if (!(o instanceof THREE.Mesh) || o.name !== `${C}091__01`) return;
    const mats = (Array.isArray(o.material) ? o.material : o.material ? [o.material] : []) as THREE.MeshStandardMaterial[];
    for (const mat of mats) {
      if (!mat || !("color" in mat)) continue;
      mat.emissiveMap = null;
      mat.emissive.setHex(0x000000);
      mat.emissiveIntensity = 0;
      mat.color.set("#B0B6BC");
      mat.roughness = 0.18;
      mat.metalness = 0.04;
      mat.envMapIntensity = 0.16;
      mat.needsUpdate = true;
    }
  });
}

let cachedHazardLockTex: THREE.CanvasTexture | null = null;
function getHazardLock991Texture(): THREE.CanvasTexture | null {
  if (cachedHazardLockTex) return cachedHazardLockTex;
  if (typeof document === "undefined") return null;
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 256;
  const ctx = c.getContext("2d");
  if (!ctx) return null;

  // Satin dark-charcoal OEM switch cap finish matching 991.1 center console switches (img_030.jpg)
  ctx.fillStyle = "#1B1C20";
  ctx.fillRect(0, 0, 512, 256);

  // Subtle recessed vertical parting seam between Left (Hazard) and Right (Door Lock) rockers
  ctx.fillStyle = "#0B0C0E";
  ctx.fillRect(253, 8, 6, 240);
  ctx.fillStyle = "#2E3036";
  ctx.fillRect(251, 8, 2, 240);
  ctx.fillRect(259, 8, 2, 240);

  // Left half (driver side, +X): crisp Porsche double-triangle red Hazard Warning icon
  ctx.strokeStyle = "#F02E26";
  ctx.lineJoin = "round";
  ctx.lineCap = "round";
  ctx.lineWidth = 10;
  ctx.beginPath();
  ctx.moveTo(132, 62);
  ctx.lineTo(192, 184);
  ctx.lineTo(72, 184);
  ctx.closePath();
  ctx.stroke();

  ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.moveTo(132, 95);
  ctx.lineTo(166, 166);
  ctx.lineTo(98, 166);
  ctx.closePath();
  ctx.stroke();

  // Right half (passenger side, -X): crisp white Central Door Lock padlock + status LED bar
  ctx.strokeStyle = "#ECEEF2";
  ctx.fillStyle = "#ECEEF2";
  ctx.lineWidth = 9;
  ctx.beginPath();
  ctx.arc(364, 102, 23, Math.PI, Math.PI * 2);
  ctx.lineTo(387, 126);
  ctx.moveTo(341, 102);
  ctx.lineTo(341, 126);
  ctx.stroke();

  ctx.beginPath();
  ctx.roundRect(327, 123, 74, 60, 8);
  ctx.fill();
  ctx.fillStyle = "#1B1C20";
  ctx.beginPath();
  ctx.arc(364, 146, 8, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillRect(360, 148, 8, 20);

  // Subtle horizontal central-lock indicator LED slit beside padlock (img_030.jpg)
  ctx.fillStyle = "#D45836";
  ctx.beginPath();
  ctx.roundRect(418, 122, 24, 9, 4);
  ctx.fill();

  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  t.needsUpdate = true;
  cachedHazardLockTex = t;
  return t;
}

/**
 * Build the 991.1-specific center console Hazard Warning / Central Door-Lock twin switch module
 * (991.613.330.01A05) seated flush inside the recessed console pocket below the PDK shifter gate
 * (`X=[-0.025, 0.025], Z=[0.130, 0.153]`, per real photo img_030.jpg).
 * On 981 this switch sits up on the upper dash, leaving the lower console pocket open until filled.
 */
function buildHazardLockSwitch991(): THREE.Group {
  const grp = new THREE.Group();
  grp.name = "Shared991__hazard_lock_switch_991";

  // Exact right-handed basis aligned with Shift981__gate slope (dY/dZ = 0.223):
  // xAxis = (-1,0,0) [driver-right], yAxis = (0,0.218,0.976) [fwd/up], zAxis = (0,0.976,-0.218) [normal toward cabin]
  const basis = new THREE.Matrix4().makeBasis(
    new THREE.Vector3(-1, 0, 0),
    new THREE.Vector3(0, 0.218, 0.976),
    new THREE.Vector3(0, 0.976, -0.218),
  );
  basis.setPosition(0, 0.5718, 0.1415);
  grp.applyMatrix4(basis);

  const mkRoundedRect = (w: number, h: number, r: number) => {
    const s = new THREE.Shape();
    const a = w / 2 - r;
    const b = h / 2 - r;
    s.moveTo(a, -h / 2);
    s.absarc(a, -b, r, -Math.PI / 2, 0, false);
    s.absarc(a, b, r, 0, Math.PI / 2, false);
    s.absarc(-a, b, r, Math.PI / 2, Math.PI, false);
    s.absarc(-a, -b, r, Math.PI, Math.PI * 1.5, false);
    return s;
  };

  // 1. Flush dark pocket housing bezel sealing the entire recess opening (54 x 24 mm)
  const bezelGeo = new THREE.ExtrudeGeometry(mkRoundedRect(0.054, 0.0235, 0.0032), {
    depth: 0.0055,
    curveSegments: 8,
    bevelEnabled: true,
    bevelThickness: 0.0006,
    bevelSize: 0.0005,
    bevelSegments: 2,
  });
  bezelGeo.translate(0, 0, -0.0046);
  const bezelMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color("#111215"),
    roughness: 0.42,
    metalness: 0.06,
    envMapIntensity: 0.16,
  });
  const bezelMesh = new THREE.Mesh(bezelGeo, bezelMat);
  bezelMesh.name = "HazardLock991__bezel";
  bezelMesh.userData.garagePartName = "Shared991__console_switches";
  bezelMesh.userData.assemblyId = "pm991-int-console";
  bezelMesh.userData.preserveGarageMaterial = true;
  grp.add(bezelMesh);

  // 2. Beveled twin-rocker switch body rising cleanly proud inside the bezel (48 x 19 mm)
  const capGeo = new THREE.ExtrudeGeometry(mkRoundedRect(0.0485, 0.0190, 0.0024), {
    depth: 0.0022,
    curveSegments: 8,
    bevelEnabled: true,
    bevelThickness: 0.0007,
    bevelSize: 0.0007,
    bevelSegments: 3,
  });
  capGeo.translate(0, 0, -0.0002);
  const capMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color("#1B1C20"),
    roughness: 0.50,
    metalness: 0.05,
    envMapIntensity: 0.18,
  });
  const capMesh = new THREE.Mesh(capGeo, capMat);
  capMesh.name = "HazardLock991__rocker";
  capMesh.userData.garagePartName = "Shared991__console_switches";
  capMesh.userData.assemblyId = "pm991-int-console";
  capMesh.userData.preserveGarageMaterial = true;
  grp.add(capMesh);

  // 3. Silkscreened top switch graphic face (red double-triangle hazard + white padlock + LED)
  const tex = getHazardLock991Texture();
  const faceGeo = new THREE.PlaneGeometry(0.0470, 0.0176);
  faceGeo.translate(0, 0, 0.00285);
  const faceMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color("#FFFFFF"),
    map: tex,
    emissive: new THREE.Color("#2A0808"),
    emissiveMap: tex,
    emissiveIntensity: 0.25,
    roughness: 0.44,
    metalness: 0.04,
    envMapIntensity: 0.14,
  });
  const faceMesh = new THREE.Mesh(faceGeo, faceMat);
  faceMesh.name = "HazardLock991__icons";
  faceMesh.userData.garagePartName = "Shared991__console_switches";
  faceMesh.userData.assemblyId = "pm991-int-console";
  faceMesh.userData.preserveGarageMaterial = true;
  grp.add(faceMesh);

  return grp;
}

export type SharedInterior991Rig = {
  groups: Record<Shared991InteriorLayerId, THREE.Group>;
  updateInterior: (
    interiorSpec: string | null | undefined,
    bodyPaintHex: string | null | undefined,
    bases?: Map<string, { color: THREE.Color; metalness: number; roughness: number }>,
  ) => void;
  dispose: () => void;
};

/**
 * Assemble all 4 verified 981 <-> 991.1 shared interior assemblies directly from the
 * full-resolution 981 museum-grade assets (boxster-primary.glb, shift-981-pdk.glb,
 * door-981-left.glb, petka-models/807-000.glb) with 100% preserved UVs, high-res
 * silkscreened PCM/AC/PDK/switch/stalk/headlight-dial textures, WM 682019 PR 583
 * smoker ashtray, PR 682 Burmester aluminum door grilles, BR/970 leather micro-grain
 * & contrast stitching, and CAD-rebuilt 991.* frunk covers — strictly excluding all
 * 981-only geometry and aligned 1:1 into 991.1 Carrera S Car Space.
 */
export async function buildSharedInterior991Rig(opts: {
  loadGlb: (rel: string, clone?: boolean) => Promise<THREE.Group>;
  interiorSpec: string | null | undefined;
  bodyPaintHex: string | null | undefined;
  invalidate: () => void;
}): Promise<SharedInterior991Rig> {
  const { loadGlb, invalidate } = opts;
  let currentSpec = opts.interiorSpec ?? "BR";
  let currentPaint = opts.bodyPaintHex ?? "#BFC4CA";
  const fit = build991SharedFit(currentSpec);

  // Load all source assets in parallel (981 high-res shared meshes + 991.1 Blender seat augment & glass-fitted door seals)
  const [boxster, shiftPdk, steerParts, doorDetails, seatAug991, doorSeals991] = await Promise.all([
    loadGlb(BOXSTER_PRIMARY_REL, true),
    loadGlb(selectorUrl, true),
    loadGlb(steerUrl, true),
    loadGlb(leftDoorUrl, true),
    loadGlb(SEAT_AUGMENT_991_REL, true).catch(() => null),
    loadGlb(DOOR_SEALS_991_REL, true).catch(() => null),
  ]);

  // ─── 1. Run full 981 detail pipeline at 981 native origin (0, 0, 0) ────────
  const rig = new THREE.Group();
  rig.name = "shared-interior-991-source-rig";
  rig.add(boxster);
  rig.updateMatrixWorld(true);

  // Split & refine front seat bolsters, shoulders, hardware, locks & belt anchor caps
  prepareBeltCaps(boxster);
  prepareSeatBelts(boxster, () => false);
  prepareSeatLocks(boxster, [], () => false);
  splitSeatShoulders(boxster, [], () => false);
  splitSeatCovers(boxster, [], () => false);
  prepareSeatHardware(boxster, () => false, fit.powerSeat);

  // Clone materials so reviewed-interior & per-part finishes never mutate shared cache
  boxster.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh || !m.material) return;
    m.material = Array.isArray(m.material)
      ? m.material.map((mat) => mat.clone())
      : m.material.clone();
  });

  // Run all verified shared 981 detail builders
  const updateMedia = prepareMedia(rig);
  const updateShift = prepareShift(rig, shiftPdk);
  splitFootCovers(rig);
  prepareDashboard(rig, () => false);
  prepareControls(rig);
  prepareSteer(rig, steerParts);
  prepareStalks(rig, () => false);
  prepareMirror(rig);
  const trimCtrl = prepareTrim(rig);
  const updateStorage = prepareStorage(rig);
  prepareAshtray(rig);
  fitDoorDetails(rig, doorDetails);
  prepareDoors(rig, doorDetails);

  // Apply 981 reviewed BR/970 leather micro-grain + contrast stitching + metallic trims
  const reviewOwner = {};
  const applyReviewAndFinishes = (
    spec: string | null | undefined,
    paintHex: string | null | undefined,
  ) => {
    const f = build991SharedFit(spec);
    applyReviewedInteriorMaterials(rig, spec || "BR", [], reviewOwner, undefined, f);
    updateMedia?.(f);
    updateShift?.(f);
    trimCtrl?.update(f);
    updateStorage?.(f);
    applyAll981Finishes(rig, f, paintHex);
  };
  applyReviewAndFinishes(currentSpec, currentPaint);

  // Trigger a redraw shortly after console-981-v19.png icon sheet finishes async decoding
  const iconTimer = window.setTimeout(() => {
    invalidate();
  }, 180);

  // ─── 2. Route strictly whitelisted 981<->991.1 shared meshes into 3 groups ─
  rig.updateMatrixWorld(true);
  const groups: Record<Shared991InteriorLayerId, THREE.Group> = {
    "pm991-int-console": new THREE.Group(),
    "pm991-int-doors": new THREE.Group(),
    "pm991-int-seats": new THREE.Group(),
  };
  groups["pm991-int-console"].name = "shared-console-991-hq";
  groups["pm991-int-doors"].name = "shared-doors-991-hq";
  groups["pm991-int-seats"].name = "shared-seats-991-hq";

  const cabinShift = new THREE.Matrix4().makeTranslation(
    CABIN_OFFSET.x,
    CABIN_OFFSET.y,
    CABIN_OFFSET.z,
  );
  const keptMeshes: Array<{
    mesh: THREE.Mesh;
    layerId: Shared991InteriorLayerId;
    subpartName: string;
    worldMat: THREE.Matrix4;
  }> = [];
  const droppedMeshes: THREE.Mesh[] = [];

  rig.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    const route = classifySharedMesh(o, fit);
    if (!route) {
      droppedMeshes.push(o);
      return;
    }
    keptMeshes.push({
      mesh: o,
      layerId: route.layerId,
      subpartName: route.subpartName,
      worldMat: cabinShift.clone().multiply(o.matrixWorld),
    });
  });

  // Reparent kept meshes into their clean 991.1 Car Space assembly groups while preserving
  // original mesh.name (so reviewed-interior-materials can still live-update colors if changed!)
  // and setting garagePartName = "Shared991__..." for 100% OEM subpart pick & highlight fidelity.
  for (const item of keptMeshes) {
    const { mesh, layerId, subpartName, worldMat } = item;
    mesh.removeFromParent();
    const pos = new THREE.Vector3();
    const quat = new THREE.Quaternion();
    const scl = new THREE.Vector3();
    worldMat.decompose(pos, quat, scl);
    mesh.position.copy(pos);
    mesh.quaternion.copy(quat);
    mesh.scale.copy(scl);
    mesh.matrixAutoUpdate = true;
    mesh.visible = true;

    // Keep 981 finish callbacks intact on kept meshes (some reference sibling meshes'
    // userData.dashboardFinish / shiftFinish) while stripping 981-only routing & visibility flags.
    delete mesh.userData.hingeRef;
    delete mesh.userData.exteriorGrille;
    delete mesh.userData.ghost;
    delete mesh.userData.doorDetail;
    delete mesh.userData.door981;
    delete mesh.userData.doorPaint;
    delete mesh.userData.steerFinish;
    delete mesh.userData.steerVisible;
    mesh.userData.garagePartName = subpartName;
    mesh.userData.assemblyId = layerId;
    mesh.userData.preserveGarageMaterial = true;
    mesh.layers.set(0);

    groups[layerId].add(mesh);
    // Offset 14-way chrome seat switch cluster 3.2 mm outboard so every button & lumbar ring reads crisp & proud
    if (
      mesh.name.endsWith("__powerSwitch") ||
      mesh.name.endsWith("__powerSwitch__trim") ||
      mesh.name.endsWith("__powerSwitch__base")
    ) {
      const isLeftSeat = mesh.name.includes("leftSeat__");
      mesh.position.x += isLeftSeat ? 0.0032 : -0.0032;
    }
    if (mesh.name === `${D}079__part_06`) {
      trimForwardBackingTriangles(mesh, 0.585);
    }
  }

  // Mount 991.1 14-Way Power Sport Seat Blender augmentation kit (backrest silver coat hooks,
  // contoured rear map-pocket pouches, front thigh-bolster welt & floor-mounted C-rails/3 motors/ECU)
  if (seatAug991) {
    seatAug991.updateMatrixWorld(true);
    const augMeshes: THREE.Mesh[] = [];
    seatAug991.traverse((o) => {
      if (o instanceof THREE.Mesh) augMeshes.push(o);
    });
    for (const m of augMeshes) {
      const isLeft = `${m.name} ${m.parent?.name ?? ""}`.includes("_left");
      const worldMat = m.matrixWorld.clone();
      m.removeFromParent();
      const p = new THREE.Vector3();
      const q = new THREE.Quaternion();
      const s = new THREE.Vector3();
      worldMat.decompose(p, q, s);
      m.position.copy(p);
      m.quaternion.copy(q);
      m.scale.copy(s);
      m.matrixAutoUpdate = true;
      m.userData.garagePartName = isLeft ? "Shared991__front_seat_left" : "Shared991__front_seat_right";
      m.userData.assemblyId = "pm991-int-seats";
      m.userData.preserveGarageMaterial = true;
      m.userData.is991SeatAugment = true;
      groups["pm991-int-seats"].add(m);
    }
    apply991CustomInteriorColors(groups["pm991-int-seats"], currentSpec);
  }

  // Mount 991.1 Coupe glass-fitted door-mounted inner window beltline scrapers & perimeter seals
  // (991.537.377.02 Left / 378.02 Right) directly onto pm991-int-doors so hiding a door hides its seal!
  if (doorSeals991) {
    doorSeals991.updateMatrixWorld(true);
    const sealMeshes: THREE.Mesh[] = [];
    doorSeals991.traverse((o) => {
      if (o instanceof THREE.Mesh) sealMeshes.push(o);
    });
    for (const m of sealMeshes) {
      const isLeft = `${m.name} ${m.parent?.name ?? ""}`.includes("_left");
      const worldMat = m.matrixWorld.clone();
      m.removeFromParent();
      const p = new THREE.Vector3();
      const q = new THREE.Quaternion();
      const s = new THREE.Vector3();
      worldMat.decompose(p, q, s);
      m.position.copy(p);
      m.quaternion.copy(q);
      m.scale.copy(s);
      m.matrixAutoUpdate = true;
      m.userData.garagePartName = isLeft ? "Shared991__door_panel_left" : "Shared991__door_panel_right";
      m.userData.assemblyId = "pm991-int-doors";
      m.userData.preserveGarageMaterial = true;
      m.userData.is991DoorSeal = true;
      groups["pm991-int-doors"].add(m);
    }
    apply991CustomInteriorColors(groups["pm991-int-doors"], currentSpec);
  }

  // Mount the 991.1 center console Hazard Warning / Central Door-Lock switch (991.613.330.01A05)
  // directly inside the console recess below the PDK shifter gate (img_030.jpg)
  groups["pm991-int-console"].add(buildHazardLockSwitch991());

  // Dispose all excluded 981-only meshes (3-dial cluster, 981 upper dash, vents, exterior, etc.)
  for (const drop of droppedMeshes) {
    drop.removeFromParent();
    disposeTempObject(drop);
  }

  return {
    groups,
    updateInterior(nextSpec, nextPaint, bases) {
      const s = nextSpec ?? "BR";
      const p = nextPaint ?? "#BFC4CA";
      if (s === currentSpec && p === currentPaint) return;
      currentSpec = s;
      currentPaint = p;
      const f = build991SharedFit(s);
      updateMedia?.(f);
      updateShift?.(f);
      trimCtrl?.update(f);
      updateStorage?.(f);
      for (const id of ["pm991-int-console", "pm991-int-doors", "pm991-int-seats"] as const) {
        applyReviewedInteriorMaterials(groups[id], s, [], reviewOwner, undefined, f);
        groups[id].traverse((o) => {
          if (!(o instanceof THREE.Mesh)) return;
          const d = o.userData;
          const mats = (Array.isArray(o.material) ? o.material : o.material ? [o.material] : []) as THREE.MeshStandardMaterial[];
          for (const mat of mats) {
            if (!mat || !("color" in mat)) continue;
            try { d.mediaFinish?.(mat); } catch { /* dropped 981 sibling */ }
            try { d.shiftFinish?.(mat, f); } catch { /* dropped 981 sibling */ }
            try { d.trimFinish?.(mat, f, p); } catch { /* dropped 981 sibling */ }
            try { d.dashboardFinish?.(mat, f); } catch { /* dropped 981 sibling */ }
            try { d.controlFinish?.(mat); } catch { /* dropped 981 sibling */ }
            try { d.stalkFinish?.(mat, f); } catch { /* dropped 981 sibling */ }
            try { d.mirrorFinish?.(mat); } catch { /* dropped 981 sibling */ }
            try { d.storageFinish?.(mat, f, p); } catch { /* dropped 981 sibling */ }
          }
          try { d.finish981?.(true, f); } catch { /* dropped 981 sibling */ }
        });
        calibrate991SharedPbr(groups[id], f, bases);
        if (id === "pm991-int-seats" || id === "pm991-int-doors") {
          apply991CustomInteriorColors(groups[id], s, bases);
        }
      }
      invalidate();
    },
    dispose() {
      window.clearTimeout(iconTimer);
    },
  };
}
