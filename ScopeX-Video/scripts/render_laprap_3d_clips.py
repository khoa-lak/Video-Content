"""
Render 16 clean, HUD-free, dark-studio 3D CAD mechanical assembly clips (1080x1920 @ 30fps)
from ScopeX-Grantry-PortalZ.FCStd / ScopeX-Grantry.FCStd cached BREP solids to pair 1-to-1
with real-world ScopeX fabrication & assembly clips.

Run with:
  "D:\\SoftWare\\freecad\\bin\\python.exe" "D:\\GITHUB\\Video-Content\\ScopeX-Video\\scripts\\render_laprap_3d_clips.py"
"""
import os
import sys
import json
import math
import time
import glob
import shutil
import subprocess
from PIL import Image, ImageDraw
from PySide6 import QtWidgets
import FreeCAD
import FreeCADGui
import Part

SCRATCH_DIR = r"C:\Users\kemch\.gemini\antigravity\brain\cd829967-d905-4a20-b76c-f8d71c008cc3\scratch"
MANIFEST_PATH = os.path.join(SCRATCH_DIR, "portalz_brep_cache", "manifest.json")
CLIPS_OUT_DIR = os.path.join(SCRATCH_DIR, "laprap_3d_clips")
os.makedirs(CLIPS_OUT_DIR, exist_ok=True)

WIDTH = 1080
HEIGHT = 1920
FPS = 30
BG_COLOR = "#0b0f17"


def find_ffmpeg_exe():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    for cand in glob.glob(
        os.path.join(
            os.environ.get("LOCALAPPDATA", ""),
            "Programs", "Python", "Python*", "Lib", "site-packages",
            "imageio_ffmpeg", "binaries", "ffmpeg*.exe",
        )
    ):
        if os.path.exists(cand):
            return cand
    raise RuntimeError("FFmpeg binary not found!")


def ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def pick_realistic_style(item):
    """Returns (shape_rgb, line_rgb, transparency) matching the physical hardware in source_laprap_thucte."""
    mod = item["module"]
    u = item["label"].upper()

    # 1. Lens Turret Module (Bambu Orange 3DP + Chrome Bearings/Objectives + Nickel 28BYJ + Black Switch)
    if mod == "SXG_Lens":
        if "TURRETGEAR" in u or "PINION_13T" in u:
            return ((0.96, 0.46, 0.12), (0.10, 0.08, 0.06), 0)
        if any(k in u for k in ("BASE", "RETAINER", "KEEPER", "LINKINTERMEDIARY", "OBJECTIVEMOUNT", "PARTBASELIMIT")):
            return ((0.90, 0.40, 0.10), (0.10, 0.08, 0.06), 0)
        if "SENSOR" in u:
            return ((0.18, 0.21, 0.26), (0.42, 0.48, 0.58), 0)
        if "STEPPER" in u:
            return ((0.76, 0.80, 0.86), (0.10, 0.12, 0.16), 0)
        # Bearings, Objectives, PivotBolt, Washers, Screws -> Brushed Chrome/Steel
        return ((0.84, 0.88, 0.93), (0.10, 0.12, 0.16), 0)

    # 2. Kohler Illumination & Dual-Servo Iris Tower (Carbon Matte Black + Blued Steel Blades + Royal Blue SG90)
    if mod == "SXG_LED":
        if "SERVO" in u:
            return ((0.14, 0.46, 0.92), (0.06, 0.12, 0.24), 10)
        if "GEAR_56T" in u or "PINION_28T" in u:
            return ((0.30, 0.35, 0.44), (0.50, 0.57, 0.68), 0)
        if "BLADE_" in u:
            return ((0.38, 0.44, 0.55), (0.10, 0.12, 0.16), 0)
        if "LENS_L" in u or "DIFFUSER" in u:
            return ((0.60, 0.88, 0.98), (0.20, 0.45, 0.60), 38)
        if "COB_" in u:
            return ((0.96, 0.80, 0.22), (0.20, 0.16, 0.06), 0)
        if "HEATSINK" in u:
            return ((0.78, 0.48, 0.28), (0.14, 0.10, 0.08), 0)
        if any(k in u for k in ("LEADSCREW", "GUIDEROD", "BEARING", "COUPLING", "FASTENERS", "NUT")):
            return ((0.82, 0.86, 0.91), (0.10, 0.12, 0.16), 0)
        if "STEPPER" in u or "SENSOR" in u:
            return ((0.18, 0.20, 0.25), (0.40, 0.46, 0.56), 0)
        # Carbon Matte Black 3DP condenser barrels & brackets
        return ((0.21, 0.24, 0.30), (0.42, 0.49, 0.60), 0)

    # 3. 2020 Aluminum Frame
    if mod == "SXG_Frame":
        return ((0.76, 0.80, 0.86), (0.10, 0.12, 0.16), 0)

    # 4. Y & X Linear Stages (White Deck + Bambu Orange Mounts + Emerald MGN Blocks + Matte Black NEMA17)
    if mod in ("SXG_YLinear", "SXG_XLinear"):
        if u in ("SXG-YLINEAR-BASE", "SXG-XLINEAR-BASE"):
            return ((0.90, 0.92, 0.95), (0.14, 0.17, 0.22), 0)
        if "BLOCKMGN" in u or "GUIDE BLOCK" in u:
            return ((0.16, 0.68, 0.42), (0.06, 0.14, 0.10), 0)
        if "RAIL" in u:
            return ((0.60, 0.65, 0.72), (0.10, 0.12, 0.16), 0)
        if "NUTT" in u:
            return ((0.88, 0.69, 0.24), (0.16, 0.12, 0.06), 0)
        if any(k in u for k in ("OTS", "SCREW", "COUPLING", "KP0")):
            return ((0.84, 0.88, 0.92), (0.10, 0.12, 0.16), 0)
        if "STEPPER" in u or "SENSOR" in u:
            return ((0.20, 0.23, 0.29), (0.42, 0.48, 0.58), 0)
        # 3D-printed motor mounts, nut supports, risers -> Bambu Orange
        return ((0.91, 0.42, 0.11), (0.10, 0.08, 0.06), 0)

    # 5. Sample Slide Table (Anodized Matte Black Plate + Glass Slide)
    if mod == "SXG_TableSample":
        if "LAMKINH" in u:
            return ((0.62, 0.88, 0.98), (0.20, 0.45, 0.60), 42)
        return ((0.20, 0.23, 0.29), (0.44, 0.50, 0.60), 0)

    # 6. Electronics
    if mod == "SXG_Elec":
        if "ARDUINO" in u:
            return ((0.08, 0.52, 0.68), (0.06, 0.14, 0.20), 0)
        if "RASPBERRY" in u:
            return ((0.14, 0.58, 0.34), (0.06, 0.14, 0.10), 0)
        return ((0.24, 0.28, 0.35), (0.42, 0.48, 0.58), 0)

    # 7. ZLinear / PortalZ
    if any(k in u for k in ("ALU", "2020")):
        return ((0.75, 0.79, 0.85), (0.10, 0.12, 0.16), 0)
    if "BLOCK" in u:
        return ((0.16, 0.68, 0.42), (0.06, 0.14, 0.10), 0)
    if any(k in u for k in ("RAIL", "SCREW", "SRCEW", "PULLEY", "BEARING", "FASTENERS")):
        return ((0.83, 0.87, 0.92), (0.10, 0.12, 0.16), 0)
    if "NUT" in u and "SUPPORT" not in u and "TNUT" not in u:
        return ((0.88, 0.69, 0.24), (0.14, 0.10, 0.06), 0)
    if "BELT" in u:
        return ((0.15, 0.17, 0.21), (0.38, 0.44, 0.54), 0)
    return ((0.23, 0.26, 0.32), (0.42, 0.49, 0.60), 0)


