"""
Render any of the 10 ScopeX CAD Timelapse TikTok Episodes (30.0s, 900 frames @ 30fps, 1080x1920):
  - Strict Orthographic Isometric View (el = 35.264 deg, az = +/-45 deg)
  - Sequential Draw-and-Assemble-Immediately workflow:
      Each part goes through 9 rapid-fire CAD modeling steps (fast timelapse)
      and IMMEDIATELY snaps/mounts onto the previously assembled parts!
  - Top-only sleek CAD Header Card (clean viewport, no bottom subtitle bar)
  - Direct RGB24 streaming into FFmpeg -> H.264 MP4

Usage:
  "C:\\Program Files\\FreeCAD 1.1\\bin\\python.exe" render_episode.py --ep 2 [--preview]
"""
import os
import sys
import json
import math
import time
import shutil
import argparse
import subprocess
from PIL import Image, ImageDraw, ImageFont
from PySide6 import QtWidgets
import FreeCAD
import FreeCADGui
import Part

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPT_DIR)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from episodes_config import EPISODES, ISO_EL
from cad_feature_engine import build_part_cad_stages

SCRATCH_DIR = r"C:\Users\KhoaAnh\.gemini\antigravity\brain\210b2b7e-8887-4035-b905-f892c6f253a9\scratch"
MANIFEST_PATH = os.path.join(SCRATCH_DIR, "all_parts_cache", "all_manifest.json")
OUT_DIR = os.path.join(PROJECT_DIR, "output", "ScopeX_10_Episodes")

WIDTH = 1080
HEIGHT = 1920
FPS = 30
TOTAL_FRAMES = 900  # 30.0s @ 30fps
BG_COLOR = "#0d131f"


