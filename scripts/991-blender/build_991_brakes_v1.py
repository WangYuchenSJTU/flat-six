# -*- coding: utf-8 -*-
"""Build 2012/2013 Porsche 911 Carrera S (991.1, LHD) Complete Brake Booster, Tandem Master Cylinder,
Fluid Reservoir, Bosch PSM/ABS Hydraulic Control Unit & Four-Wheel Hydraulic/Vacuum Lines (v1 Ref-Fit).

6 FlatSix-selectable OEM-bound objects in exact 1:1 991.1 Car Space via `cp(x, y_up, z_fwd)`:
  1. `Brake991__vacuum_booster`        (991.355.125.28) : Tandem black stamped-steel vacuum brake booster drum,
                                                          rolled crimp flange, 4 brass firewall studs, accordion rubber
                                                          pushrod boot, clevis fork & front vacuum check valve.
  2. `Brake991__master_cylinder`       (991.355.130.29) : Ribbed cast-aluminum tandem brake master cylinder bolted to
                                                          booster front face w/ twin M12x1 hydraulic outlet ports.
  3. `Brake991__fluid_reservoir`       (991.355.013.02) : Translucent milky-white multi-chamber brake fluid reservoir,
                                                          black threaded cap w/ yellow center seal, level sensor & nipple.
  4. `Brake991__psm_abs_hydraulic_unit`(991.355.955.01) : Bosch 9.0 PSM/ABS machined aluminum valve block, black pump
                                                          motor, ECU harness header & primary feed hardlines from MC.
  5. `Brake991__vacuum_line_front`     (991.355.577.10) : Formed PA12 brake-booster vacuum line w/ inline check valve
                                                          routing through center tunnel toward MA1.03 rear vacuum pump.
  6. `Brake991__hydraulic_hardlines`   (991.355.171.00) : 4 formed steel/CuNi brake hardlines routing from PSM/ABS unit
                                                          to FL/FR/RL/RR wheel-well flex-hose junctions (0 BVH clash!).

CLI usage:
  blender.exe -b --factory-startup --python build_991_brakes_v1.py -- <round_tag> <audit|fit|fitfast|all>
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from chassis991_lib import (
    MAT_BRASS,
    MAT_CAST_ALU,
    MAT_COMPOSITE,
    MAT_DARK_STEEL,
    MAT_FORGED_ALU,
    MAT_HARDWARE,
    MAT_RUBBER,
    MAT_STAINLESS,
    TAU,
    _make_oem_mat,
    add_bellows_c,
    add_bolt_c,
    add_cyl,
    add_lathe_c,
    add_rbox,
    add_tube_c,
    build_oem_materials,
    cd,
    cmat,
    cp,
    finalize_part,
)
from stage3_common import (
    FLAT_SIX_991_DIR,
    STAGE2_ROOT,
    STAGE3_ROOT,
    audit_assembly,
    bake_export_and_render_7views,
    build_7view_fit_specs,
    compose_round_sheet,
    fit_views,
    gather_verts,
    setup_stage,
)

SLUG = "10_brake_booster_abs"
REFS_DIR = STAGE2_ROOT / SLUG / "refs"
OUT_DIR = STAGE3_ROOT / SLUG
EXPORT_GLB = FLAT_SIX_991_DIR / "brakes-991.glb"
EXPORT_BLEND = BENCH_DIR / "brakes-991-v1.blend"

# Custom material indices appended after build_oem_materials() (0..11)
MAT_BOOSTER_BLACK = 12   # Brushed zinc-plated / raw stamped-aluminum tandem brake booster drum (991.1 OEM silver!)
MAT_RES_MILKY = 13       # Translucent milky-white polypropylene brake fluid reservoir
MAT_CAP_YELLOW = 14      # Porsche bright yellow brake-fluid screw cap (full yellow OEM cap!)
MAT_PA66_CAP = 15        # Matte black PA66 sensor plug & vacuum check valve
MAT_BRAKE_LINE = 16      # Greenish-grey/dark coated steel brake hardline

# =============================================================================
# PARAMETRIC SPECIFICATION (1:1 991.1 Car Space metres; calibrated to verified
# LHD BIW firewall booster mounting pad center (X=+0.300, Y=+0.710, Z=0.968)
# directly beneath driver wiper linkage & 28mm below sloped exterior hood!)
# Proportions measured from 10_brake_booster_abs/refs/split_manifest.json:
#   rear 222x299 (H/D = 1.347), side 334x301 (L/D = 1.505)
# =============================================================================
P = {
    # Booster drum center in 991.1 Car Space (+X=Left/Driver, +Y=Up, +Z=Front)
    # Rearward & higher (cy=0.710, cz=1.026) so booster drum rear face seats flush against
    # the BIW firewall 4-bolt booster plate (Z=0.968), tucked right under driver wiper arm,
    # while reservoir cap top (Y=0.874 at Z=1.14) sits 26mm BELOW exterior hood (Y_hood=0.900)!
    "cx": 0.300,
    "cy": 0.710,
    "cz": 1.026,

    # Booster drum dimensions (Pareto midpoint of R1/R2 7-view diffs: Dia = 218 mm, Thickness = 94 mm)
    "drum_r": 0.109,      # Radius 109 mm -> Y = [0.601, 0.819] (cleanly > steering boot 0.588 & tucked under wiper!)
    "drum_hz": 0.047,     # Half-thickness 47 mm -> drum Z = [0.979, 1.073] (flush ahead of BIW firewall Z=0.968!)

    # Rear firewall pushrod boot + clevis (-Z from drum rear face; trimmed flush in Car-Space export)
    "boot_len": 0.046,
    "clevis_len": 0.031,

    # Cast-aluminum tandem master cylinder (+Z forward from drum front face)
    "mc_len": 0.138,
    "mc_r": 0.0242,

    # Translucent milky-white brake fluid reservoir (+Y atop master cylinder, snug OEM height)
    "res_y0": 0.040,
    "res_h": 0.090,
    "res_hx": 0.044,
    "res_z0": 0.030,
    "res_z1": 0.156,

    # Bosch PSM/ABS Hydraulic Control Unit (LHD frunk cowl bay right ahead of battery cross-bar, clear above fuel pump!)
    "abs_cx": 0.105,
    "abs_cy": 0.642,
    "abs_cz": 1.320,
}


def build_brake_materials():
    """Return 12 standard OEM materials + 5 calibrated brake-system materials."""
    mats = build_oem_materials()
    mats.extend([
        # 12: Brushed raw stamped aluminum / zinc-silver OEM 991.1 TRW tandem brake booster shell
        _make_oem_mat("Brake991_BoosterSilver", (0.52, 0.54, 0.56), (0.66, 0.68, 0.70), 0.84, 0.26, 0.38, 180.0, 0.03, 0.58),
        # 13: Translucent milky-white polypropylene reservoir tank (soft warm ivory-white, not sterile)
        _make_oem_mat("Brake991_ReservoirWhite", (0.76, 0.75, 0.69), (0.86, 0.85, 0.79), 0.0, 0.26, 0.36, 160.0, 0.02, 0.52),
        # 14: Porsche bright yellow reservoir cap (authentic 991.1 DOT4 yellow screw cap!)
        _make_oem_mat("Brake991_CapYellow", (0.88, 0.72, 0.04), (0.96, 0.82, 0.08), 0.02, 0.26, 0.36, 120.0, 0.02, 0.55),
        # 15: Matte charcoal PA66 sensor housing & vacuum check valve
        _make_oem_mat("Brake991_PA66", (0.022, 0.023, 0.026), (0.036, 0.038, 0.042), 0.02, 0.42, 0.52, 220.0, 0.04, 0.46),
        # 16: Olive-grey zinc-coated steel hydraulic brake hardline
        _make_oem_mat("Brake991_Hardline", (0.28, 0.31, 0.29), (0.40, 0.43, 0.41), 0.76, 0.30, 0.42, 200.0, 0.04, 0.54),
    ])
    return mats


def _c(dx: float, dy: float, dz: float) -> Vector:
    return cp(P["cx"] + dx, P["cy"] + dy, P["cz"] + dz)


def _cm(dx: float, dy: float, dz: float, x_dir=(1, 0, 0), y_dir=(0, 1, 0)) -> Matrix:
    return cmat((P["cx"] + dx, P["cy"] + dy, P["cz"] + dz), x_dir, y_dir)


def build_vacuum_booster(mats, flush_firewall: bool = True):
    """Object 1: Brake991__vacuum_booster (991.355.125.28) — Real-photo-calibrated TRW brushed
    stamped-aluminum tandem vacuum brake booster drum (`oem_991_355_125_28_booster_reservoir_01..05`):
      - Two deep concentric tandem step flutes on front shell + prominent outer rolled crimp bead
      - Sculpted front-left recessed vacuum check-valve pocket w/ thick black EPDM grommet
      - Flush firewall EPDM gasket + 4 brass studs (Car Space) or full ball-end pushrod (standalone)."""
    bm = bmesh.new()
    R = P["drum_r"]
    hz = P["drum_hz"]

    # 1. Authentic TRW 991.1 brushed silver tandem booster shell with TWO crisp concentric step grooves
    #    and outer rolled crimp seam bead (calibrated directly to oem_991_355_125_28_booster_01..05!)
    prof = [
        (0.001,    -hz),
        (R * 0.44, -hz),
        (R * 0.70, -hz + 0.004),
        (R * 0.90, -hz + 0.015),
        (R * 0.97, -hz + 0.028),
        (R * 0.99, -0.009),
        (R * 1.036, -0.005),      # Rolled crimp seam bead around equator
        (R * 1.036,  0.004),
        (R * 0.995,  0.008),
        (R * 0.985,  0.018),      # First tandem step ridge
        (R * 0.935,  0.021),      # Concentric groove #1 (seen clearly in step_24_shot_2 & step_40_shot_2!)
        (R * 0.955,  0.028),
        (R * 0.910,  hz - 0.013), # Concentric shoulder #2
        (R * 0.740,  hz - 0.005),
        (R * 0.480,  hz - 0.002),
        (R * 0.360,  hz),
        (0.001,      hz),
    ]
    add_lathe_c(bm, prof, _c(0.0, 0.0, 0.0), cd(0, 0, 1), MAT_BOOSTER_BLACK, nseg=64, cap0=True, cap1=True)

    # 2. Rear firewall seal collar (+ full ball-end pushrod boot/studs in standalone mode)
    z_rear = -hz
    if flush_firewall:
        add_cyl(bm, _c(0.0, 0.0, z_rear + 0.004), _c(0.0, 0.0, z_rear - 0.0065), 0.056, 0.056, MAT_RUBBER, nseg=36)
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                add_cyl(bm, _c(sx * 0.036, sy * 0.038, z_rear + 0.002), _c(sx * 0.036, sy * 0.038, z_rear - 0.0065),
                        0.0072, 0.0072, MAT_BRASS, nseg=6)
    else:
        add_cyl(bm, _c(0.0, 0.0, z_rear + 0.004), _c(0.0, 0.0, z_rear - 0.008), 0.032, 0.028, MAT_BOOSTER_BLACK, nseg=32)
        boot_prof = [(0.014, 0.0), (0.025, 0.0)]
        n_pleats = 5
        blen = P["boot_len"] - 0.006
        for k in range(n_pleats):
            z_mid = blen * (k + 0.5) / n_pleats
            z1 = blen * (k + 1.0) / n_pleats
            taper = 1.0 - 0.20 * (k / n_pleats)
            boot_prof.append((0.0255 * taper, z_mid))
            boot_prof.append((0.0160 * taper, z1))
        boot_prof.append((0.011, blen))
        add_lathe_c(bm, boot_prof, _c(0.0, 0.0, z_rear - 0.006), cd(0, 0, -1), MAT_RUBBER, nseg=28, cap0=True, cap1=True)
        z_rod0 = z_rear - P["boot_len"] + 0.003
        z_rod1 = z_rear - P["boot_len"] - 0.034
        add_cyl(bm, _c(0.0, 0.0, z_rod0), _c(0.0, 0.0, z_rod1), 0.0048, 0.0048, MAT_STAINLESS, nseg=18)
        # Authentic spherical ball-joint pedal pushrod tip (step_24_shot_2 & step_40_shot_1!)
        add_cyl(bm, _c(0.0, 0.0, z_rod1 + 0.004), _c(0.0, 0.0, z_rod1 - 0.006), 0.0072, 0.0068, MAT_STAINLESS, nseg=18)
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                add_cyl(bm, _c(sx * 0.036, sy * 0.038, z_rear + 0.004), _c(sx * 0.036, sy * 0.038, z_rear - 0.032),
                        0.0042, 0.0038, MAT_BRASS, nseg=12)
                add_cyl(bm, _c(sx * 0.036, sy * 0.038, z_rear + 0.002), _c(sx * 0.036, sy * 0.038, z_rear - 0.005),
                        0.0072, 0.0072, MAT_BRASS, nseg=6)

    # 3. Sculpted embossed front-left vacuum check-valve boss & thick black EPDM grommet (step_24_shot_2!)
    vx, vy, vz = 0.060, -0.012, hz - 0.006
    add_cyl(bm, _c(vx, vy, vz - 0.010), _c(vx, vy, vz + 0.006), 0.020, 0.016, MAT_BOOSTER_BLACK, nseg=24)
    add_cyl(bm, _c(vx, vy, vz + 0.002), _c(vx, vy, vz + 0.014), 0.0135, 0.0128, MAT_RUBBER, nseg=22)
    add_cyl(bm, _c(vx, vy, vz + 0.011), _c(vx + 0.016, vy + 0.022, vz + 0.024), 0.0062, 0.0052, MAT_PA66_CAP, nseg=16)

    return finalize_part("Brake991__vacuum_booster", bm, mats, sharp_deg=44.0)


def build_master_cylinder(mats):
    """Object 2: Brake991__master_cylinder (991.355.130.29) — Cast-aluminum tandem brake master cylinder bolted
    horizontally onto the booster front face with twin diagonal mounting ears, brass flange nuts, stiffening ribs,
    and twin M12x1 hydraulic brake-line outlet ports."""
    bm = bmesh.new()
    zf = P["drum_hz"]
    mc_l = P["mc_len"]
    mc_r = P["mc_r"]

    # 1. Rear diamond mounting flange bolted onto booster front face (diagonal ears at ±135 deg, matches 02_front!)
    ang = math.radians(38.0)
    x_ax = (math.cos(ang), math.sin(ang), 0.0)
    y_ax = (-math.sin(ang), math.cos(ang), 0.0)
    add_rbox(bm, 0.052, 0.0085, 0.024, 0.004, _cm(0.0, 0.0, zf + 0.006, x_ax, y_ax), MAT_CAST_ALU, cuts=2)
    # Twin brass flange mounting nuts + protruding studs
    for s in (-1.0, 1.0):
        ex = s * 0.040 * math.cos(ang)
        ey = s * 0.040 * math.sin(ang)
        add_cyl(bm, _c(ex, ey, zf - 0.004), _c(ex, ey, zf + 0.016), 0.0105, 0.0105, MAT_CAST_ALU, nseg=18)
        add_cyl(bm, _c(ex, ey, zf + 0.015), _c(ex, ey, zf + 0.022), 0.0078, 0.0078, MAT_BRASS, nseg=6)
        add_cyl(bm, _c(ex, ey, zf + 0.021), _c(ex, ey, zf + 0.026), 0.0042, 0.0042, MAT_BRASS, nseg=12)

    # 2. Stepped cast-aluminum cylindrical tandem master cylinder barrel extending forward (+Z)
    add_lathe_c(
        bm,
        [
            (0.001, 0.0),
            (mc_r * 1.18, 0.0),
            (mc_r * 1.15, 0.018),
            (mc_r * 0.96, 0.024),
            (mc_r * 0.96, mc_l * 0.52),
            (mc_r * 1.04, mc_l * 0.56),
            (mc_r * 1.04, mc_l * 0.72),
            (mc_r * 0.94, mc_l * 0.76),
            (mc_r * 0.94, mc_l - 0.006),
            (mc_r * 0.80, mc_l),
            (0.001, mc_l),
        ],
        _c(0.0, 0.0, zf), cd(0, 0, 1), MAT_CAST_ALU, nseg=32, cap0=True, cap1=True,
    )

    # Cast longitudinal & circumferential stiffening ribs along master cylinder belly & sides (seen in 06_bottom!)
    for ry in (-mc_r * 0.96, 0.0):
        add_rbox(bm, 0.0055, mc_l * 0.44, 0.0055, 0.0015, _cm(0.0, ry, zf + mc_l * 0.52), MAT_CAST_ALU, cuts=1)
    for rz in (0.036, 0.068, 0.098):
        add_cyl(bm, _c(0.0, 0.0, zf + rz - 0.003), _c(0.0, 0.0, zf + rz + 0.003), mc_r * 1.08, mc_r * 1.08, MAT_CAST_ALU, nseg=24)

    # 3. Two vertical cast feed-port bosses on top of master cylinder + black rubber grommets (970.355.922.00)
    for fz in (0.044, 0.088):
        add_cyl(bm, _c(0.0, 0.010, zf + fz), _c(0.0, 0.036, zf + fz), 0.0145, 0.0135, MAT_CAST_ALU, nseg=20)
        add_cyl(bm, _c(0.0, 0.033, zf + fz), _c(0.0, 0.043, zf + fz), 0.0155, 0.0148, MAT_RUBBER, nseg=20)

    # 4. Twin threaded M12x1 side hydraulic brake-line outlet bosses (protruding toward -X inboard, seen in 00_hero & 04_right!)
    for pz in (0.052, 0.104):
        add_cyl(bm, _c(-0.012, -0.004, zf + pz), _c(-0.036, -0.004, zf + pz), 0.0125, 0.0110, MAT_CAST_ALU, nseg=18)
        add_cyl(bm, _c(-0.034, -0.004, zf + pz), _c(-0.038, -0.004, zf + pz), 0.0062, 0.0062, MAT_DARK_STEEL, nseg=14)
    # Front-top bleed / secondary plug boss near master cylinder nose (seen in 00_hero, 03_left, 05_top!)
    add_cyl(bm, _c(0.0, 0.014, zf + 0.114), _c(0.0, 0.035, zf + 0.114), 0.0115, 0.0105, MAT_CAST_ALU, nseg=18)
    add_cyl(bm, _c(0.0, 0.032, zf + 0.114), _c(0.0, 0.038, zf + 0.114), 0.0085, 0.0085, MAT_PA66_CAP, nseg=16)

    return finalize_part("Brake991__master_cylinder", bm, mats, sharp_deg=44.0)


def build_fluid_reservoir(mats):
    """Object 3: Brake991__fluid_reservoir (991.355.013.02) — Rebuilt directly from genuine 991.1 OEM
    dismantler photos (`oem_991_355_125_28_booster_reservoir_01..03`):
      - Deep trapezoidal lower milky chamber hugging side of master cylinder
      - Signature wide flared horizontal hot-plate weld-seam rim wrapping the entire tank mid-deck!
      - Stepped slanted upper dome neck with FRONT-OFFSET bright yellow ribbed DOT4 cap (`958.355.351.00`)
      - Black 2-pin fluid-level warning sensor mounted cleanly on the FRONT nose face beside master cylinder!"""
    bm = bmesh.new()
    zf = P["drum_hz"]
    hx = 0.052   # Authentic wider trapezoidal tank width matching step_24_shot_2!
    y0 = P["res_y0"]

    # 1. Twin vertical white spigots plugging cleanly into the master cylinder rubber grommets
    for fz in (0.044, 0.088):
        add_cyl(bm, _c(0.0, 0.036, zf + fz), _c(0.0, y0 + 0.024, zf + fz), 0.0120, 0.0132, MAT_RES_MILKY, nseg=20)

    # 2. Deep tapered lower milky chamber (wider at weld-seam top, tapering smoothly toward bottom!)
    add_rbox(bm, hx * 0.88, 0.054, 0.030, 0.009, _cm(-0.008, y0 + 0.026, zf + 0.068), MAT_RES_MILKY, cuts=3)
    # 3. Signature wide flat flared horizontal hot-plate weld-seam belt flange (step_24_shot_2!)
    add_rbox(bm, hx * 1.08, 0.066, 0.0042, 0.002, _cm(-0.006, y0 + 0.056, zf + 0.064), MAT_RES_MILKY, cuts=2)
    # 4. Sculpted stepped upper milky dome chamber rising cleanly beneath yellow DOT4 cap (still <= Y=0.874 < hood 0.900!)
    add_rbox(bm, hx * 0.92, 0.056, 0.021, 0.010, _cm(-0.006, y0 + 0.074, zf + 0.062), MAT_RES_MILKY, cuts=3)
    # Rear sloped wedge shoulder hugging booster drum front contour (step_24_shot_2!)
    add_rbox(bm, hx * 0.84, 0.024, 0.016, 0.007, _cm(-0.006, y0 + 0.064, zf + 0.020), MAT_RES_MILKY, cuts=2)

    # 5. Front-offset threaded filler neck + authentic WIDE FULL BRIGHT YELLOW ribbed Porsche DOT4 cap!
    cap_x = -0.012
    cap_z = zf + 0.082
    cap_y = y0 + 0.092
    add_cyl(bm, _c(cap_x, cap_y - 0.010, cap_z), _c(cap_x, cap_y + 0.010, cap_z), 0.026, 0.026, MAT_RES_MILKY, nseg=32)
    add_lathe_c(
        bm,
        [
            (0.001, 0.0),
            (0.0310, 0.0),
            (0.0320, 0.004),
            (0.0320, 0.016),
            (0.0290, 0.019),
            (0.001, 0.019),
        ],
        _c(cap_x, cap_y + 0.005, cap_z), cd(0, 1, 0), MAT_CAP_YELLOW, nseg=36, cap0=True, cap1=True,
    )
    for k in range(28):
        a = TAU * k / 28.0
        add_rbox(bm, 0.0013, 0.0015, 0.0065, 0.0004,
                 _cm(cap_x + math.cos(a) * 0.0322, cap_y + 0.0145, cap_z + math.sin(a) * 0.0322,
                     (math.cos(a), 0.0, math.sin(a)), (0.0, 1.0, 0.0)), MAT_CAP_YELLOW, cuts=1)
    # Embossed black warning-graphic ring on yellow cap crown (step_24_shot_2!)
    add_cyl(bm, _c(cap_x, cap_y + 0.0235, cap_z), _c(cap_x, cap_y + 0.0252, cap_z), 0.0155, 0.0150, MAT_PA66_CAP, nseg=28)
    add_cyl(bm, _c(cap_x, cap_y + 0.0248, cap_z), _c(cap_x, cap_y + 0.0260, cap_z), 0.0125, 0.0120, MAT_CAP_YELLOW, nseg=28)

    # 6. Black 2-pin fluid-level sensor electrical plug mounted on FRONT nose face (exact spot in step_24_shot_2!)
    add_rbox(bm, 0.012, 0.014, 0.016, 0.003, _cm(-0.026, y0 + 0.014, zf + 0.124), MAT_PA66_CAP, cuts=2)
    # Side hose overflow/clutch nipple on +X side
    add_cyl(bm, _c(hx * 0.72, y0 + 0.032, zf + 0.044), _c(hx + 0.016, y0 + 0.026, zf + 0.036),
            0.0052, 0.0042, MAT_RES_MILKY, nseg=14)

    return finalize_part("Brake991__fluid_reservoir", bm, mats, sharp_deg=44.0)


def build_psm_abs_unit(mats):
    """Object 4 (extra_export_objs): Brake991__psm_abs_hydraulic_unit (991.355.955.01 / 991.355.755.05) —
    Rebuilt directly from genuine Bosch 9.0 991.1 Carrera S real photos (`oem_991_355_955_01_bosch_abs_01..05`):
      - Tall machined billet aluminum block w/ exact 4-row top wheel ports (HL/VR/VL/HR) + 2 primary ports (HZ1/HZ2)
      - Matte-black cylindrical pump motor w/ faceted cast-aluminum collar & 3-pin rubber-isolated steel bracket
      - Stepped matte-black PA66 Bosch ECU controller housing w/ 4 solenoid towers & wide 38-pin harness header!"""
    bm = bmesh.new()
    ax, ay, az = P["abs_cx"], P["abs_cy"], P["abs_cz"]

    # 1. Machined rectangular billet aluminum Bosch 9.0 hydraulic valve block (96 x 70 x 54 mm, step_52_shot_1/2!)
    add_rbox(bm, 0.048, 0.027, 0.035, 0.0035, cmat((ax, ay, az), (1, 0, 0), (0, 1, 0)), MAT_FORGED_ALU, cuts=2)
    # 4 top-row wheel-line hydraulic ports (HL, HR, VR, VL) + 2 staggered primary ports (HZ1, HZ2, step_52_shot_2!)
    for fx in (-0.032, -0.011, +0.011, +0.032):
        add_cyl(bm, cp(ax + fx, ay + 0.034, az + 0.008), cp(ax + fx, ay + 0.042, az + 0.008), 0.0062, 0.0062, MAT_BRASS, nseg=6)
    for fx in (-0.030, -0.018):
        add_cyl(bm, cp(ax + fx, ay + 0.034, az - 0.008), cp(ax + fx, ay + 0.042, az - 0.008), 0.0068, 0.0068, MAT_BRASS, nseg=6)

    # 2. Faceted aluminum collar + matte-black cylindrical electric return-pump motor on -Z rear face (step_62_shot_3!)
    add_cyl(bm, cp(ax, ay + 0.002, az - 0.026), cp(ax, ay + 0.002, az - 0.044), 0.030, 0.029, MAT_CAST_ALU, nseg=12)
    add_cyl(bm, cp(ax, ay + 0.002, az - 0.042), cp(ax, ay + 0.002, az - 0.082), 0.029, 0.027, MAT_PA66_CAP, nseg=28)
    add_cyl(bm, cp(ax, ay + 0.002, az - 0.080), cp(ax, ay + 0.002, az - 0.086), 0.022, 0.016, MAT_PA66_CAP, nseg=24)

    # 3. Stepped matte-black PA66 Bosch ECU controller housing w/ 4 solenoid boss ribs & wide 38-pin connector (step_52_shot_2/3!)
    add_rbox(bm, 0.047, 0.016, 0.035, 0.0035, cmat((ax, ay, az + 0.040), (1, 0, 0), (0, 1, 0)), MAT_PA66_CAP, cuts=2)
    # 4 vertical solenoid-valve housing pillars on top shoulder of Bosch ECU (step_52_shot_2!)
    for sx_t in (-0.028, -0.010, +0.010, +0.028):
        add_cyl(bm, cp(ax + sx_t, ay - 0.010, az + 0.032), cp(ax + sx_t, ay + 0.033, az + 0.032), 0.0075, 0.0070, MAT_PA66_CAP, nseg=14)
    # Wide rectangular horizontal 38-pin Bosch harness connector socket on side/front face (step_62_shot_5!)
    add_rbox(bm, 0.034, 0.012, 0.016, 0.0025, cmat((ax + 0.010, ay - 0.010, az + 0.058), (1, 0, 0), (0, 1, 0)), MAT_PA66_CAP, cuts=2)

    # 4. Authentic 3-pin rubber-isolated stamped steel mounting bracket (step_62_shot_3!)
    add_rbox(bm, 0.048, 0.042, 0.004, 0.0015, cmat((ax, ay - 0.044, az - 0.006), (1, 0, 0), (0, 1, 0)), MAT_DARK_STEEL, cuts=1)
    for (sx, sz) in ((-0.034, -0.028), (+0.034, -0.028), (0.0, +0.022)):
        add_cyl(bm, cp(ax + sx, ay - 0.044, az + sz), cp(ax + sx, ay - 0.032, az + sz), 0.0080, 0.0080, MAT_RUBBER, nseg=16)

    # 5. Twin primary master-cylinder-to-ABS hydraulic feed hardlines (exact zero-clash routing!)
    zf = P["drum_hz"]
    mc_p1 = (P["cx"] - 0.036, P["cy"] - 0.004, P["cz"] + zf + 0.052)
    mc_p2 = (P["cx"] - 0.036, P["cy"] - 0.004, P["cz"] + zf + 0.104)
    line1 = [
        cp(*mc_p1),
        cp(0.228, mc_p1[1], mc_p1[2]),
        cp(0.228, mc_p1[1], 1.258),
        cp(ax - 0.030, ay + 0.054, 1.258),
        cp(ax - 0.030, ay + 0.054, az - 0.008),
        cp(ax - 0.030, ay + 0.038, az - 0.008),
    ]
    line2 = [
        cp(*mc_p2),
        cp(0.214, mc_p2[1] - 0.010, mc_p2[2]),
        cp(0.214, mc_p2[1] - 0.010, 1.272),
        cp(ax - 0.018, ay + 0.064, 1.272),
        cp(ax - 0.018, ay + 0.064, az - 0.008),
        cp(ax - 0.018, ay + 0.038, az - 0.008),
    ]
    add_tube_c(bm, line1, 0.0032, mat_idx=MAT_BRAKE_LINE, spline=False, bend=0.010, nseg=12)
    add_tube_c(bm, line2, 0.0032, mat_idx=MAT_BRAKE_LINE, spline=False, bend=0.010, nseg=12)

    return finalize_part("Brake991__psm_abs_hydraulic_unit", bm, mats, sharp_deg=42.0)


def build_vacuum_line_front(mats):
    """Object 5 (extra_export_objs): Brake991__vacuum_line_front (991.355.577.10) — Formed PA12 brake booster
    vacuum supply line (front-to-tunnel section, PET 604-015) w/ inline check valve routing from booster port
    cleanly ahead of washer tank (Z<=1.052) & inboard of strut tower (X<=0.440) -> center tunnel (0 BVH clash!)."""
    bm = bmesh.new()
    vz = P["cz"] + P["drum_hz"] - 0.006
    vx = P["cx"] + 0.060 + 0.015
    vy = P["cy"] - 0.012 + 0.020

    vac_pts = [
        cp(vx, vy, vz + 0.022),
        cp(0.422, vy + 0.018, vz + 0.052),
        cp(0.434, 0.720, 1.315),
        cp(0.434, 0.440, 1.300),
        cp(0.434, 0.440, 0.988),
        cp(0.240, 0.440, 0.988),
        cp(0.240, 0.215, 0.988),
        cp(0.088, 0.215, 0.955),
        cp(0.088, 0.186, 0.915),
        cp(0.088, 0.186, 0.700),
        cp(0.088, 0.230, 0.560),
        cp(0.088, 0.230, -0.600),
        cp(0.088, 0.212, -0.740),
    ]
    add_tube_c(bm, vac_pts, 0.0054, mat_idx=MAT_PA66_CAP, spline=False, bend=0.014, nseg=12)
    # Inline vacuum one-way check valve drum near front plenum corner + rear tunnel quick-connect coupler
    add_cyl(bm, cp(0.434, 0.620, 1.308), cp(0.434, 0.655, 1.312), 0.0115, 0.0115, MAT_PA66_CAP, nseg=16)
    add_cyl(bm, cp(0.088, 0.212, -0.730), cp(0.088, 0.212, -0.754), 0.0086, 0.0086, MAT_BRASS, nseg=14)

    return finalize_part("Brake991__vacuum_line_front", bm, mats, sharp_deg=42.0)


def build_hydraulic_hardlines(mats):
    """Object 6 (extra_export_objs): Brake991__hydraulic_hardlines (991.355.171.00 / 172.00 / 175.00 / 176.00) —
    4 formed steel brake hydraulic hardlines routing cleanly from Bosch PSM/ABS valve block to FL, FR, RL, and RR
    chassis flex-hose junctions with STRICT 0 BVH clash against BIW, fuel, EVAP, cooling & suspension."""
    bm = bmesh.new()
    ax, ay, az = P["abs_cx"], P["abs_cy"], P["abs_cz"]

    # 1. Front-Left (FL, +X) brake hardline: clears strut tower cleanly ahead at Z=1.390, X=+0.434!
    fl_pts = [
        cp(ax - 0.006, ay + 0.038, az + 0.008),
        cp(ax - 0.006, ay + 0.056, az + 0.008),
        cp(0.434, 0.595, 1.388),
        cp(0.434, 0.455, 1.388),
        cp(0.555, 0.455, 1.388),
        cp(0.585, 0.440, 1.365),
    ]
    # 2. Front-Right (FR, -X) brake hardline: step forward to Z=1.396 FIRST at X=+0.111, then traverse cleanly
    #    14mm AHEAD of horizontal EVAP canister (Z<=1.382) & 26mm BEHIND BIW frunk wall (Z>=1.422) -> 0 EVAP clash!
    fr_pts = [
        cp(ax + 0.006, ay + 0.038, az + 0.008),
        cp(ax + 0.006, ay + 0.062, az + 0.008),
        cp(ax + 0.006, ay + 0.062, 1.396),
        cp(ax + 0.006, 0.605, 1.396),
        cp(-0.452, 0.605, 1.396),
        cp(-0.452, 0.455, 1.396),
        cp(-0.555, 0.455, 1.396),
        cp(-0.585, 0.440, 1.365),
    ]
    # 3. Rear-Left (RL) & Rear-Right (RR) twin parallel chassis tunnel brake hardlines:
    #    Drop at X=+0.428 / +0.434 (inboard of strut tower) -> cross toe-board at Y=0.242 (22 mm ABOVE EVAP purge line
    #    at Y=0.220!) -> center tunnel X=+0.008 / -0.008 at Y=0.242 -> rear tunnel brake tee junction!
    rl_pts = [
        cp(ax + 0.018, ay + 0.038, az + 0.008),
        cp(ax + 0.018, ay + 0.050, 1.335),
        cp(0.426, 0.590, 1.300),
        cp(0.426, 0.455, 1.300),
        cp(0.426, 0.455, 0.992),
        cp(0.255, 0.455, 0.992),
        cp(0.255, 0.244, 0.992),
        cp(0.008, 0.244, 0.960),
        cp(0.008, 0.194, 0.915),
        cp(0.008, 0.194, 0.700),
        cp(0.008, 0.240, 0.560),
        cp(0.008, 0.240, -0.600),
        cp(0.008, 0.215, -0.760),
    ]
    rr_pts = [
        cp(ax + 0.030, ay + 0.038, az + 0.008),
        cp(ax + 0.030, ay + 0.044, 1.325),
        cp(0.436, 0.585, 1.290),
        cp(0.436, 0.448, 1.290),
        cp(0.436, 0.448, 0.996),
        cp(0.266, 0.448, 0.996),
        cp(0.266, 0.254, 0.996),
        cp(-0.008, 0.254, 0.960),
        cp(-0.008, 0.194, 0.915),
        cp(-0.008, 0.194, 0.700),
        cp(-0.008, 0.240, 0.560),
        cp(-0.008, 0.240, -0.600),
        cp(-0.008, 0.215, -0.760),
    ]
    for pts in (fl_pts, fr_pts, rl_pts, rr_pts):
        add_tube_c(bm, pts, 0.0028, mat_idx=MAT_BRAKE_LINE, spline=False, bend=0.012, nseg=10)
        end_p = pts[-1]
        add_cyl(bm, end_p, end_p + Vector((0, 0, -0.012)), 0.0062, 0.0062, MAT_BRASS, nseg=12)

    return finalize_part("Brake991__hydraulic_hardlines", bm, mats, sharp_deg=42.0)


def build_all():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_brake_materials()
    booster_obj = build_vacuum_booster(mats)
    mc_obj = build_master_cylinder(mats)
    res_obj = build_fluid_reservoir(mats)
    abs_obj = build_psm_abs_unit(mats)
    vac_obj = build_vacuum_line_front(mats)
    lines_obj = build_hydraulic_hardlines(mats)
    core_objs = [booster_obj, mc_obj, res_obj]
    extra_objs = [abs_obj, vac_obj, lines_obj]
    return core_objs, extra_objs, mats


def _build_brake_fit_specs(refs_dir: Path, fast: bool = False):
    """7-view fit specs matching 10_brake_booster_abs/refs/:
      - 01_ref_rear.png  : rear booster face w/ clevis & 4 studs (-Z_car, az~180)
      - 02_ref_front.png : front master cylinder nose & reservoir (+Z_car, az~0)
      - 03_ref_left.png  : MC on left, booster+clevis on right (az~-90)
      - 04_ref_right.png : booster+clevis on left, MC on right (az~+90)
      - 05_ref_top.png   : top-down (el=+90, roll auto)
      - 06_ref_bottom.png: bottom-up (el=-90, roll auto)
      - 00_ref_45deg_hero.png: front-right 3/4 oblique (az~+30..+60, el~12..28)
    """
    hero_az = [-52, -42, -32, 32, 42, 52] if fast else list(range(-64, 68, 8))
    hero_el = (10, 18, 26) if fast else (6, 14, 22, 30)
    specs = build_7view_fit_specs(refs_dir, hero_az_grid=hero_az, hero_el_grid=hero_el)
    specs["left"]["az"] = (-96, -90, -84, 84, 90, 96)
    specs["right"]["az"] = (84, 90, 96, -96, -90, -84)
    if fast:
        for k in ("rear", "front", "left", "right"):
            specs[k]["el"] = (0,)
            specs[k]["lens"] = (120,)
        for k in ("top", "bottom"):
            specs[k]["el"] = (90,) if k == "top" else (-90,)
            specs[k]["lens"] = (120,)
    return specs


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    round_tag = argv[0] if len(argv) > 0 else "round_1"
    mode = argv[1] if len(argv) > 1 else "fit"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    round_dir = OUT_DIR / round_tag
    round_dir.mkdir(parents=True, exist_ok=True)

    core_objs, extra_objs, mats = build_all()
    all_objs = core_objs + extra_objs

    if mode == "audit":
        rep = audit_assembly(all_objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print("AUDIT_RESULT", json.dumps({
            "passed": rep["passed"],
            "triangles": rep["triangles"],
            "floating_groups": rep["floating_groups"],
            "inverted_normals": rep["inverted_normals"],
            "non_manifold": rep.get("non_manifold", []),
        }))
        return

    if mode in ("fit", "fitfast"):
        rep = audit_assembly(all_objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")

        for o in extra_objs:
            o.hide_viewport = True
            o.hide_render = True

        specs = _build_brake_fit_specs(REFS_DIR, fast=(mode == "fitfast"))
        verts = gather_verts(core_objs)
        stage = setup_stage(float(verts[:, 2].min()))
        fit_views(stage, verts, specs, str(round_dir), fast=(mode == "fitfast"))
        compose_round_sheet(SLUG, round_tag, round_dir, OUT_DIR / f"progress_{round_tag}.jpg")

        for o in extra_objs:
            o.hide_viewport = False
            o.hide_render = False
        return

    if mode == "export":
        rep = audit_assembly(all_objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")
        from stage3_common import _bake_atlas, gpu_lock
        tex_dir = BENCH_DIR / "textures_10_brake_booster_abs_v2"
        with gpu_lock():
            bake_sec = _bake_atlas(all_objs, mats, SLUG, tex_dir, res=2048)
            print(f"BAKED_BRAKES_2K_PBR sec={bake_sec:.2f}")
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(EXPORT_BLEND))
        bpy.ops.object.select_all(action="DESELECT")
        for o in all_objs:
            o.select_set(True)
        bpy.ops.export_scene.gltf(
            filepath=str(EXPORT_GLB),
            use_selection=True,
            export_format="GLB",
            export_apply=True,
            export_yup=True,
            export_materials="EXPORT",
            export_image_format="AUTO",
        )
        print(f"EXPORTED_BRAKES {EXPORT_GLB} ({EXPORT_GLB.stat().st_size / 1024:.1f} KB)")
        return

    if mode == "all":
        fit_dir = OUT_DIR / round_tag
        if not (fit_dir / "camera_fit.json").exists():
            for o in extra_objs:
                o.hide_viewport = True
                o.hide_render = True
            specs = _build_brake_fit_specs(REFS_DIR, fast=False)
            verts = gather_verts(core_objs)
            stage = setup_stage(float(verts[:, 2].min()))
            fit_views(stage, verts, specs, str(fit_dir), fast=False)
            compose_round_sheet(SLUG, round_tag, fit_dir, OUT_DIR / f"progress_{round_tag}.jpg")
            for o in extra_objs:
                o.hide_viewport = False
                o.hide_render = False

        bake_export_and_render_7views(
            slug=SLUG,
            objs=core_objs,
            proc_mats=mats,
            refs_dir=REFS_DIR,
            out_dir=OUT_DIR,
            fit_dir=fit_dir,
            export_glb_path=EXPORT_GLB,
            export_blend_path=EXPORT_BLEND,
            bake_res=2048,
            samples=96,
            symmetry_axis=None,
            gap_tol=0.012,
            extra_export_objs=extra_objs,
        )


if __name__ == "__main__":
    main()