def make_studio_grid(cx, cy, z, span=360.0, step=30.0):
    edges = []
    half = span * 0.5
    n = int(round(span / step))
    for i in range(n + 1):
        off = -half + i * step
        edges.append(Part.makeLine(FreeCAD.Vector(cx - half, cy + off, z), FreeCAD.Vector(cx + half, cy + off, z)))
        edges.append(Part.makeLine(FreeCAD.Vector(cx + off, cy - half, z), FreeCAD.Vector(cx + off, cy + half, z)))
    return Part.makeCompound(edges)


def detect_circle_axis(shape, fallback_center, fallback_axis):
    best_r = -1.0
    best_c = fallback_center
    best_ax = fallback_axis
    for e in shape.Edges:
        try:
            c = e.Curve
            if isinstance(c, Part.Circle):
                if c.Radius > best_r:
                    best_r = c.Radius
                    best_c = FreeCAD.Vector(c.Center)
                    best_ax = FreeCAD.Vector(c.Axis)
                    best_ax.normalize()
        except Exception:
            pass
    if best_ax.z < 0:
        best_ax = FreeCAD.Vector(-best_ax.x, -best_ax.y, -best_ax.z)
    return best_c, best_ax


def set_transformed_placement(obj, offset=(0.0, 0.0, 0.0), rot_center=None, rot_axis=None, rot_deg=0.0):
    off_v = FreeCAD.Vector(offset[0], offset[1], offset[2])
    if rot_center is not None and rot_axis is not None and abs(rot_deg) > 1e-5:
        rot = FreeCAD.Rotation(rot_axis, rot_deg)
        base = off_v + rot_center - rot.multVec(rot_center)
        obj.Placement = FreeCAD.Placement(base, rot)
    else:
        obj.Placement = FreeCAD.Placement(off_v, FreeCAD.Rotation())