def find_ffmpeg_exe():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    try:
        out = subprocess.check_output(
            ["python", "-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        if out and os.path.exists(out):
            return out
    except Exception:
        pass
    import glob
    for cand in glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Python", "Python*", "Lib", "site-packages", "imageio_ffmpeg", "binaries", "ffmpeg*.exe")):
        if os.path.exists(cand):
            return cand
    raise RuntimeError("FFmpeg not found! Install ffmpeg or imageio-ffmpeg.")


def ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def load_font(size, bold=False):
    candidates = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def load_mono_font(size):
    for p in [r"C:\Windows\Fonts\consolab.ttf", r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\segoeuib.ttf"]:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


FONT_BADGE = load_mono_font(23)


def pick_cad_color(label, module, idx_in_mod=0):
    u = label.upper()
    if module == "SXG_Frame" or "ZLINEAR-ALU" in u:
        return (0.76, 0.80, 0.85)
    if module == "SXG_Shell":
        if "FRONTFACE" in u:
            return (0.20, 0.52, 0.86)
        if any(k in u for k in ("PLINTH", "LOWER", "STAGEDECK", "XTELE", "ZSLOT", "COVER")):
            return (0.25, 0.29, 0.35)
        return (0.85, 0.88, 0.92)
    if module == "SXG_Elec":
        if "RASPBERRY" in u:
            return (0.14, 0.58, 0.32)
        if "ARDUINO" in u:
            return (0.08, 0.48, 0.64)
        if "DRV8825" in u:
            return (0.36, 0.24, 0.62)
        if "ULN2003" in u or "LM2596" in u or "MINI" in u:
            return (0.16, 0.44, 0.72)
        if "SWITCH" in u:
            return (0.88, 0.22, 0.20)
        if "JACK" in u:
            return (0.22, 0.24, 0.28)
        return (0.30, 0.35, 0.42)
    if "LAMKINH" in u or "DIFFUSER" in u or "LENS_L" in u:
        return (0.58, 0.88, 0.98)
    if "COB_" in u:
        return (0.96, 0.80, 0.20)
    if "HEATSINK" in u:
        return (0.80, 0.48, 0.30)
    if "BLADE_" in u:
        return (0.23, 0.27, 0.34) if (idx_in_mod % 2 == 0) else (0.31, 0.36, 0.44)
    if "SERVO" in u:
        return (0.16, 0.48, 0.88)
    if "PINION" in u or "NUTT" in u or "PULLEY" in u or "SPACER" in u:
        return (0.88, 0.69, 0.24)
    if "GEAR_" in u or "TURRETGEAR" in u:
        return (0.38, 0.45, 0.56)
    if "OBJECTIVE_" in u:
        return (0.84, 0.87, 0.92)
    if "OBJECTIVEMOUNT" in u or "BEARING" in u or "KP0" in u:
        return (0.36, 0.40, 0.47)
    if "BASE" in u and "SUPPORT" not in u and "MGN" not in u and "LIMIT" not in u:
        return (0.64, 0.70, 0.78)
    if "RAIL" in u:
        return (0.50, 0.56, 0.63)
    if "BLOCKMGN" in u or "GUIDE BLOCK" in u:
        return (0.16, 0.66, 0.42)
    if "OTS" in u or "SCREW" in u or "SRCEW" in u or "LEADSCREW" in u or "BOLT" in u:
        return (0.86, 0.89, 0.93)
    if "STEPPER" in u:
        return (0.23, 0.26, 0.32)
    if "COUPLING" in u:
        return (0.83, 0.86, 0.91)
    if "SENSOR" in u:
        return (0.90, 0.30, 0.24)
    return (0.24, 0.55, 0.88)


def make_floor_grid(xmin, xmax, ymin, ymax, z, step=40.0):
    edges = []
    pad = 45.0
    x0 = math.floor((xmin - pad) / step) * step
    x1 = math.ceil((xmax + pad) / step) * step
    y0 = math.floor((ymin - pad) / step) * step
    y1 = math.ceil((ymax + pad) / step) * step
    x = x0
    while x <= x1 + 0.1:
        edges.append(Part.makeLine(FreeCAD.Vector(x, y0, z), FreeCAD.Vector(x, y1, z)))
        x += step
    y = y0
    while y <= y1 + 0.1:
        edges.append(Part.makeLine(FreeCAD.Vector(x0, y, z), FreeCAD.Vector(x1, y, z)))
        y += step
    return Part.makeCompound(edges)


def make_local_workgrid(bb, pad_ratio=0.45, divisions=6):
    cx, cy = bb["cx"], bb["cy"]
    z = bb["zmin"] - max(2.0, bb["zlen"] * 0.08)
    span = max(bb["xlen"], bb["ylen"], bb["zlen"], 24.0) * (1.0 + pad_ratio)
    half = span * 0.5
    step = span / divisions
    edges = []
    for i in range(divisions + 1):
        off = -half + i * step
        edges.append(Part.makeLine(FreeCAD.Vector(cx - half, cy + off, z), FreeCAD.Vector(cx + half, cy + off, z)))
        edges.append(Part.makeLine(FreeCAD.Vector(cx + off, cy - half, z), FreeCAD.Vector(cx + off, cy + half, z)))
    return Part.makeCompound(edges)


def compute_fly_offset(part_meta, mod_center, dist_scale=0.80):
    bb = part_meta["bbox"]
    u = part_meta["label"].upper()
    dx = bb["cx"] - mod_center[0]
    dy = bb["cy"] - mod_center[1]
    dz = bb["cz"] - mod_center[2]

    if "SCREW" in u or "SRCEW" in u or "OTS" in u or "LEADSCREW" in u:
        ax = part_meta["features"]["principal_axis"]
        if ax == "Y":
            return (0.0, -140.0 * dist_scale, 30.0 * dist_scale)
        if ax == "X":
            return (-140.0 * dist_scale, 0.0, 30.0 * dist_scale)
        return (0.0, 0.0, 140.0 * dist_scale)
    if "STEPPER" in u or "COUPLING" in u:
        if abs(dy) >= abs(dx):
            return (0.0, (-120.0 if dy <= 0 else 120.0) * dist_scale, 45.0 * dist_scale)
        return ((-120.0 if dx <= 0 else 120.0) * dist_scale, 0.0, 45.0 * dist_scale)
    if part_meta["module"] == "SXG_Shell":
        if "SIDELEFT" in u:
            return (-135.0 * dist_scale, 0.0, 45.0 * dist_scale)
        if "SIDERIGHT" in u:
            return (135.0 * dist_scale, 0.0, 45.0 * dist_scale)
        if "REAR" in u and "ROOF" not in u:
            return (0.0, -135.0 * dist_scale, 45.0 * dist_scale)
        if "FRONT" in u and "ROOF" not in u:
            return (0.0, 135.0 * dist_scale, 45.0 * dist_scale)
        return (0.0, 0.0, 135.0 * dist_scale)
    if part_meta["module"] == "SXG_Elec":
        return (dx * 0.35, -125.0 * dist_scale, 50.0 * dist_scale)

    vx = dx * 0.55
    vy = dy * 0.55
    vz = max(70.0, abs(dz) * 0.65 + 75.0)
    mag = math.sqrt(vx * vx + vy * vy + vz * vz)
    target = 115.0 * dist_scale
    if mag < 1.0:
        return (0.0, 0.0, target)
    return (vx / mag * target, vy / mag * target, max(45.0, vz / mag * target))


def draw_top_header_only(img_rgba, badge_text, title_text, sub_text, accent_rgba, progress_val=None):
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    card_x0, card_y0, card_x1, card_y1 = 56, 142, WIDTH - 56, 338
    draw.rounded_rectangle(
        [card_x0, card_y0, card_x1, card_y1],
        radius=20,
        fill=(13, 20, 34, 212),
        outline=(accent_rgba[0], accent_rgba[1], accent_rgba[2], 115),
        width=2,
    )
    draw.rounded_rectangle(
        [card_x0, card_y0 + 18, card_x0 + 8, card_y1 - 18],
        radius=4,
        fill=accent_rgba,
    )

    max_text_w = (card_x1 - card_x0) - 56

    def fit_font(text, base_size, min_size, bold=False):
        sz = base_size
        while sz > min_size:
            fnt = load_font(sz, bold=bold)
            tb = draw.textbbox((0, 0), text, font=fnt)
            if (tb[2] - tb[0]) <= max_text_w:
                return fnt
            sz -= 2
        return load_font(min_size, bold=bold)

    f_title_dyn = fit_font(title_text, 42, 28, bold=True)
    f_sub_dyn = fit_font(sub_text, 27, 19, bold=False)

    draw.text((card_x0 + 30, card_y0 + 18), badge_text, font=FONT_BADGE, fill=accent_rgba)
    draw.text((card_x0 + 30, card_y0 + 54), title_text, font=f_title_dyn, fill=(246, 249, 255, 255))
    draw.text((card_x0 + 30, card_y0 + 116), sub_text, font=f_sub_dyn, fill=(176, 194, 218, 255))

    if progress_val is not None:
        px0, px1 = card_x0 + 30, card_x1 - 30
        py0, py1 = card_y1 - 14, card_y1 - 8
        draw.rounded_rectangle([px0, py0, px1, py1], radius=3, fill=(30, 44, 66, 200))
        pw = int((px1 - px0) * max(0.03, min(1.0, progress_val)))
        draw.rounded_rectangle([px0, py0, px0 + pw, py1], radius=3, fill=accent_rgba)

    return Image.alpha_composite(img_rgba, overlay).convert("RGB")


def assign_companions_to_showcase(showcase_list, active_items):
    """
    Maps every non-showcase active part to the nearest showcase part (ordered by zmin)
    so that right after each showcase part is drawn and mounted, its companion
    fasteners/sub-parts snap onto the assembly immediately.
    """
    sc_pids = [sc["pid"] for sc in showcase_list]
    sc_set = set(sc_pids)
    item_by_id = {m["id"]: m for m in active_items}

    # Build index map for showcase items
    sc_z = [(idx, item_by_id[pid]["bbox"]["zmin"]) for idx, pid in enumerate(sc_pids)]
    companions = {idx: [] for idx in range(len(showcase_list))}

    for m in sorted(active_items, key=lambda x: (x["bbox"]["zmin"], x["id"])):
        if m["id"] in sc_set:
            continue
        mz = m["bbox"]["zmin"]
        # Pick the showcase part whose zmin is closest (preferring <= mz if close)
        best_idx = min(sc_z, key=lambda pair: abs(pair[1] - mz))[0]
        companions[best_idx].append(m)

    return companions


def run_episode(ep_num, preview_only=False):
    t_start = time.time()
    ep_cfg = next(e for e in EPISODES if e["ep"] == ep_num)
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(SCRATCH_DIR, exist_ok=True)
    preview_dir = os.path.join(SCRATCH_DIR, f"preview_ep{ep_num:02d}")
    if preview_only:
        os.makedirs(preview_dir, exist_ok=True)

    ffmpeg_exe = None if preview_only else find_ffmpeg_exe()
    temp_png = os.path.join(SCRATCH_DIR, f"_tmp_worker_ep{ep_num:02d}.png")
    out_mp4 = os.path.join(OUT_DIR, f"ScopeX_{ep_cfg['slug']}_30s.mp4")

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    FreeCADGui.showMainWindow()
    from pivy import coin
    QtWidgets.QApplication.processEvents()

    doc = FreeCAD.newDocument(f"ScopeX_EP{ep_num:02d}")
    gdoc = FreeCADGui.getDocument(doc.Name)

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        all_manifest = json.load(f)

    exclude_set = set(ep_cfg.get("exclude_ids", []))
    is_master = ep_cfg.get("is_master", False)

    if is_master:
        active_items = [m for m in all_manifest if m["id"] not in exclude_set]
        context_items = []
    else:
        only_ids = set(ep_cfg["only_ids"]) if "only_ids" in ep_cfg else None
        mod_set = set(ep_cfg["module_filter"])
        ctx_mod_set = set(ep_cfg.get("context_modules", []))
        ctx_id_set = set(ep_cfg.get("context_ids", []))

        active_items = []
        context_items = []
        for m in all_manifest:
            if m["id"] in exclude_set:
                continue
            if only_ids is not None:
                if m["id"] in only_ids:
                    active_items.append(m)
                elif m["id"] in ctx_id_set or m["module"] in ctx_mod_set:
                    context_items.append(m)
            else:
                if m["module"] in mod_set:
                    active_items.append(m)
                elif m["module"] in ctx_mod_set or m["id"] in ctx_id_set:
                    context_items.append(m)

    parts_by_id = {}
    fc_objs = {}
    fc_vos = {}
    active_bb = FreeCAD.BoundBox()
    full_bb = FreeCAD.BoundBox()

    for idx_i, item in enumerate(active_items + context_items):
        pid = item["id"]
        parts_by_id[pid] = item
        sh = Part.Shape()
        sh.importBrep(item["brep"])
        obj = doc.addObject("Part::Feature", pid)
        obj.Shape = sh
        full_bb.add(sh.BoundBox)
        if item in active_items:
            active_bb.add(sh.BoundBox)

        vo = gdoc.getObject(obj.Name)
        vo.DisplayMode = "Flat Lines"
        vo.ShapeColor = pick_cad_color(item["label"], item["module"], idx_i)
        vo.LineColor = (0.06, 0.08, 0.12)
        vo.LineWidth = 1.4
        vo.Visibility = False

        fc_objs[pid] = obj
        fc_vos[pid] = vo

    # Floor & local workgrid + 9-step CAD helper objects
    grid_obj = doc.addObject("Part::Feature", "AssemblyGrid")
    grid_obj.Shape = make_floor_grid(
        full_bb.XMin, full_bb.XMax, full_bb.YMin, full_bb.YMax, full_bb.ZMin - 4.0, step=40.0
    )
    grid_vo = gdoc.getObject("AssemblyGrid")
    grid_vo.DisplayMode = "Wireframe"
    grid_vo.LineColor = (0.16, 0.23, 0.34)
    grid_vo.LineWidth = 1.0
    grid_vo.Visibility = True

    workgrid_obj = doc.addObject("Part::Feature", "WorkGrid")
    workgrid_vo = gdoc.getObject("WorkGrid")
    workgrid_vo.DisplayMode = "Wireframe"
    workgrid_vo.LineColor = (0.18, 0.28, 0.42)
    workgrid_vo.LineWidth = 1.0
    workgrid_vo.Visibility = False

    datum_obj = doc.addObject("Part::Feature", "CadDatum")
    datum_vo = gdoc.getObject("CadDatum")
    datum_vo.DisplayMode = "Wireframe"
    datum_vo.LineColor = (0.28, 0.85, 0.62)
    datum_vo.LineWidth = 2.0
    datum_vo.Visibility = False

    sk1_obj = doc.addObject("Part::Feature", "CadSketch1")
    sk1_vo = gdoc.getObject("CadSketch1")
    sk1_vo.DisplayMode = "Wireframe"
    sk1_vo.LineColor = (0.0, 0.90, 1.0)
    sk1_vo.LineWidth = 3.0
    sk1_vo.Visibility = False

    sk2_obj = doc.addObject("Part::Feature", "CadSketch2")
    sk2_vo = gdoc.getObject("CadSketch2")
    sk2_vo.DisplayMode = "Wireframe"
    sk2_vo.LineColor = (1.0, 0.76, 0.18)
    sk2_vo.LineWidth = 2.6
    sk2_vo.Visibility = False

    rib_obj = doc.addObject("Part::Feature", "CadRibSketch")
    rib_vo = gdoc.getObject("CadRibSketch")
    rib_vo.DisplayMode = "Wireframe"
    rib_vo.LineColor = (0.62, 0.95, 1.0)
    rib_vo.LineWidth = 2.6
    rib_vo.Visibility = False

    blank_obj = doc.addObject("Part::Feature", "CadBlank")
    blank_vo = gdoc.getObject("CadBlank")
    blank_vo.DisplayMode = "Flat Lines"
    blank_vo.ShapeColor = (0.20, 0.56, 0.90)
    blank_vo.LineColor = (0.0, 0.86, 1.0)
    blank_vo.LineWidth = 1.8
    blank_vo.Transparency = 18
    blank_vo.Visibility = False

    boss_obj = doc.addObject("Part::Feature", "CadBoss")
    boss_vo = gdoc.getObject("CadBoss")
    boss_vo.DisplayMode = "Flat Lines"
    boss_vo.ShapeColor = (0.30, 0.72, 0.98)
    boss_vo.LineColor = (0.55, 0.94, 1.0)
    boss_vo.LineWidth = 1.8
    boss_vo.Transparency = 15
    boss_vo.Visibility = False

    cutter_obj = doc.addObject("Part::Feature", "CadCutter")
    cutter_vo = gdoc.getObject("CadCutter")
    cutter_vo.DisplayMode = "Flat Lines"
    cutter_vo.ShapeColor = (1.0, 0.44, 0.12)
    cutter_vo.LineColor = (1.0, 0.72, 0.25)
    cutter_vo.LineWidth = 1.8
    cutter_vo.Transparency = 44
    cutter_vo.Visibility = False

    doc.recompute()
    QtWidgets.QApplication.processEvents()

    orig_bases = {pid: FreeCAD.Vector(obj.Placement.Base) for pid, obj in fc_objs.items()}

    view = gdoc.ActiveView
    view.setCameraType("Orthographic")
    cam = view.getCameraNode()
    iso_az = ep_cfg.get("iso_az", 45.0)

    def set_camera(cx, cy, cz, height, az_deg=iso_az, el_deg=ISO_EL, dist=1400.0):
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
        cam.height.setValue(height)

    build_end = 810  # 0..810 (27.0s) Draw-and-Assemble; 810..900 (3.0s) Final Hero/Motion

    if not is_master:
        mod_center = (active_bb.Center.x, active_bb.Center.y, active_bb.Center.z)
        showcase_list = ep_cfg.get("showcase", [])
        n_sc = len(showcase_list)
        companions_map = assign_companions_to_showcase(showcase_list, active_items)

        # Precompute CAD stages; build IN-PLACE (0,0,0) with full panoramic camera
        scene_bb = full_bb if context_items else active_bb
        scene_cam_h = max(120.0, scene_bb.DiagonalLength * ep_cfg["asm_zoom"])
        for sc_idx, sc in enumerate(showcase_list):
            pmeta = parts_by_id[sc["pid"]]
            sc["stages"] = build_part_cad_stages(pmeta)
            sc["workgrid"] = make_local_workgrid(pmeta["bbox"])
            sc["build_off"] = (0.0, 0.0, 0.0)
            sc["companions"] = [
                (cm["id"], compute_fly_offset(cm, mod_center, dist_scale=0.55))
                for cm in companions_map[sc_idx]
            ]

        # Build frame slots for each showcase cycle
        cycle_len = build_end // n_sc
        cycles = []
        for i in range(n_sc):
            f0 = i * cycle_len
            f1 = build_end if i == n_sc - 1 else (i + 1) * cycle_len
            cycles.append((f0, f1))
    else:
        # EP10 Master Assembly: 9 Module Chapters across frames 0..810 (90 frames = 3.0s per module)
        mod_order = [
            ("SXG_Frame",       "1/9 · Khung Đế Chịu Lực",         "M00_SXG_Frame_00"),
            ("SXG_YLinear",     "2/9 · Cụm Trượt Trục Y",          "M01_SXG_YLinear_00"),
            ("SXG_XLinear",     "3/9 · Cụm Trượt Trục X",          "M02_SXG_XLinear_00"),
            ("SXG_TableSample", "4/9 · Bàn Gá Tiêu Bản",           "M03_SXG_TableSample_00"),
            ("SXG_ZLinear",     "5/9 · Trụ Lấy Nét Trục Z",        "M04_SXG_ZLinear_00"),
            ("SXG_LED",         "6/9 · Nguồn Sáng & Khẩu Độ Iris", "M05_SXG_LED_01"),
            ("SXG_Lens",        "7/9 · Mâm Xoay Vật Kính",         "M06_SXG_Lens_01"),
            ("SXG_Elec",        "8/9 · Hệ Thống Điều Khiển",       "M07_SXG_Elec_03"),
            ("SXG_Shell",       "9/9 · Hệ Vỏ Máy Công Nghiệp",     "M08_SXG_Shell_12"),
        ]
        chap_len = build_end // len(mod_order)  # 90 frames = 3.0s per module
        mc_global = (full_bb.Center.x, full_bb.Center.y, full_bb.Center.z)
        master_chapters = []
        cum_bb = FreeCAD.BoundBox()
        for c_idx, (m_name, c_title, hero_pid) in enumerate(mod_order):
            c_f0 = c_idx * chap_len
            c_f1 = build_end if c_idx == len(mod_order) - 1 else (c_idx + 1) * chap_len
            m_parts = sorted(
                [m for m in active_items if m["module"] == m_name],
                key=lambda x: (x["bbox"]["zmin"], x["id"]),
            )
            hero_meta = parts_by_id[hero_pid]
            hero_stages = build_part_cad_stages(hero_meta)
            hero_off = (0.0, 0.0, 0.0)
            hero_wg = make_local_workgrid(hero_meta["bbox"])
            other_parts = [
                (m["id"], compute_fly_offset(m, mc_global, dist_scale=0.65))
                for m in m_parts if m["id"] != hero_pid
            ]
            for m in m_parts:
                cum_bb.add(fc_objs[m["id"]].Shape.BoundBox)
            master_chapters.append({
                "idx": c_idx,
                "module": m_name,
                "title": c_title,
                "f0": c_f0,
                "f1": c_f1,
                "hero_pid": hero_pid,
                "hero_meta": hero_meta,
                "hero_stages": hero_stages,
                "hero_off": hero_off,
                "hero_wg": hero_wg,
                "other_parts": other_parts,
                "all_pids": [m["id"] for m in m_parts],
                "cum_bb": FreeCAD.BoundBox(cum_bb),
            })

    # Choose frames to render
    if preview_only:
        if not is_master:
            c0_f0, c0_f1 = cycles[0]
            c0_len = c0_f1 - c0_f0
            c1_f0, c1_f1 = cycles[min(1, len(cycles) - 1)]
            c1_len = c1_f1 - c1_f0
            frame_indices = [
                c0_f0 + int(c0_len * 0.05),   # Step 1 Datum
                c0_f0 + int(c0_len * 0.14),   # Step 2 Sketch
                c0_f0 + int(c0_len * 0.25),   # Step 3 Pad
                c0_f0 + int(c0_len * 0.50),   # Step 7 Pocket
                c0_f0 + int(c0_len * 0.62),   # Step 8 Drill
                c0_f0 + int(c0_len * 0.85),   # Mount onto assembly
                c1_f0 + int(c1_len * 0.45),   # Part 2 being drawn while Part 1 is mounted!
                855,                          # Final Hero
            ]
        else:
            frame_indices = [20, 65, 200, 400, 650, 835, 880]
        ffmpeg_proc = None
    else:
        frame_indices = list(range(TOTAL_FRAMES))
        ffmpeg_proc = subprocess.Popen(
            [
                ffmpeg_exe, "-y",
                "-f", "rawvideo",
                "-pix_fmt", "rgb24",
                "-s", f"{WIDTH}x{HEIGHT}",
                "-r", str(FPS),
                "-i", "-",
                "-c:v", "libx264",
                "-preset", "medium",
                "-crf", "18",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                out_mp4,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )

    helper_vos = [workgrid_vo, datum_vo, sk1_vo, sk2_vo, rib_vo, blank_vo, boss_vo, cutter_vo]
    helper_objs = [workgrid_obj, datum_obj, sk1_obj, sk2_obj, rib_obj, blank_obj, boss_obj, cutter_obj]

    def hide_helpers():
        for vo in helper_vos:
            vo.Visibility = False

    def set_helpers_offset(vec):
        v = FreeCAD.Vector(vec[0], vec[1], vec[2])
        for ho in helper_objs:
            ho.Placement.Base = v

    last_cycle_idx = -1
    last_op_stage = -1

    for f_idx in frame_indices:
        need_recompute = False

        if not is_master:
            if f_idx < build_end:
                # Find active draw-and-mount cycle
                sc_idx = 0
                for i, (cf0, cf1) in enumerate(cycles):
                    if cf0 <= f_idx < cf1:
                        sc_idx = i
                        break
                cf0, cf1 = cycles[sc_idx]
                u_cycle = (f_idx - cf0) / float(max(1, cf1 - cf0 - 1))

                sc = showcase_list[sc_idx]
                pid = sc["pid"]
                pmeta = parts_by_id[pid]
                bb = pmeta["bbox"]
                st = sc["stages"]
                boff = sc["build_off"]

                if sc_idx != last_cycle_idx:
                    # Context modules stay visible (ghosted)
                    for item in context_items:
                        k = item["id"]
                        fc_vos[k].DisplayMode = "Flat Lines"
                        fc_vos[k].Transparency = 78
                        fc_vos[k].Visibility = True
                        fc_objs[k].Placement.Base = orig_bases[k]

                    # All parts from PREVIOUS cycles stay solidly assembled in place!
                    for prev_i in range(sc_idx):
                        prev_sc = showcase_list[prev_i]
                        pk = prev_sc["pid"]
                        fc_vos[pk].DisplayMode = "Flat Lines"
                        fc_vos[pk].LineColor = (0.06, 0.08, 0.12)
                        fc_vos[pk].LineWidth = 1.4
                        fc_vos[pk].Transparency = 0
                        fc_vos[pk].Visibility = True
                        fc_objs[pk].Placement.Base = orig_bases[pk]
                        for c_pid, _ in prev_sc["companions"]:
                            fc_vos[c_pid].DisplayMode = "Flat Lines"
                            fc_vos[c_pid].Transparency = 0
                            fc_vos[c_pid].Visibility = True
                            fc_objs[c_pid].Placement.Base = orig_bases[c_pid]

                    # Future cycles remain hidden
                    for fut_i in range(sc_idx, n_sc):
                        fut_sc = showcase_list[fut_i]
                        fc_vos[fut_sc["pid"]].Visibility = False
                        for c_pid, _ in fut_sc["companions"]:
                            fc_vos[c_pid].Visibility = False

                    # Setup CAD helper shapes for this part
                    workgrid_obj.Shape = sc["workgrid"]
                    datum_obj.Shape = st["datum_frame"]
                    sk1_obj.Shape = st["sketch_1"]
                    sk2_obj.Shape = st["sketch_2"]
                    rib_obj.Shape = st["rib_sketch"]
                    set_helpers_offset(boff)
                    last_cycle_idx = sc_idx
                    last_op_stage = -1
                    need_recompute = True

                if u_cycle < 0.82:
                    # ===== SUB-PHASE A: 9-STEP RAPID IN-PLACE CAD MODELING =====
                    u_cad = u_cycle / 0.82
                    workgrid_vo.Visibility = True
                    ob = orig_bases[pid]
                    fc_objs[pid].Placement.Base = FreeCAD.Vector(ob.x + boff[0], ob.y + boff[1], ob.z + boff[2])

                    if u_cad < 0.09:
                        op_stage = 1
                        datum_vo.Visibility = True
                        sk1_vo.Visibility = False
                        sk2_vo.Visibility = False
                        rib_vo.Visibility = False
                        blank_vo.Visibility = False
                        boss_vo.Visibility = False
                        cutter_vo.Visibility = False
                        fc_vos[pid].Visibility = False
                        op_text = f"{sc['desc']} · Khởi tạo Hệ Tọa Độ & Datum"
                    elif u_cad < 0.19:
                        op_stage = 2
                        datum_vo.Visibility = True
                        sk1_vo.Visibility = True
                        sk2_vo.Visibility = False
                        rib_vo.Visibility = False
                        blank_vo.Visibility = False
                        boss_vo.Visibility = False
                        cutter_vo.Visibility = False
                        fc_vos[pid].Visibility = False
                        op_text = f"{sc['desc']} · Phác thảo Biên Dạng 2D"
                    elif u_cad < 0.32:
                        op_stage = 3
                        p = ease_out_cubic((u_cad - 0.19) / 0.13)
                        datum_vo.Visibility = False
                        sk1_vo.Visibility = True
                        sk2_vo.Visibility = False
                        rib_vo.Visibility = False
                        blank_obj.Shape = st["extrude_primary_fn"](0.06 + 0.94 * p)
                        blank_vo.Transparency = 18
                        blank_vo.Visibility = True
                        boss_vo.Visibility = False
                        cutter_vo.Visibility = False
                        fc_vos[pid].Visibility = False
                        need_recompute = True
                        op_text = f"{sc['desc']} · Đùn Khối Cơ Sở (Pad)"
                    elif u_cad < 0.41:
                        op_stage = 4
                        if last_op_stage != 4:
                            blank_obj.Shape = st["blank_full"]
                            need_recompute = True
                        datum_vo.Visibility = False
                        sk1_vo.Visibility = False
                        sk2_vo.Visibility = True
                        rib_vo.Visibility = False
                        blank_vo.Visibility = True
                        boss_vo.Visibility = False
                        cutter_vo.Visibility = False
                        fc_vos[pid].Visibility = False
                        op_text = f"{sc['desc']} · Phác thảo Gờ & Bậc Phụ"
                    elif u_cad < 0.52:
                        op_stage = 5
                        p = ease_out_cubic((u_cad - 0.41) / 0.11)
                        datum_vo.Visibility = False
                        sk1_vo.Visibility = False
                        sk2_vo.Visibility = True
                        rib_vo.Visibility = False
                        blank_vo.Visibility = True
                        boss_obj.Shape = st["extrude_boss_fn"](0.08 + 0.92 * p)
                        boss_vo.Visibility = True
                        cutter_vo.Visibility = False
                        fc_vos[pid].Visibility = False
                        need_recompute = True
                        op_text = f"{sc['desc']} · Đùn Gờ & Bậc Định Vị"
                    elif u_cad < 0.62:
                        op_stage = 6
                        if last_op_stage != 6:
                            blank_obj.Shape = st["blank_with_boss"]
                            need_recompute = True
                        datum_vo.Visibility = False
                        sk1_vo.Visibility = False
                        sk2_vo.Visibility = False
                        rib_vo.Visibility = True
                        blank_vo.Visibility = True
                        boss_vo.Visibility = False
                        cutter_vo.Visibility = False
                        fc_vos[pid].Visibility = False
                        op_text = f"{sc['desc']} · Tạo Gân Tăng Cứng & Vát Cạnh"
                    elif u_cad < 0.74:
                        op_stage = 7
                        p = (u_cad - 0.62) / 0.12
                        datum_vo.Visibility = False
                        sk1_vo.Visibility = False
                        sk2_vo.Visibility = True
                        rib_vo.Visibility = False
                        boss_vo.Visibility = False
                        pv = st["plunge_vec"]
                        if p < 0.55:
                            if last_op_stage != 70:
                                blank_obj.Shape = st["blank_with_boss"]
                                cutter_obj.Shape = st["pocket_cutter"]
                                cutter_vo.ShapeColor = (1.0, 0.45, 0.10)
                                cutter_vo.LineColor = (1.0, 0.75, 0.25)
                                last_op_stage = 70
                                need_recompute = True
                            rem = 1.0 - ease_out_cubic(p / 0.55)
                            cutter_obj.Placement.Base = FreeCAD.Vector(
                                boff[0] + pv.x * rem, boff[1] + pv.y * rem, boff[2] + pv.z * rem
                            )
                            blank_vo.Visibility = True
                            cutter_vo.Visibility = True
                        else:
                            if last_op_stage != 71:
                                blank_obj.Shape = st["solid_after_pocket"]
                                last_op_stage = 71
                                need_recompute = True
                            blank_vo.Visibility = True
                            cutter_vo.Visibility = (p < 0.82)
                            rem = ease_out_cubic((p - 0.55) / 0.45) * 0.55
                            cutter_obj.Placement.Base = FreeCAD.Vector(
                                boff[0] + pv.x * rem, boff[1] + pv.y * rem, boff[2] + pv.z * rem
                            )
                        fc_vos[pid].Visibility = False
                        op_text = f"{sc['desc']} · Khoét Hốc & Rãnh Kỹ Thuật"
                    elif u_cad < 0.86:
                        op_stage = 8
                        p = (u_cad - 0.74) / 0.12
                        datum_vo.Visibility = False
                        sk1_vo.Visibility = False
                        sk2_vo.Visibility = False
                        rib_vo.Visibility = False
                        boss_vo.Visibility = False
                        pv = st["plunge_vec"]
                        if p < 0.52:
                            if last_op_stage != 80:
                                blank_obj.Shape = st["solid_after_pocket"]
                                cutter_obj.Shape = st["drill_cutter"]
                                cutter_vo.ShapeColor = (1.0, 0.22, 0.24)
                                cutter_vo.LineColor = (1.0, 0.58, 0.58)
                                last_op_stage = 80
                                need_recompute = True
                            rem = 1.0 - ease_out_cubic(p / 0.52)
                            cutter_obj.Placement.Base = FreeCAD.Vector(
                                boff[0] + pv.x * rem, boff[1] + pv.y * rem, boff[2] + pv.z * rem
                            )
                            blank_vo.Transparency = 22
                            blank_vo.Visibility = True
                            cutter_vo.Visibility = True
                            fc_vos[pid].Visibility = False
                        else:
                            if last_op_stage != 81:
                                blank_obj.Shape = st["solid_after_drills"]
                                blank_vo.Transparency = 42
                                last_op_stage = 81
                                need_recompute = True
                            cutter_vo.Visibility = False
                            blank_vo.Visibility = True
                            fc_vos[pid].Visibility = False
                        op_text = f"{sc['desc']} · Khoan Loạt Lỗ Định Vị"
                    elif u_cad < 0.94:
                        op_stage = 9
                        if last_op_stage != 90:
                            datum_vo.Visibility = False
                            sk1_vo.Visibility = False
                            sk2_vo.Visibility = False
                            rib_vo.Visibility = False
                            boss_vo.Visibility = False
                            cutter_vo.Visibility = False
                            blank_obj.Shape = st["solid_after_drills"]
                            blank_vo.Transparency = 50
                            blank_vo.Visibility = True
                            fc_vos[pid].DisplayMode = "Wireframe"
                            fc_vos[pid].LineColor = (0.0, 0.92, 1.0)
                            fc_vos[pid].LineWidth = 1.8
                            fc_vos[pid].Visibility = True
                            last_op_stage = 90
                            need_recompute = True
                        op_text = f"{sc['desc']} · Kiểm Tra Lưới & Biên Dạng"
                    else:
                        op_stage = 10
                        if last_op_stage != 95:
                            hide_helpers()
                            fc_vos[pid].DisplayMode = "Flat Lines"
                            fc_vos[pid].LineColor = (0.06, 0.08, 0.12)
                            fc_vos[pid].LineWidth = 1.4
                            fc_vos[pid].Transparency = 0
                            fc_vos[pid].Visibility = True
                            last_op_stage = 95
                        op_text = f"{sc['desc']} · Hoàn Thiện Chi Tiết 3D"

                    if op_stage in (1, 2, 3, 4, 5, 6):
                        last_op_stage = op_stage

                    set_camera(scene_bb.Center.x, scene_bb.Center.y, scene_bb.Center.z, scene_cam_h, az_deg=iso_az, el_deg=ISO_EL)
                    badge = f"TẬP {ep_num:02d}/10 · DỰNG PART {sc_idx + 1:02d}/{n_sc:02d}"
                    title = sc["title"]
                    subtitle = op_text
                    accent = (0, 224, 255, 255)
                    prog = u_cad

                else:
                    # ===== SUB-PHASE B: LOCK IN PLACE & SNAP COMPANION PARTS =====
                    if last_op_stage != 100:
                        hide_helpers()
                        fc_vos[pid].DisplayMode = "Flat Lines"
                        fc_vos[pid].LineColor = (0.06, 0.08, 0.12)
                        fc_vos[pid].LineWidth = 1.4
                        fc_vos[pid].Transparency = 0
                        fc_vos[pid].Visibility = True
                        fc_objs[pid].Placement.Base = orig_bases[pid]
                        last_op_stage = 100

                    u_mnt = (u_cycle - 0.82) / 0.18

                    # Companion fasteners/sub-parts snap in rapidly right around the newly built part
                    comps = sc["companions"]
                    n_c = len(comps)
                    for ci, (c_pid, c_off) in enumerate(comps):
                        c_t0 = 0.05 + 0.55 * (ci / float(max(1, n_c)))
                        c_t1 = min(1.0, c_t0 + 0.40)
                        if u_mnt < c_t0:
                            fc_vos[c_pid].Visibility = False
                        else:
                            fc_vos[c_pid].Visibility = True
                            cp = ease_out_cubic(min(1.0, (u_mnt - c_t0) / float(max(0.05, c_t1 - c_t0))))
                            crem = 1.0 - cp
                            cob = orig_bases[c_pid]
                            fc_objs[c_pid].Placement.Base = FreeCAD.Vector(
                                cob.x + c_off[0] * crem,
                                cob.y + c_off[1] * crem,
                                cob.z + c_off[2] * crem,
                            )

                    set_camera(scene_bb.Center.x, scene_bb.Center.y, scene_bb.Center.z, scene_cam_h, az_deg=iso_az, el_deg=ISO_EL)

                    badge = f"TẬP {ep_num:02d}/10 · LẮP TRỰC TIẾP {sc_idx + 1:02d}/{n_sc:02d}"
                    title = sc["title"]
                    subtitle = "Lắp ghép trực tiếp lên cụm máy ScopeX"
                    accent = (56, 189, 248, 255)
                    prog = u_mnt

            else:
                # ===== FINAL PHASE: COMPLETED MODULE IN ISOMETRIC VIEW + MOTION =====
                if last_op_stage != 200:
                    hide_helpers()
                    for item in active_items:
                        k = item["id"]
                        fc_vos[k].DisplayMode = "Flat Lines"
                        fc_vos[k].LineColor = (0.06, 0.08, 0.12)
                        fc_vos[k].LineWidth = 1.4
                        fc_vos[k].Transparency = 0
                        fc_vos[k].Visibility = True
                        fc_objs[k].Placement.Base = orig_bases[k]
                    last_op_stage = 200

                t_hero = (f_idx - build_end) / float(TOTAL_FRAMES - 1 - build_end)
                blend = ease_in_out_cubic(min(1.0, t_hero * 1.4))
                for item in context_items:
                    fc_vos[item["id"]].Transparency = int(78 - 38 * blend)
                    fc_vos[item["id"]].Visibility = True

                mot = ep_cfg.get("motion")
                mot_pids = set(mot["pids"]) if mot else set()
                s_wave = 0.5 * (1.0 - math.cos(2.0 * math.pi * t_hero))
                mv = mot["vec"] if mot else (0.0, 0.0, 0.0)

                for item in active_items:
                    k_pid = item["id"]
                    ob = orig_bases[k_pid]
                    if k_pid in mot_pids:
                        fc_objs[k_pid].Placement.Base = FreeCAD.Vector(
                            ob.x + mv[0] * s_wave, ob.y + mv[1] * s_wave, ob.z + mv[2] * s_wave
                        )
                    else:
                        fc_objs[k_pid].Placement.Base = ob

                set_camera(scene_bb.Center.x, scene_bb.Center.y, scene_bb.Center.z, scene_cam_h, az_deg=iso_az, el_deg=ISO_EL)

                badge = f"TẬP {ep_num:02d}/10 · HOÀN THIỆN CỤM ({len(active_items)} CHI TIẾT)"
                title = ep_cfg["ep_title"]
                subtitle = mot["label"] if mot else "Hoàn tất lắp ghép cụm máy · Góc nhìn Isometric"
                accent = (52, 211, 153, 255)
                prog = 1.0

        else:
            # ================= EPISODE 10: MASTER DRAW-AND-ASSEMBLE =================
            if f_idx < build_end:
                ch = master_chapters[0]
                for cand in master_chapters:
                    if cand["f0"] <= f_idx < cand["f1"]:
                        ch = cand
                        break
                c_idx = ch["idx"]
                u_ch = (f_idx - ch["f0"]) / float(max(1, ch["f1"] - ch["f0"] - 1))
                hpid = ch["hero_pid"]
                hmeta = ch["hero_meta"]
                hbb = hmeta["bbox"]
                hst = ch["hero_stages"]
                hoff = ch["hero_off"]

                if c_idx != last_cycle_idx:
                    # Keep all previous modules solidly assembled!
                    for prev_i in range(c_idx):
                        for pk in master_chapters[prev_i]["all_pids"]:
                            fc_vos[pk].DisplayMode = "Flat Lines"
                            fc_vos[pk].Transparency = 0
                            fc_vos[pk].Visibility = True
                            fc_objs[pk].Placement.Base = orig_bases[pk]
                    for fut_i in range(c_idx, len(master_chapters)):
                        for fk in master_chapters[fut_i]["all_pids"]:
                            fc_vos[fk].Visibility = False

                    workgrid_obj.Shape = ch["hero_wg"]
                    datum_obj.Shape = hst["datum_frame"]
                    sk1_obj.Shape = hst["sketch_1"]
                    sk2_obj.Shape = hst["sketch_2"]
                    rib_obj.Shape = hst["rib_sketch"]
                    set_helpers_offset(hoff)
                    last_cycle_idx = c_idx
                    last_op_stage = -1
                    need_recompute = True

                bx = hbb["cx"] + hoff[0]
                by = hbb["cy"] + hoff[1]
                bz = hbb["cz"] + hoff[2]
                build_cam_h = max(130.0, hbb["diag"] * 1.75)

                if u_ch < 0.50:
                    # Fast 6-step CAD build of the module's hero part
                    u_cad = u_ch / 0.50
                    workgrid_vo.Visibility = True
                    if u_cad < 0.16:
                        datum_vo.Visibility = True
                        sk1_vo.Visibility = True
                        blank_vo.Visibility = False
                        cutter_vo.Visibility = False
                        fc_vos[hpid].Visibility = False
                    elif u_cad < 0.36:
                        p = ease_out_cubic((u_cad - 0.16) / 0.20)
                        datum_vo.Visibility = False
                        sk1_vo.Visibility = True
                        blank_obj.Shape = hst["extrude_primary_fn"](0.10 + 0.90 * p)
                        blank_vo.Transparency = 18
                        blank_vo.Visibility = True
                        need_recompute = True
                    elif u_cad < 0.58:
                        if last_op_stage != 58:
                            blank_obj.Shape = hst["blank_with_boss"]
                            last_op_stage = 58
                            need_recompute = True
                        sk1_vo.Visibility = False
                        rib_vo.Visibility = True
                        blank_vo.Visibility = True
                    elif u_cad < 0.80:
                        if last_op_stage != 80:
                            blank_obj.Shape = hst["solid_after_pocket"]
                            cutter_obj.Shape = hst["drill_cutter"]
                            cutter_vo.ShapeColor = (1.0, 0.22, 0.24)
                            last_op_stage = 80
                            need_recompute = True
                        rib_vo.Visibility = False
                        p = (u_cad - 0.58) / 0.22
                        pv = hst["plunge_vec"]
                        rem = 1.0 - ease_out_cubic(min(1.0, p * 1.4))
                        cutter_obj.Placement.Base = FreeCAD.Vector(
                            hoff[0] + pv.x * rem, hoff[1] + pv.y * rem, hoff[2] + pv.z * rem
                        )
                        cutter_vo.Visibility = (p < 0.75)
                    else:
                        if last_op_stage != 95:
                            hide_helpers()
                            ob = orig_bases[hpid]
                            fc_objs[hpid].Placement.Base = FreeCAD.Vector(ob.x + hoff[0], ob.y + hoff[1], ob.z + hoff[2])
                            fc_vos[hpid].DisplayMode = "Flat Lines"
                            fc_vos[hpid].Transparency = 0
                            fc_vos[hpid].Visibility = True
                            last_op_stage = 95

                    # Full panoramic Front-Right Isometric framing
                    set_camera(full_bb.Center.x, full_bb.Center.y, full_bb.Center.z, full_bb.DiagonalLength * 1.44, az_deg=iso_az, el_deg=ISO_EL)

                    badge = f"TẬP 10/10 · DỰNG MODULE {ch['idx'] + 1}/9"
                    title = "ScopeX · Master Assembly"
                    subtitle = f"Dựng CAD nhanh: {ch['title']}"
                    accent = (0, 224, 255, 255)
                    prog = u_cad
                else:
                    # Immediate mount of hero + module parts onto the growing machine!
                    if last_op_stage != 100:
                        hide_helpers()
                        fc_vos[hpid].DisplayMode = "Flat Lines"
                        fc_vos[hpid].Transparency = 0
                        fc_vos[hpid].Visibility = True
                        last_op_stage = 100

                    u_mnt = (u_ch - 0.50) / 0.50
                    p_hero = ease_out_cubic(min(1.0, u_mnt / 0.45))
                    rem_h = 1.0 - p_hero
                    ob = orig_bases[hpid]
                    fc_objs[hpid].Placement.Base = FreeCAD.Vector(
                        ob.x + hoff[0] * rem_h, ob.y + hoff[1] * rem_h, ob.z + hoff[2] * rem_h
                    )

                    others = ch["other_parts"]
                    n_o = len(others)
                    for oi, (opid, ooff) in enumerate(others):
                        ot0 = 0.15 + 0.50 * (oi / float(max(1, n_o)))
                        ot1 = min(1.0, ot0 + 0.35)
                        if u_mnt < ot0:
                            fc_vos[opid].Visibility = False
                        else:
                            fc_vos[opid].Visibility = True
                            op = ease_out_cubic(min(1.0, (u_mnt - ot0) / float(max(0.05, ot1 - ot0))))
                            orem = 1.0 - op
                            oob = orig_bases[opid]
                            fc_objs[opid].Placement.Base = FreeCAD.Vector(
                                oob.x + ooff[0] * orem, oob.y + ooff[1] * orem, oob.z + ooff[2] * orem
                            )

                    set_camera(full_bb.Center.x, full_bb.Center.y, full_bb.Center.z, full_bb.DiagonalLength * 1.44, az_deg=iso_az, el_deg=ISO_EL)

                    badge = f"TẬP 10/10 · LẮP MODULE {ch['idx'] + 1}/9"
                    title = "ScopeX · Master Assembly"
                    subtitle = f"Lắp trực tiếp: {ch['title']}"
                    accent = (56, 189, 248, 255)
                    prog = u_mnt

            elif f_idx < 865:
                # X-Ray Translucent Shell Cutaway + 3-Axis Motion in Isometric View
                hide_helpers()
                t_x = (f_idx - build_end) / float(865 - build_end)
                if t_x < 0.18:
                    shell_tr = int(74 * (t_x / 0.18))
                elif t_x <= 0.82:
                    shell_tr = 74
                else:
                    shell_tr = int(74 * (1.0 - (t_x - 0.82) / 0.18))

                wave = 0.5 * (1.0 - math.cos(2.0 * math.pi * t_x))
                y_set = {"M01_SXG_YLinear_01", "M01_SXG_YLinear_03", "M01_SXG_YLinear_05", "M01_SXG_YLinear_06", "M01_SXG_YLinear_11", "M01_SXG_YLinear_12", "M01_SXG_YLinear_14"}
                x_set = {"M02_SXG_XLinear_02", "M02_SXG_XLinear_03", "M02_SXG_XLinear_04", "M02_SXG_XLinear_08", "M02_SXG_XLinear_10", "M02_SXG_XLinear_11", "M02_SXG_XLinear_12", "M03_SXG_TableSample_00", "M03_SXG_TableSample_01"}
                z_set = {"M04_SXG_ZLinear_04", "M04_SXG_ZLinear_06", "M04_SXG_ZLinear_07", "M04_SXG_ZLinear_09", "M04_SXG_ZLinear_10"}

                for item in active_items:
                    k_pid = item["id"]
                    ob = orig_bases[k_pid]
                    fc_vos[k_pid].Visibility = True
                    if item["module"] == "SXG_Shell":
                        fc_vos[k_pid].Transparency = max(0, min(80, shell_tr))
                        fc_objs[k_pid].Placement.Base = ob
                    elif k_pid in x_set:
                        fc_objs[k_pid].Placement.Base = FreeCAD.Vector(ob.x + 42.0 * wave, ob.y - 45.0 * wave, ob.z)
                    elif k_pid in y_set or item["module"] == "SXG_XLinear":
                        fc_objs[k_pid].Placement.Base = FreeCAD.Vector(ob.x, ob.y - 45.0 * wave, ob.z)
                    elif k_pid in z_set or item["module"] == "SXG_Lens":
                        fc_objs[k_pid].Placement.Base = FreeCAD.Vector(ob.x, ob.y, ob.z - 28.0 * wave)
                    else:
                        fc_objs[k_pid].Placement.Base = ob

                cam_h = full_bb.DiagonalLength * 1.44
                set_camera(full_bb.Center.x, full_bb.Center.y, full_bb.Center.z, cam_h, az_deg=iso_az, el_deg=ISO_EL)

                badge = "TẬP 10/10 · KIỂM TRA X-RAY ISOMETRIC"
                title = "ScopeX · Vận Hành 3 Trục"
                subtitle = "Kiểm tra phối hợp hệ cơ quang bên trong thân máy"
                accent = (0, 224, 255, 255)
                prog = 1.0
            else:
                # Final Solid Isometric Hero
                hide_helpers()
                for item in active_items:
                    k_pid = item["id"]
                    fc_vos[k_pid].Visibility = True
                    fc_vos[k_pid].Transparency = 0
                    fc_objs[k_pid].Placement.Base = orig_bases[k_pid]

                cam_h = full_bb.DiagonalLength * 1.42
                set_camera(full_bb.Center.x, full_bb.Center.y, full_bb.Center.z, cam_h, az_deg=iso_az, el_deg=ISO_EL)

                badge = f"TẬP 10/10 · HOÀN TẤT BẢN VẼ 3D ({len(active_items)} CHI TIẾT)"
                title = "ScopeX Automated Microscope"
                subtitle = "Hoàn thiện tổng thể máy · Góc nhìn Isometric"
                accent = (52, 211, 153, 255)
                prog = 1.0

        if need_recompute:
            doc.recompute()
        QtWidgets.QApplication.processEvents()
        view.saveImage(temp_png, WIDTH, HEIGHT, BG_COLOR)

        raw_img = Image.open(temp_png).convert("RGBA")
        final_rgb = draw_top_header_only(raw_img, badge, title, subtitle, accent, progress_val=prog)

        if preview_only:
            p_out = os.path.join(preview_dir, f"preview_f{f_idx:04d}.png")
            final_rgb.save(p_out)
            print(f"[EP{ep_num:02d} PREVIEW] Saved {p_out}", flush=True)
        else:
            ffmpeg_proc.stdin.write(final_rgb.tobytes())
            if f_idx % 150 == 0 or f_idx == TOTAL_FRAMES - 1:
                print(f"[EP{ep_num:02d}] Frame {f_idx + 1:03d}/{TOTAL_FRAMES} ({time.time() - t_start:.1f}s)", flush=True)

    if ffmpeg_proc is not None:
        ffmpeg_proc.stdin.close()
        stderr_bytes = ffmpeg_proc.stderr.read()
        ret = ffmpeg_proc.wait()
        if os.path.exists(temp_png):
            try:
                os.remove(temp_png)
            except Exception:
                pass
        if ret != 0:
            raise RuntimeError(f"FFmpeg failed on EP{ep_num:02d}: {stderr_bytes.decode('utf-8', 'ignore')[-600:]}")
        sz_mb = os.path.getsize(out_mp4) / (1024 * 1024)
        print(f"[EP{ep_num:02d} DONE] {out_mp4} ({sz_mb:.2f} MB) in {time.time() - t_start:.1f}s!", flush=True)

    os._exit(0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ep", type=int, required=True, help="Episode number 1..10")
    parser.add_argument("--preview", action="store_true", help="Render diagnostic preview PNGs only")
    args = parser.parse_args()
    run_episode(args.ep, preview_only=args.preview)