def main():
    t0_all = time.time()
    ffmpeg_exe = find_ffmpeg_exe()

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    FreeCADGui.showMainWindow()
    from pivy import coin
    QtWidgets.QApplication.processEvents()

    doc = FreeCAD.newDocument("ScopeX_3D_MatchClips")
    gdoc = FreeCADGui.getDocument(doc.Name)

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    # Only load BREP objects actually used across the 16 clips (skips unused 300-pin Pi & 500-bolt compounds!)
    EXCLUDE_IDS = {
        "P04_SXG_LED_00", "P05_SXG_Lens_25",
        "P06_SXG_Elec_02", "P06_SXG_Elec_21",
        "P07_SXG_PortalZ_28", "P07_SXG_PortalZ_29", "P07_SXG_PortalZ_30", "P07_SXG_PortalZ_31",
    }
    items = [m for m in manifest if m["id"] not in EXCLUDE_IDS]
    item_by_id = {m["id"]: m for m in items}

    fc_objs = {}
    fc_vos = {}
    base_styles = {}

    for m in items:
        pid = m["id"]
        sh = Part.Shape()
        sh.importBrep(m["brep"])
        obj = doc.addObject("Part::Feature", pid)
        obj.Shape = sh
        vo = gdoc.getObject(obj.Name)
        scol, lcol, transp = pick_realistic_style(m)
        vo.DisplayMode = "Flat Lines"
        vo.ShapeColor = scol
        vo.LineColor = lcol
        vo.LineWidth = 1.45
        vo.Transparency = transp
        vo.Visibility = False
        fc_objs[pid] = obj
        fc_vos[pid] = vo
        base_styles[pid] = (scol, lcol, transp)

    grid_obj = doc.addObject("Part::Feature", "StudioGrid")
    grid_obj.Shape = make_studio_grid(-265.0, 160.0, -14.0, span=420.0, step=30.0)
    grid_vo = gdoc.getObject("StudioGrid")
    grid_vo.DisplayMode = "Wireframe"
    grid_vo.LineColor = (0.14, 0.20, 0.30)
    grid_vo.LineWidth = 1.0
    grid_vo.Visibility = True

    doc.recompute()
    QtWidgets.QApplication.processEvents()

    # Exact tilted axes for SXG_Lens 63T gear rotor & 13T pinion
    b1 = item_by_id["P05_SXG_Lens_04"]["bbox"]
    b2 = item_by_id["P05_SXG_Lens_22"]["bbox"]
    fb_turret_ax = FreeCAD.Vector(b1["cx"] - b2["cx"], b1["cy"] - b2["cy"], b1["cz"] - b2["cz"])
    fb_turret_ax.normalize()
    fb_turret_c = FreeCAD.Vector(b1["cx"], b1["cy"], b1["cz"])
    turret_center, turret_axis = detect_circle_axis(
        fc_objs["P05_SXG_Lens_04"].Shape, fb_turret_c, fb_turret_ax
    )

    p8 = item_by_id["P05_SXG_Lens_08"]["bbox"]
    pinion_center, pinion_axis = detect_circle_axis(
        fc_objs["P05_SXG_Lens_08"].Shape,
        FreeCAD.Vector(p8["cx"], p8["cy"], p8["cz"]),
        turret_axis,
    )

    z_axis = FreeCAD.Vector(0, 0, 1)
    fd_gear_c = FreeCAD.Vector(-265.867, 152.627, 64.0)
    fd_pin_c = FreeCAD.Vector(-233.387, 143.094, 64.025)
    ad_gear_c = FreeCAD.Vector(-265.867, 152.627, 93.4)
    ad_pin_c = FreeCAD.Vector(-233.916, 163.807, 94.35)

    view = gdoc.ActiveView
    view.setCameraType("Orthographic")
    cam = view.getCameraNode()

    def set_camera(cx, cy, cz, cam_h, az_deg, el_deg, dist=1500.0):
        az = math.radians(az_deg)
        el = math.radians(el_deg)
        pos = coin.SbVec3f(
            cx + dist * math.cos(el) * math.cos(az),
            cy + dist * math.cos(el) * math.sin(az),
            cz + dist * math.sin(el),
        )
        cam.position.setValue(pos)
        cam.pointAt(coin.SbVec3f(cx, cy, cz), coin.SbVec3f(0, 0, 1))
        cam.nearDistance.setValue(1.0)
        cam.farDistance.setValue(dist * 4.0)
        cam.height.setValue(cam_h)

    def group_bbox(pids):
        bb = FreeCAD.BoundBox()
        for pid in pids:
            bb.add(fc_objs[pid].Shape.BoundBox)
        return bb

    def reset_all():
        for pid, vo in fc_vos.items():
            vo.Visibility = False
            scol, lcol, transp = base_styles[pid]
            vo.ShapeColor = scol
            vo.LineColor = lcol
            vo.Transparency = transp
            fc_objs[pid].Placement = FreeCAD.Placement()

    def vec_scale(v, s):
        return (v[0] * s, v[1] * s, v[2] * s)

    t_ax = (turret_axis.x, turret_axis.y, turret_axis.z)

    # Helper ID lists
    LENS_ROTOR_CORE = [
        "P05_SXG_Lens_03", "P05_SXG_Lens_04", "P05_SXG_Lens_05",
        "P05_SXG_Lens_22", "P05_SXG_Lens_26", "P05_SXG_Lens_07",
    ]
    LENS_OBJECTIVES = [
        "P05_SXG_Lens_18", "P05_SXG_Lens_19", "P05_SXG_Lens_20", "P05_SXG_Lens_21",
        "P05_SXG_Lens_14", "P05_SXG_Lens_15", "P05_SXG_Lens_16",
    ]
    LENS_FULL_ROTOR = LENS_ROTOR_CORE + LENS_OBJECTIVES
    LENS_ALL = [m["id"] for m in items if m["module"] == "SXG_Lens"]
    FRAME_ALL = [m["id"] for m in items if m["module"] == "SXG_Frame"]
    Y_ALL = [m["id"] for m in items if m["module"] == "SXG_YLinear"]
    X_ALL = [m["id"] for m in items if m["module"] == "SXG_XLinear"]
    TABLE_ALL = [m["id"] for m in items if m["module"] == "SXG_TableSample"]
    ZLIN_ALL = [m["id"] for m in items if m["module"] == "P08_SXG_ZLinear" or m["module"] == "SXG_ZLinear"]

    KOHLER_CORE = [
        "P04_SXG_LED_25", "P04_SXG_LED_38", "P04_SXG_LED_26", "P04_SXG_LED_27",
        "P04_SXG_LED_28", "P04_SXG_LED_29", "P04_SXG_LED_06", "P04_SXG_LED_07",
        "P04_SXG_LED_04", "P04_SXG_LED_30", "P04_SXG_LED_31", "P04_SXG_LED_32", "P04_SXG_LED_33",
    ]
    KOHLER_FD_BLADES = [f"P04_SXG_LED_{i:02d}" for i in range(9, 15)]
    KOHLER_AD_BLADES = [f"P04_SXG_LED_{i:02d}" for i in range(17, 23)]
    KOHLER_IRIS_ALL = KOHLER_FD_BLADES + KOHLER_AD_BLADES + [
        "P04_SXG_LED_15", "P04_SXG_LED_23", "P04_SXG_LED_40", "P04_SXG_LED_39",
        "P04_SXG_LED_16", "P04_SXG_LED_24",
    ]
    KOHLER_BASE_DRIVE = [
        "P04_SXG_LED_37", "P04_SXG_LED_02", "P04_SXG_LED_03", "P04_SXG_LED_41",
        "P04_SXG_LED_42", "P04_SXG_LED_35", "P04_SXG_LED_36", "P04_SXG_LED_08",
        "P04_SXG_LED_44", "P04_SXG_LED_45", "P04_SXG_LED_46", "P04_SXG_LED_34", "P04_SXG_LED_05",
    ]

    # Define all 16 bespoke 3D CAD match-cut clips
    CLIPS = [
        # ---------------- VIDEO 01 ----------------
        {
            "name": "C1A_3DPrint_Parts",
            "frames": 72,  # 2.4s — Slicer print-bed flat layout matching Bambu Lab A1 bed in V01!
            "focus_pids": ["P05_SXG_Lens_00", "P05_SXG_Lens_03", "P05_SXG_Lens_07", "P05_SXG_Lens_08"],
            "zoom": 1.48, "az0": 42.0, "az1": 58.0, "el": 36.0,
            "grid_z_offset": -4.0,
            "static": [],
            "rest_offsets": {
                "P05_SXG_Lens_00": (-48.0, -32.0, 0.0),
                "P05_SXG_Lens_03": (52.0,  34.0, -3.9),
                "P05_SXG_Lens_07": (-42.0, 52.0, -7.4),
                "P05_SXG_Lens_08": (48.0, -38.0, -11.9),
            },
            "fly_ins": [
                ("P05_SXG_Lens_00", (0, 0, 55), 0.00, 0.44),
                ("P05_SXG_Lens_03", (0, 0, 62), 0.14, 0.58),
                ("P05_SXG_Lens_07", (0, 0, 68), 0.28, 0.72),
                ("P05_SXG_Lens_08", (0, 0, 74), 0.40, 0.84),
            ],
        },
        {
            "name": "C1B_Bearing_63T_Core",
            "frames": 78,  # 2.6s
            "focus_pids": LENS_ROTOR_CORE,
            "zoom": 1.32, "az0": 42.0, "az1": 58.0, "el": 42.0,
            "grid_z_offset": -18.0,
            "static": ["P05_SXG_Lens_03"],
            "fly_ins": [
                ("P05_SXG_Lens_04", vec_scale(t_ax, 52.0),  0.04, 0.44),
                ("P05_SXG_Lens_05", vec_scale(t_ax, -36.0), 0.16, 0.54),
                ("P05_SXG_Lens_22", vec_scale(t_ax, -54.0), 0.28, 0.66),
                ("P05_SXG_Lens_26", vec_scale(t_ax, -68.0), 0.40, 0.78),
                ("P05_SXG_Lens_07", vec_scale(t_ax, -85.0), 0.50, 0.90),
            ],
        },
        {
            "name": "C1C_Seat_Rotor_Spin",
            "frames": 78,  # 2.6s
            "focus_pids": ["P05_SXG_Lens_00"] + LENS_ROTOR_CORE + ["P05_SXG_Lens_06"],
            "zoom": 1.30, "az0": 44.0, "az1": 60.0, "el": 36.0,
            "grid_z_offset": -16.0,
            "static": ["P05_SXG_Lens_00"],
            "fly_ins": [
                (pid, vec_scale(t_ax, -58.0), 0.00, 0.48) for pid in LENS_ROTOR_CORE
            ] + [
                ("P05_SXG_Lens_06", vec_scale(t_ax, -82.0), 0.18, 0.56),
                ("P05_SXG_Lens_23", vec_scale(t_ax, 52.0),  0.22, 0.58),
            ],
            "spin_after": {
                "u0": 0.56, "u1": 1.00,
                "groups": [(LENS_ROTOR_CORE, turret_center, turret_axis, 150.0)],
            },
        },

        # ---------------- VIDEO 02 ----------------
        {
            "name": "C2A_Turret_Stepper",
            "frames": 69,  # 2.3s
            "focus_pids": ["P05_SXG_Lens_00", "P05_SXG_Lens_12", "P05_SXG_Lens_03"],
            "zoom": 1.32, "az0": 122.0, "az1": 140.0, "el": 36.0,
            "grid_z_offset": -16.0,
            "static": ["P05_SXG_Lens_00", "P05_SXG_Lens_06", "P05_SXG_Lens_23"] + LENS_ROTOR_CORE,
            "fly_ins": [
                ("P05_SXG_Lens_12", vec_scale(t_ax, 62.0), 0.04, 0.58),
                ("P05_SXG_Lens_13", vec_scale(t_ax, 84.0), 0.36, 0.86),
            ],
        },
        {
            "name": "C2B_Turret_LimitSwitch",
            "frames": 66,  # 2.2s
            "focus_pids": ["P05_SXG_Lens_00", "P05_SXG_Lens_01", "P05_SXG_Lens_12"],
            "zoom": 1.28, "az0": 32.0, "az1": 48.0, "el": 38.0,
            "grid_z_offset": -16.0,
            "static": ["P05_SXG_Lens_00", "P05_SXG_Lens_06", "P05_SXG_Lens_23", "P05_SXG_Lens_12", "P05_SXG_Lens_13"] + LENS_ROTOR_CORE,
            "fly_ins": [
                ("P05_SXG_Lens_02", (20, 20, 48), 0.04, 0.52),
                ("P05_SXG_Lens_01", (28, 28, 68), 0.26, 0.84),
            ],
        },
        {
            "name": "C2C_Turret_Objectives",
            "frames": 69,  # 2.3s
            "focus_pids": ["P05_SXG_Lens_00"] + LENS_FULL_ROTOR,
            "zoom": 1.32, "az0": 46.0, "az1": 64.0, "el": 20.0,
            "grid_z_offset": -12.0,
            "static": ["P05_SXG_Lens_00", "P05_SXG_Lens_01", "P05_SXG_Lens_02", "P05_SXG_Lens_06", "P05_SXG_Lens_23", "P05_SXG_Lens_12", "P05_SXG_Lens_13"] + LENS_ROTOR_CORE,
            "fly_ins": [
                ("P05_SXG_Lens_18", (0, -20, -45),  0.02, 0.42),
                ("P05_SXG_Lens_19", (22, 18, -45),  0.08, 0.46),
                ("P05_SXG_Lens_20", (-22, 18, -45), 0.14, 0.50),
                ("P05_SXG_Lens_21", (0, 0, -52),    0.20, 0.56),
                ("P05_SXG_Lens_14", (0, -24, -68),  0.30, 0.74),
                ("P05_SXG_Lens_15", (28, 24, -68),  0.40, 0.84),
                ("P05_SXG_Lens_16", (-28, 24, -68), 0.50, 0.92),
            ],
        },
        {
            "name": "C2D_Pinion13T_GearMesh",
            "frames": 78,  # 2.6s
            "focus_pids": ["P05_SXG_Lens_00", "P05_SXG_Lens_03", "P05_SXG_Lens_08", "P05_SXG_Lens_10", "P05_SXG_Lens_14", "P05_SXG_Lens_16"],
            "zoom": 1.24, "az0": 136.0, "az1": 154.0, "el": 25.0,
            "grid_z_offset": -10.0,
            "ghost_overrides": {"P05_SXG_Lens_00": 62},  # X-ray housing so 13T-to-63T tooth mesh is crystal clear!
            "static": ["P05_SXG_Lens_00", "P05_SXG_Lens_01", "P05_SXG_Lens_02", "P05_SXG_Lens_06", "P05_SXG_Lens_23", "P05_SXG_Lens_12", "P05_SXG_Lens_13"] + LENS_FULL_ROTOR,
            "fly_ins": [
                ("P05_SXG_Lens_08", vec_scale(t_ax, -48.0), 0.02, 0.36),
                ("P05_SXG_Lens_09", (-25, -25, 0),          0.16, 0.44),
                ("P05_SXG_Lens_10", vec_scale(t_ax, -62.0), 0.22, 0.50),
                ("P05_SXG_Lens_11", vec_scale(t_ax, -74.0), 0.28, 0.54),
            ],
            "spin_after": {
                "u0": 0.52, "u1": 1.00,
                "groups": [
                    (LENS_FULL_ROTOR, turret_center, turret_axis, 72.0),
                    (["P05_SXG_Lens_08", "P05_SXG_Lens_09"], pinion_center, pinion_axis, -72.0 * (63.0 / 13.0)),
                ],
            },
        },

        # ---------------- VIDEO 03 ----------------
        {
            "name": "C3A_Kohler_OpticalStack",
            "frames": 78,  # 2.6s
            "focus_pids": KOHLER_CORE,
            "zoom": 1.38, "az0": 32.0, "az1": 48.0, "el": 27.0,
            "grid_z_offset": -10.0,
            "static": [],
            "fly_ins": [
                ("P04_SXG_LED_25", (0, 0, -35), 0.00, 0.32),
                ("P04_SXG_LED_26", (0, 0, 35),  0.08, 0.38),
                ("P04_SXG_LED_38", (0, 0, 42),  0.12, 0.42),
                ("P04_SXG_LED_27", (0, 0, 48),  0.16, 0.46),
                ("P04_SXG_LED_28", (0, 0, 54),  0.20, 0.50),
                ("P04_SXG_LED_29", (0, 0, 58),  0.26, 0.56),
                ("P04_SXG_LED_06", (45, 0, 30), 0.34, 0.66),
                ("P04_SXG_LED_07", (0, 0, 50),  0.42, 0.72),
                ("P04_SXG_LED_04", (-45, 0, 40),0.50, 0.80),
                ("P04_SXG_LED_31", (0, 0, 55),  0.58, 0.86),
                ("P04_SXG_LED_32", (0, 0, 62),  0.62, 0.88),
                ("P04_SXG_LED_33", (0, 0, 68),  0.66, 0.90),
                ("P04_SXG_LED_30", (0, 0, 76),  0.70, 0.94),
            ],
        },
        {
            "name": "C3B_Kohler_DualIris_Servos",
            "frames": 84,  # 2.8s
            "focus_pids": KOHLER_CORE + KOHLER_IRIS_ALL,
            "zoom": 1.32, "az0": 24.0, "az1": 44.0, "el": 28.0,
            "grid_z_offset": -10.0,
            "static": KOHLER_CORE,
            "fly_ins": [
                (pid, (0, 0, 38), 0.00, 0.32) for pid in (KOHLER_FD_BLADES + KOHLER_AD_BLADES)
            ] + [
                ("P04_SXG_LED_15", (0, 0, 48),    0.14, 0.44),
                ("P04_SXG_LED_23", (0, 0, 54),    0.18, 0.48),
                ("P04_SXG_LED_16", (52, -32, 0),  0.24, 0.54),
                ("P04_SXG_LED_40", (52, -32, 24), 0.28, 0.56),
                ("P04_SXG_LED_24", (52, 32, 0),   0.30, 0.58),
                ("P04_SXG_LED_39", (52, 32, 24),  0.34, 0.60),
            ],
            "spin_after": {
                "u0": 0.58, "u1": 1.00,
                "groups": [
                    (["P04_SXG_LED_15"], fd_gear_c, z_axis, 65.0),
                    (["P04_SXG_LED_40"], fd_pin_c,  z_axis, -130.0),
                    (["P04_SXG_LED_23"], ad_gear_c, z_axis, -65.0),
                    (["P04_SXG_LED_39"], ad_pin_c,  z_axis, 130.0),
                ],
            },
        },
        {
            "name": "C3C_Kohler_FullTower_Base",
            "frames": 72,  # 2.4s
            "focus_pids": KOHLER_CORE + KOHLER_IRIS_ALL + KOHLER_BASE_DRIVE,
            "zoom": 1.32, "az0": 28.0, "az1": 46.0, "el": 25.0,
            "grid_z_offset": -8.0,
            "static": KOHLER_CORE + KOHLER_IRIS_ALL,
            "fly_ins": [
                ("P04_SXG_LED_37", (0, 0, -52),   0.00, 0.40),
                ("P04_SXG_LED_02", (-45, 0, 0),   0.10, 0.48),
                ("P04_SXG_LED_03", (-35, 0, 35),  0.18, 0.54),
                ("P04_SXG_LED_41", (35, 0, 55),   0.22, 0.58),
                ("P04_SXG_LED_42", (35, 0, 35),   0.26, 0.62),
                ("P04_SXG_LED_35", (-55, 0, -25), 0.34, 0.72),
                ("P04_SXG_LED_36", (-35, 0, -20), 0.40, 0.78),
                ("P04_SXG_LED_08", (0, 0, 60),    0.46, 0.84),
                ("P04_SXG_LED_44", (0, 0, 40),    0.50, 0.86),
                ("P04_SXG_LED_45", (-30, -25, 0), 0.54, 0.88),
                ("P04_SXG_LED_46", (-30, 25, 0),  0.56, 0.90),
                ("P04_SXG_LED_34", (45, 25, 0),   0.60, 0.92),
                ("P04_SXG_LED_05", (50, 30, -20), 0.64, 0.94),
            ],
        },

        # ---------------- VIDEO 04 ----------------
        {
            "name": "C4A_Frame_And_YLinear",
            "frames": 78,  # 2.6s
            "focus_pids": FRAME_ALL + Y_ALL,
            "zoom": 1.28, "az0": 40.0, "az1": 56.0, "el": 32.0,
            "grid_z_offset": -8.0,
            "static": FRAME_ALL,
            "fly_ins": [
                ("P01_SXG_YLinear_00", (0, 0, 55),    0.00, 0.32),
                ("P01_SXG_YLinear_02", (0, 0, 48),    0.10, 0.42),
                ("P01_SXG_YLinear_15", (0, 0, 48),    0.12, 0.44),
                ("P01_SXG_YLinear_01", (0, 50, 25),   0.20, 0.50),
                ("P01_SXG_YLinear_03", (0, 50, 25),   0.22, 0.52),
                ("P01_SXG_YLinear_04", (0, -40, 38),  0.28, 0.58),
                ("P01_SXG_YLinear_10", (0, 40, 38),   0.30, 0.60),
                ("P01_SXG_YLinear_05", (0, 0, 45),    0.34, 0.64),
                ("P01_SXG_YLinear_06", (0, -35, 30),  0.38, 0.68),
                ("P01_SXG_YLinear_07", (0, -85, 25),  0.44, 0.76),
                ("P01_SXG_YLinear_13", (0, -55, 35),  0.50, 0.80),
                ("P01_SXG_YLinear_09", (0, -65, 20),  0.56, 0.86),
                ("P01_SXG_YLinear_08", (0, -80, 20),  0.60, 0.90),
                ("P01_SXG_YLinear_11", (0, 0, 40),    0.64, 0.92),
                ("P01_SXG_YLinear_14", (0, 0, 40),    0.66, 0.92),
                ("P01_SXG_YLinear_12", (0, 0, 42),    0.68, 0.94),
                ("P01_SXG_YLinear_16", (35, 25, 30),  0.70, 0.95),
            ],
        },
        {
            "name": "C4B_XMotor_Damper_Coupling",
            "frames": 78,  # 2.6s
            "focus_pids": ["P02_SXG_XLinear_05", "P02_SXG_XLinear_13", "P02_SXG_XLinear_07", "P02_SXG_XLinear_03", "P02_SXG_XLinear_04", "P02_SXG_XLinear_06"],
            "zoom": 1.25, "az0": 52.0, "az1": 68.0, "el": 31.0,
            "grid_z_offset": -20.0,
            "static": [],
            "fly_ins": [
                ("P02_SXG_XLinear_05", (-55, 0, 0),  0.00, 0.36),
                ("P02_SXG_XLinear_13", (45, 0, 25),  0.14, 0.48),
                ("P02_SXG_XLinear_07", (60, 0, 0),   0.28, 0.62),
                ("P02_SXG_XLinear_03", (45, 0, 40),  0.40, 0.74),
                ("P02_SXG_XLinear_04", (55, 0, 20),  0.46, 0.78),
                ("P02_SXG_XLinear_06", (95, 0, 0),   0.54, 0.90),
            ],
        },
        {
            "name": "C4C_XLinear_Gantry_Motion",
            "frames": 84,  # 2.8s
            "focus_pids": X_ALL,
            "zoom": 1.30, "az0": 44.0, "az1": 58.0, "el": 35.0,
            "grid_z_offset": -52.0,
            "static": FRAME_ALL + Y_ALL,
            "fly_ins": [
                ("P02_SXG_XLinear_00", (0, 0, 55),    0.00, 0.28),
                ("P02_SXG_XLinear_01", (0, 0, 45),    0.08, 0.34),
                ("P02_SXG_XLinear_09", (0, 0, 45),    0.10, 0.36),
                ("P02_SXG_XLinear_02", (-40, 0, 25),  0.16, 0.42),
                ("P02_SXG_XLinear_08", (-40, 0, 25),  0.18, 0.44),
                ("P02_SXG_XLinear_13", (-40, 30, 35), 0.22, 0.48),
                ("P02_SXG_XLinear_14", (40, 30, 35),  0.24, 0.50),
                ("P02_SXG_XLinear_03", (0, 0, 40),    0.28, 0.52),
                ("P02_SXG_XLinear_04", (0, 0, 40),    0.30, 0.54),
                ("P02_SXG_XLinear_06", (65, 0, 20),   0.32, 0.56),
                ("P02_SXG_XLinear_07", (-45, 0, 20),  0.34, 0.58),
                ("P02_SXG_XLinear_05", (-65, 0, 20),  0.36, 0.60),
                ("P02_SXG_XLinear_10", (0, 0, 42),    0.38, 0.62),
                ("P02_SXG_XLinear_11", (0, 0, 42),    0.40, 0.62),
                ("P02_SXG_XLinear_12", (0, 0, 42),    0.40, 0.62),
                ("P02_SXG_XLinear_18", (0, 0, 42),    0.42, 0.64),
                ("P02_SXG_XLinear_19", (0, 0, 42),    0.42, 0.64),
                ("P02_SXG_XLinear_15", (-30, 0, 35),  0.44, 0.65),
                ("P02_SXG_XLinear_16", (0, 30, 25),   0.44, 0.65),
                ("P02_SXG_XLinear_17", (0, 0, 35),    0.44, 0.65),
            ],
            "translate_after": {
                "u0": 0.66, "u1": 1.00,
                "pids": [
                    "P02_SXG_XLinear_02", "P02_SXG_XLinear_03", "P02_SXG_XLinear_04",
                    "P02_SXG_XLinear_08", "P02_SXG_XLinear_10", "P02_SXG_XLinear_11",
                    "P02_SXG_XLinear_12", "P02_SXG_XLinear_17", "P02_SXG_XLinear_18", "P02_SXG_XLinear_19",
                ],
                "vec": (48.0, 0.0, 0.0),
            },
        },

        # ---------------- VIDEO 05 ----------------
        {
            "name": "C5A_Sample_Slide_Table",
            "frames": 75,  # 2.5s
            "focus_pids": X_ALL + TABLE_ALL,
            "zoom": 1.26, "az0": 44.0, "az1": 58.0, "el": 36.0,
            "grid_z_offset": -56.0,
            "static": FRAME_ALL + Y_ALL + X_ALL,
            "fly_ins": [
                ("P03_SXG_TableSample_00", (0, 0, 68), 0.04, 0.54),
                ("P03_SXG_TableSample_01", (0, 35, 42), 0.36, 0.80),
            ],
            "translate_after": {
                "u0": 0.72, "u1": 1.00,
                "pids": TABLE_ALL + [
                    "P02_SXG_XLinear_02", "P02_SXG_XLinear_03", "P02_SXG_XLinear_04",
                    "P02_SXG_XLinear_08", "P02_SXG_XLinear_10", "P02_SXG_XLinear_11",
                    "P02_SXG_XLinear_12", "P02_SXG_XLinear_17", "P02_SXG_XLinear_18", "P02_SXG_XLinear_19",
                ],
                "vec": (42.0, 0.0, 0.0),
            },
        },
        {
            "name": "C5B_ZBelt_Drive_And_Elec",
            "frames": 75,  # 2.5s
            "focus_pids": [
                "P07_SXG_PortalZ_14", "P07_SXG_PortalZ_19", "P07_SXG_PortalZ_22",
                "P07_SXG_PortalZ_23", "P07_SXG_PortalZ_24", "P07_SXG_PortalZ_25",
                "P07_SXG_PortalZ_26", "P07_SXG_PortalZ_35", "P06_SXG_Elec_01",
            ],
            "zoom": 1.24, "az0": -58.0, "az1": -40.0, "el": 27.0,
            "grid_z_offset": -150.0,
            "static": [
                "P07_SXG_PortalZ_01", "P07_SXG_PortalZ_03", "P07_SXG_PortalZ_04",
                "P07_SXG_PortalZ_05", "P07_SXG_PortalZ_10", "P07_SXG_PortalZ_15",
            ],
            "fly_ins": [
                ("P07_SXG_PortalZ_14", (0, -45, 35),  0.00, 0.34),
                ("P07_SXG_PortalZ_22", (0, 0, 40),    0.12, 0.42),
                ("P07_SXG_PortalZ_19", (0, 0, 65),    0.18, 0.50),
                ("P07_SXG_PortalZ_23", (0, -45, -35), 0.26, 0.58),
                ("P07_SXG_PortalZ_24", (0, 0, 42),    0.36, 0.66),
                ("P07_SXG_PortalZ_25", (0, 0, 48),    0.42, 0.72),
                ("P07_SXG_PortalZ_36", (0, 0, 38),    0.46, 0.74),
                ("P07_SXG_PortalZ_35", (0, 0, 45),    0.50, 0.78),
                ("P07_SXG_PortalZ_26", (0, 0, 52),    0.56, 0.86),
                ("P06_SXG_Elec_13",    (45, -30, 0),  0.48, 0.80),
                ("P06_SXG_Elec_01",    (60, -35, 0),  0.58, 0.92),
            ],
        },
        {
            "name": "C5C_Mount_Turret_LiveIndex",
            "frames": 78,  # 2.6s
            "focus_pids": LENS_ALL + TABLE_ALL + ["P08_SXG_ZLinear_10"],
            "zoom": 1.32, "az0": 38.0, "az1": 54.0, "el": 24.0,
            "grid_z_offset": -165.0,
            "static": FRAME_ALL + Y_ALL + X_ALL + TABLE_ALL + ZLIN_ALL,
            "fly_ins": [
                (pid, (0, 62, 32), 0.02, 0.46) for pid in LENS_ALL
            ],
            "spin_after": {
                "u0": 0.50, "u1": 1.00,
                "groups": [
                    (LENS_FULL_ROTOR, turret_center, turret_axis, 90.0),
                    (["P05_SXG_Lens_08", "P05_SXG_Lens_09"], pinion_center, pinion_axis, -90.0 * (63.0 / 13.0)),
                ],
            },
        },
    ]

    temp_png = os.path.join(SCRATCH_DIR, "_tmp_3d_match.png")
    thumbs_for_sheet = []

    for c_idx, cfg in enumerate(CLIPS, 1):
        t_clip = time.time()
        reset_all()

        rest_offs = cfg.get("rest_offsets", {})
        focus_bb = FreeCAD.BoundBox()
        for pid in cfg["focus_pids"]:
            b = FreeCAD.BoundBox(fc_objs[pid].Shape.BoundBox)
            ro = rest_offs.get(pid, (0.0, 0.0, 0.0))
            b.move(FreeCAD.Vector(ro[0], ro[1], ro[2]))
            focus_bb.add(b)
        cx, cy, cz = focus_bb.Center.x, focus_bb.Center.y, focus_bb.Center.z
        cam_h = max(58.0, focus_bb.DiagonalLength * cfg["zoom"] * 0.86)

        grid_z = focus_bb.ZMin + cfg.get("grid_z_offset", -12.0)
        grid_obj.Shape = make_studio_grid(cx, cy, grid_z, span=max(260.0, focus_bb.DiagonalLength * 2.2), step=28.0)
        doc.recompute()

        for pid in cfg["static"]:
            fc_vos[pid].Visibility = True

        for pid, tr in cfg.get("ghost_overrides", {}).items():
            fc_vos[pid].Transparency = tr

        out_mp4 = os.path.join(CLIPS_OUT_DIR, f"{cfg['name']}.mp4")
        proc = subprocess.Popen(
            [
                ffmpeg_exe, "-y",
                "-f", "rawvideo", "-pix_fmt", "rgb24",
                "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
                "-i", "-",
                "-c:v", "libx264", "-preset", "fast", "-crf", "17",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                out_mp4,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        n_frames = cfg["frames"]
        mid_thumb = None
        end_thumb = None

        for f in range(n_frames):
            u = f / float(max(1, n_frames - 1))
            u_cam = ease_in_out_cubic(u)
            az = cfg["az0"] + (cfg["az1"] - cfg["az0"]) * u_cam
            # Subtle 4% cinematic camera push-in
            cur_h = cam_h * (1.03 - 0.06 * u_cam)
            set_camera(cx, cy, cz, cur_h, az, cfg["el"])

            # Fly-in animations
            active_offsets = {}
            for pid, off_vec, u0, u1 in cfg["fly_ins"]:
                if u < u0:
                    fc_vos[pid].Visibility = False
                else:
                    fc_vos[pid].Visibility = True
                    p = 1.0 if u >= u1 else ease_out_cubic((u - u0) / max(1e-4, u1 - u0))
                    rem = 1.0 - p
                    ro = rest_offs.get(pid, (0.0, 0.0, 0.0))
                    active_offsets[pid] = (
                        ro[0] + off_vec[0] * rem,
                        ro[1] + off_vec[1] * rem,
                        ro[2] + off_vec[2] * rem,
                    )

            # Apply default offsets for non-spinning frames
            for pid, off in active_offsets.items():
                set_transformed_placement(fc_objs[pid], offset=off)

            # Post-assembly translation test (e.g. X-gantry travel)
            tr_cfg = cfg.get("translate_after")
            if tr_cfg and u >= tr_cfg["u0"]:
                pt = ease_in_out_cubic((u - tr_cfg["u0"]) / max(1e-4, tr_cfg["u1"] - tr_cfg["u0"]))
                # Smooth out-and-settled stroke
                vx, vy, vz = tr_cfg["vec"]
                for pid in tr_cfg["pids"]:
                    fc_vos[pid].Visibility = True
                    base_off = active_offsets.get(pid, (0.0, 0.0, 0.0))
                    set_transformed_placement(
                        fc_objs[pid],
                        offset=(base_off[0] + vx * pt, base_off[1] + vy * pt, base_off[2] + vz * pt),
                    )

            # Post-assembly gear / rotor rotation
            sp_cfg = cfg.get("spin_after")
            if sp_cfg and u >= sp_cfg["u0"]:
                ps = ease_in_out_cubic((u - sp_cfg["u0"]) / max(1e-4, sp_cfg["u1"] - sp_cfg["u0"]))
                for pids_grp, r_center, r_axis, max_deg in sp_cfg["groups"]:
                    deg = max_deg * ps
                    for pid in pids_grp:
                        fc_vos[pid].Visibility = True
                        base_off = active_offsets.get(pid, (0.0, 0.0, 0.0))
                        set_transformed_placement(
                            fc_objs[pid],
                            offset=base_off,
                            rot_center=r_center,
                            rot_axis=r_axis,
                            rot_deg=deg,
                        )

            QtWidgets.QApplication.processEvents()
            view.saveImage(temp_png, WIDTH, HEIGHT, BG_COLOR)
            im = Image.open(temp_png).convert("RGB")
            proc.stdin.write(im.tobytes())

            if f == n_frames // 3:
                mid_thumb = im.copy()
            if f == n_frames - 1:
                end_thumb = im.copy()

        proc.stdin.close()
        proc.wait()
        thumbs_for_sheet.append((cfg["name"], mid_thumb, end_thumb))
        print(f"[{c_idx:02d}/{len(CLIPS)}] Rendered {cfg['name']}.mp4 ({n_frames}f) in {time.time() - t_clip:.1f}s", flush=True)

    # Save visual audit sheet of all 16 rendered 3D clips (mid-fly-in + final-assembled/spinning)
    cw, ch = 220, 390
    cols = 4  # 4 clips per row (each clip shows 2 frames = 8 cells wide? Let's do 4 cols of paired mid+end = 4*440 = 1760px wide, 4 rows!)
    pair_w = cw * 2 + 12
    sw = cols * pair_w + 20
    rows = (len(thumbs_for_sheet) + cols - 1) // cols
    sh = rows * (ch + 38) + 20
    sheet = Image.new("RGB", (sw, sh), (12, 15, 22))
    draw = ImageDraw.Draw(sheet)
    for idx, (cname, m_im, e_im) in enumerate(thumbs_for_sheet):
        r = idx // cols
        c = idx % cols
        x = 10 + c * pair_w
        y = 10 + r * (ch + 38)
        draw.rectangle([x, y, x + pair_w - 6, y + 28], fill=(28, 38, 54))
        draw.text((x + 8, y + 7), f"{idx+1:02d}. {cname} (Mid -> End)", fill=(235, 245, 255))
        for k, im_src in enumerate([m_im, e_im]):
            if im_src:
                th = im_src.copy()
                th.thumbnail((cw - 4, ch - 4), Image.Resampling.LANCZOS)
                sheet.paste(th, (x + k * cw + 2, y + 32))
    sheet_path = os.path.join(CLIPS_OUT_DIR, "check_16_3d_clips.jpg")
    sheet.save(sheet_path, quality=90)
    print(f"ALL 16 3D CLIPS DONE in {time.time() - t0_all:.1f}s -> {sheet_path}", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
