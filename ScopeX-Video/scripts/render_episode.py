"""
Render any of the 10 ScopeX CAD Roadmap TikTok Episodes (30.0s, 900 frames @ 30fps, 1080x1920):
  - Clean 3D FreeCAD viewport
  - Top-only sleek CAD Header Card (NO bottom subtitle bar, per user specification)
  - 6-Step professional CAD feature modeling per featured part:
      1. Sketch 2D Biên dạng
      2. Đùn khối chính (Primary Pad / Extrude)
      3. Đùn gờ & bậc phụ (Secondary Boss Extrude)
      4. Khoét hốc & rãnh (3D Boolean Pocket Cut)
      5. Khoan loạt lỗ định vị (Multi-Hole Bore & Drill Cut + Wireframe)
      6. Hoàn thiện chi tiết CAD (Final Shaded Part)
  - Direct RGB24 streaming into FFmpeg -> H.264 MP4 (zero 9,000-PNG disk bloat)

Usage:
  D:\SoftWare\freecad\bin\python.exe render_episode.py --ep 2 [--preview]
"""
import os
import sys
import json
import math
import time
import argparse
import subprocess
from PIL import Image, ImageDraw, ImageFont
from PySide6 import QtWidgets
import FreeCAD
import FreeCADGui
import Part

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from episodes_config import EPISODES
from cad_feature_engine import build_part_cad_stages

MANIFEST_PATH = r"C:\Users\kemch\.gemini\antigravity\brain\cd829967-d905-4a20-b76c-f8d71c008cc3\scratch\all_parts_cache\all_manifest.json"
SCRATCH_DIR = r"C:\Users\kemch\.gemini\antigravity\brain\cd829967-d905-4a20-b76c-f8d71c008cc3\scratch"
OUT_DIR = r"d:\GITHUB\Video-Content\ScopeX-Video\output\ScopeX_10_Episodes"
FFMPEG_EXE = r"C:\Users\kemch\AppData\Local\Programs\Python\Python311\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe"

WIDTH = 1080
HEIGHT = 1920
FPS = 30
TOTAL_FRAMES = 900  # 30.0s @ 30fps
BG_COLOR = "#0d131f"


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


def compute_fly_offset(part_meta, mod_center, dist_scale=1.0):
    bb = part_meta["bbox"]
    u = part_meta["label"].upper()
    dx = bb["cx"] - mod_center[0]
    dy = bb["cy"] - mod_center[1]
    dz = bb["cz"] - mod_center[2]

    # Realistic mechanical axis heuristics
    if "SCREW" in u or "SRCEW" in u or "OTS" in u or "LEADSCREW" in u:
        ax = part_meta["features"]["principal_axis"]
        if ax == "Y":
            return (0.0, -160.0 * dist_scale, 0.0)
        if ax == "X":
            return (-160.0 * dist_scale, 0.0, 0.0)
        return (0.0, 0.0, 150.0 * dist_scale)
    if "STEPPER" in u or "COUPLING" in u:
        if abs(dy) >= abs(dx):
            return (0.0, (-130.0 if dy <= 0 else 130.0) * dist_scale, 25.0)
        return ((-130.0 if dx <= 0 else 130.0) * dist_scale, 0.0, 25.0)
    if part_meta["module"] == "SXG_Shell":
        if "SIDELEFT" in u:
            return (-150.0 * dist_scale, 0.0, 35.0)
        if "SIDERIGHT" in u:
            return (150.0 * dist_scale, 0.0, 35.0)
        if "REAR" in u and "ROOF" not in u:
            return (0.0, -150.0 * dist_scale, 35.0)
        if "FRONT" in u and "ROOF" not in u:
            return (0.0, 150.0 * dist_scale, 35.0)
        return (0.0, 0.0, 150.0 * dist_scale)
    if part_meta["module"] == "SXG_Elec":
        return (dx * 0.35, -135.0 * dist_scale, 45.0)

    # General radial + upward explosion vector
    vx = dx * 0.75
    vy = dy * 0.75
    vz = max(65.0, abs(dz) * 0.8 + 75.0)
    mag = math.sqrt(vx * vx + vy * vy + vz * vz)
    target = 125.0 * dist_scale
    if mag < 1.0:
        return (0.0, 0.0, target)
    return (vx / mag * target, vy / mag * target, max(35.0, vz / mag * target))


def draw_top_header_only(img_rgba, badge_text, title_text, sub_text, accent_rgba, progress_val=None):
    """
    Draws ONLY the sleek top header card (y=145..340) with subtle progress underline.
    Bottom of the frame is kept 100% free of subtitle boxes per user request.
    """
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
    # Left accent bar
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

    # Ultra-clean thin progress line integrated inside the bottom edge of the top card
    if progress_val is not None:
        px0, px1 = card_x0 + 30, card_x1 - 30
        py0, py1 = card_y1 - 14, card_y1 - 8
        draw.rounded_rectangle([px0, py0, px1, py1], radius=3, fill=(30, 44, 66, 200))
        pw = int((px1 - px0) * max(0.03, min(1.0, progress_val)))
        draw.rounded_rectangle([px0, py0, px0 + pw, py1], radius=3, fill=accent_rgba)

    return Image.alpha_composite(img_rgba, overlay).convert("RGB")


FONT_BADGE = load_mono_font(23)
FONT_TITLE = load_font(42, bold=True)
FONT_SUB = load_font(28, bold=False)


def run_episode(ep_num, preview_only=False):
    t_start = time.time()
    ep_cfg = next(e for e in EPISODES if e["ep"] == ep_num)
    os.makedirs(OUT_DIR, exist_ok=True)
    preview_dir = os.path.join(SCRATCH_DIR, f"preview_ep{ep_num:02d}")
    if preview_only:
        os.makedirs(preview_dir, exist_ok=True)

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

    # Floor & local workgrid + 6-step CAD helper objects
    grid_obj = doc.addObject("Part::Feature", "AssemblyGrid")
    grid_obj.Shape = make_floor_grid(
        full_bb.XMin, full_bb.XMax, full_bb.YMin, full_bb.YMax, full_bb.ZMin - 4.0, step=40.0
    )
    grid_vo = gdoc.getObject("AssemblyGrid")
    grid_vo.DisplayMode = "Wireframe"
    grid_vo.LineColor = (0.16, 0.23, 0.34)
    grid_vo.LineWidth = 1.0
    grid_vo.Visibility = False

    workgrid_obj = doc.addObject("Part::Feature", "WorkGrid")
    workgrid_vo = gdoc.getObject("WorkGrid")
    workgrid_vo.DisplayMode = "Wireframe"
    workgrid_vo.LineColor = (0.17, 0.25, 0.37)
    workgrid_vo.LineWidth = 1.0
    workgrid_vo.Visibility = False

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

    def set_camera(cx, cy, cz, height, az_deg, el_deg=30.0, dist=1400.0):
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

    # Prebuild 6-step CAD stages for featured showcase parts
    showcase_list = ep_cfg.get("showcase", [])
    for sc in showcase_list:
        pmeta = parts_by_id[sc["pid"]]
        sc["stages"] = build_part_cad_stages(pmeta)
        sc["workgrid"] = make_local_workgrid(pmeta["bbox"])

    # Build assembly schedule
    if not is_master:
        mod_center = (active_bb.Center.x, active_bb.Center.y, active_bb.Center.z)
        # Sort active parts bottom-to-top (zmin) for natural mechanical stacking
        sorted_active = sorted(active_items, key=lambda m: (m["bbox"]["zmin"], m["id"]))
        n_act = len(sorted_active)
        asm_start, asm_end = 540, 795
        dur = max(24, min(42, int((asm_end - asm_start) * 0.30)))
        span_avail = max(1, (asm_end - asm_start) - dur)
        asm_schedule = []
        for i, item in enumerate(sorted_active):
            f0 = asm_start + int(span_avail * (i / float(max(1, n_act - 1))))
            f1 = f0 + dur
            off = compute_fly_offset(item, mod_center)
            asm_schedule.append((item["id"], f0, f1, off, item["label"]))
    else:
        # EP 10 Master Assembly: 9 chapters across frames 0..675
        mod_order = [
            ("SXG_Frame",       "1/9 · Khung Đế Chịu Lực 2020"),
            ("SXG_YLinear",     "2/9 · Bàn Trượt Tuyến Tính Trục Y"),
            ("SXG_XLinear",     "3/9 · Cổng Trượt Tuyến Tính Trục X"),
            ("SXG_TableSample", "4/9 · Bàn Gá Tiêu Bản & Lam Kính"),
            ("SXG_ZLinear",     "5/9 · Trụ Nâng Hạ Lấy Nét Trục Z"),
            ("SXG_LED",         "6/9 · Nguồn Sáng LED & Khẩu Độ Iris Kép"),
            ("SXG_Lens",        "7/9 · Mâm Xoay Vật Kính 10x · 40x · 100x"),
            ("SXG_Elec",        "8/9 · Trung Tâm Điều Khiển Pi 3B & Arduino"),
            ("SXG_Shell",       "9/9 · Hệ Vỏ Máy Công Nghiệp ScopeX"),
        ]
        master_end = 675
        chap_len = master_end // len(mod_order)  # 75 frames = 2.5s per module
        asm_schedule = []
        mod_chapter_titles = {}
        mc_global = (full_bb.Center.x, full_bb.Center.y, full_bb.Center.z)
        for c_idx, (m_name, c_title) in enumerate(mod_order):
            c_f0 = c_idx * chap_len
            c_f1 = (c_idx + 1) * chap_len
            mod_chapter_titles[(c_f0, c_f1)] = c_title
            m_parts = sorted(
                [m for m in active_items if m["module"] == m_name],
                key=lambda x: (x["bbox"]["zmin"], x["id"]),
            )
            dur = 26
            avail = max(1, (c_f1 - c_f0) - dur)
            for j, item in enumerate(m_parts):
                f0 = c_f0 + int(avail * (j / float(max(1, len(m_parts) - 1))))
                f1 = f0 + dur
                off = compute_fly_offset(item, mc_global, dist_scale=1.15)
                asm_schedule.append((item["id"], f0, f1, off, c_title))

    # Choose frames to render
    if preview_only:
        if not is_master:
            # 6 stages of first showcase part + 1 mid-assembly + 1 final hero
            f_per_part = 540 // len(showcase_list)
            frame_indices = [
                int(f_per_part * 0.07),
                int(f_per_part * 0.26),
                int(f_per_part * 0.42),
                int(f_per_part * 0.56),
                int(f_per_part * 0.74),
                int(f_per_part * 0.92),
                675,
                855,
            ]
        else:
            frame_indices = [60, 220, 420, 620, 735, 865]
        ffmpeg_proc = None
    else:
        frame_indices = list(range(TOTAL_FRAMES))
        ffmpeg_proc = subprocess.Popen(
            [
                FFMPEG_EXE, "-y",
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

    phase1_end = 0 if is_master else 540
    last_sc_idx = -1
    last_op_stage = -1

    for f_idx in frame_indices:
        need_recompute = False

        if not is_master and f_idx < phase1_end:
            # ================= PHASE 1: 6-STEP PRO CAD PART MODELING =================
            grid_vo.Visibility = False
            n_sc = len(showcase_list)
            f_per_sc = phase1_end // n_sc
            sc_idx = min(n_sc - 1, f_idx // f_per_sc)
            local_f = f_idx - sc_idx * f_per_sc
            sc_len = (phase1_end - sc_idx * f_per_sc) if sc_idx == n_sc - 1 else f_per_sc
            u = local_f / float(max(1, sc_len - 1))

            sc = showcase_list[sc_idx]
            pid = sc["pid"]
            pmeta = parts_by_id[pid]
            bb = pmeta["bbox"]
            st = sc["stages"]

            if sc_idx != last_sc_idx:
                for k_pid, vo in fc_vos.items():
                    vo.Visibility = False
                    fc_objs[k_pid].Placement.Base = orig_bases[k_pid]
                workgrid_obj.Shape = sc["workgrid"]
                workgrid_vo.Visibility = True
                sk1_obj.Shape = st["sketch_1"]
                sk2_obj.Shape = st["sketch_2"]
                cutter_obj.Placement.Base = FreeCAD.Vector(0, 0, 0)
                last_sc_idx = sc_idx
                last_op_stage = -1
                need_recompute = True

            az = sc["az0"] + (sc["az1"] - sc["az0"]) * ease_in_out_cubic(u)
            cam_h = max(85.0, bb["diag"] * sc["zoom"])

            if u < 0.14:
                # Stage 1: Base 2D Sketch
                op_stage = 1
                sk1_vo.Visibility = True
                sk2_vo.Visibility = False
                blank_vo.Visibility = False
                boss_vo.Visibility = False
                cutter_vo.Visibility = False
                fc_vos[pid].Visibility = False
                op_text = f"{sc['desc']} · Phác thảo Sketch 2D"
            elif u < 0.32:
                # Stage 2: Primary Solid Pad / Extrude
                op_stage = 2
                p = ease_out_cubic((u - 0.14) / 0.18)
                sk1_vo.Visibility = True
                sk2_vo.Visibility = False
                blank_obj.Shape = st["extrude_primary_fn"](0.06 + 0.94 * p)
                blank_vo.Transparency = 18
                blank_vo.Visibility = True
                boss_vo.Visibility = False
                cutter_vo.Visibility = False
                fc_vos[pid].Visibility = False
                need_recompute = True
                op_text = f"{sc['desc']} · Lệnh Đùn khối chính (Pad)"
            elif u < 0.48:
                # Stage 3: Secondary Boss / Step Extrude
                op_stage = 3
                p = ease_out_cubic((u - 0.32) / 0.16)
                if last_op_stage != 3:
                    blank_obj.Shape = st["blank_full"]
                sk1_vo.Visibility = False
                sk2_vo.Visibility = True
                blank_vo.Visibility = True
                boss_obj.Shape = st["extrude_boss_fn"](0.08 + 0.92 * p)
                boss_vo.Visibility = True
                cutter_vo.Visibility = False
                fc_vos[pid].Visibility = False
                need_recompute = True
                op_text = f"{sc['desc']} · Lệnh Đùn gờ & Bậc định vị"
            elif u < 0.66:
                # Stage 4: 3D Boolean Pocket / Slot Cut
                op_stage = 4
                p = (u - 0.48) / 0.18
                sk1_vo.Visibility = False
                sk2_vo.Visibility = True
                boss_vo.Visibility = False
                pv = st["plunge_vec"]
                if p < 0.55:
                    # Cutter plunges smoothly into solid
                    if last_op_stage != 40:
                        blank_obj.Shape = st["blank_with_boss"]
                        cutter_obj.Shape = st["pocket_cutter"]
                        cutter_vo.ShapeColor = (1.0, 0.45, 0.10)
                        cutter_vo.LineColor = (1.0, 0.75, 0.25)
                        last_op_stage = 40
                        need_recompute = True
                    rem = 1.0 - ease_out_cubic(p / 0.55)
                    cutter_obj.Placement.Base = FreeCAD.Vector(pv.x * rem, pv.y * rem, pv.z * rem)
                    blank_vo.Visibility = True
                    cutter_vo.Visibility = True
                else:
                    # Cavity is now carved out! Cutter lifts & disappears
                    if last_op_stage != 41:
                        blank_obj.Shape = st["solid_after_pocket"]
                        last_op_stage = 41
                        need_recompute = True
                    blank_vo.Visibility = True
                    cutter_vo.Visibility = (p < 0.80)
                    rem = ease_out_cubic((p - 0.55) / 0.45) * 0.6
                    cutter_obj.Placement.Base = FreeCAD.Vector(pv.x * rem, pv.y * rem, pv.z * rem)
                fc_vos[pid].Visibility = False
                op_text = f"{sc['desc']} · Lệnh Khoét hốc & Hạ rãnh (Pocket)"
            elif u < 0.84:
                # Stage 5: Multi-Hole Bore / Drill Cut + Precision Wireframe
                op_stage = 5
                p = (u - 0.66) / 0.18
                sk1_vo.Visibility = False
                sk2_vo.Visibility = False
                boss_vo.Visibility = False
                pv = st["plunge_vec"]
                if p < 0.52:
                    if last_op_stage != 50:
                        blank_obj.Shape = st["solid_after_pocket"]
                        cutter_obj.Shape = st["drill_cutter"]
                        cutter_vo.ShapeColor = (1.0, 0.22, 0.24)
                        cutter_vo.LineColor = (1.0, 0.58, 0.58)
                        last_op_stage = 50
                        need_recompute = True
                    rem = 1.0 - ease_out_cubic(p / 0.52)
                    cutter_obj.Placement.Base = FreeCAD.Vector(pv.x * rem, pv.y * rem, pv.z * rem)
                    blank_vo.Transparency = 22
                    blank_vo.Visibility = True
                    cutter_vo.Visibility = True
                    fc_vos[pid].Visibility = False
                else:
                    if last_op_stage != 51:
                        blank_obj.Shape = st["solid_after_drills"]
                        blank_vo.Transparency = 45
                        fc_vos[pid].DisplayMode = "Wireframe"
                        fc_vos[pid].LineColor = (0.0, 0.92, 1.0)
                        fc_vos[pid].LineWidth = 1.8
                        fc_vos[pid].Visibility = True
                        last_op_stage = 51
                        need_recompute = True
                    cutter_vo.Visibility = False
                    blank_vo.Visibility = True
                op_text = f"{sc['desc']} · Khoét & Khoan {st['hole_count']} lỗ định vị"
            else:
                # Stage 6: Final Real CAD Part!
                if last_op_stage != 60:
                    sk1_vo.Visibility = False
                    sk2_vo.Visibility = False
                    blank_vo.Visibility = False
                    boss_vo.Visibility = False
                    cutter_vo.Visibility = False
                    fc_vos[pid].DisplayMode = "Flat Lines"
                    fc_vos[pid].LineColor = (0.06, 0.08, 0.12)
                    fc_vos[pid].LineWidth = 1.4
                    fc_vos[pid].Visibility = True
                    last_op_stage = 60
                p_pop = (u - 0.84) / 0.16
                cam_h *= (1.0 - 0.05 * math.sin(math.pi * min(1.0, p_pop * 1.4)))
                op_text = f"{sc['desc']} · Hoàn thiện chi tiết 3D CAD"

            if op_stage in (1, 2, 3):
                last_op_stage = op_stage

            set_camera(bb["cx"], bb["cy"], bb["cz"], cam_h, az, el_deg=sc["el"])
            badge = f"TẬP {ep_num:02d}/10 · DỰNG PART {sc_idx + 1:02d}/{n_sc:02d}"
            title = sc["title"]
            subtitle = op_text
            accent = (0, 224, 255, 255)
            prog = u

        elif not is_master:
            # ================= PHASE 2 & 3: MODULE ASSEMBLY & MOTION =================
            if last_op_stage != 100:
                workgrid_vo.Visibility = False
                sk1_vo.Visibility = False
                sk2_vo.Visibility = False
                blank_vo.Visibility = False
                boss_vo.Visibility = False
                cutter_vo.Visibility = False
                grid_vo.Visibility = True
                for item in active_items:
                    k = item["id"]
                    fc_vos[k].DisplayMode = "Flat Lines"
                    fc_vos[k].LineColor = (0.06, 0.08, 0.12)
                    fc_vos[k].LineWidth = 1.4
                    fc_vos[k].Transparency = 0
                    fc_vos[k].Visibility = False
                for item in context_items:
                    k = item["id"]
                    fc_vos[k].DisplayMode = "Flat Lines"
                    fc_vos[k].Transparency = 76
                    fc_vos[k].Visibility = True
                    fc_objs[k].Placement.Base = orig_bases[k]
                last_op_stage = 100

            target_bb = full_bb if (context_items and f_idx >= 795) else active_bb
            # Smoothly blend camera center from active_bb to full_bb in Phase 3
            if f_idx < 795:
                t_asm = (f_idx - 540) / float(795 - 540)
                done_cnt = 0
                cur_part_name = ep_cfg["ep_title"]
                for k_pid, f0, f1, off, plabel in asm_schedule:
                    ob = orig_bases[k_pid]
                    if f_idx < f0:
                        fc_vos[k_pid].Visibility = False
                    elif f_idx >= f1:
                        fc_vos[k_pid].Visibility = True
                        fc_objs[k_pid].Placement.Base = ob
                        done_cnt += 1
                    else:
                        fc_vos[k_pid].Visibility = True
                        p = ease_out_cubic((f_idx - f0) / float(f1 - f0))
                        rem = 1.0 - p
                        fc_objs[k_pid].Placement.Base = FreeCAD.Vector(
                            ob.x + off[0] * rem, ob.y + off[1] * rem, ob.z + off[2] * rem
                        )
                        cur_part_name = plabel

                az = ep_cfg["asm_az0"] + (ep_cfg["asm_az1"] - ep_cfg["asm_az0"]) * ease_in_out_cubic(t_asm)
                cam_h = active_bb.DiagonalLength * (ep_cfg["asm_zoom"] + 0.22 * (1.0 - ease_out_cubic(t_asm)))
                set_camera(active_bb.Center.x, active_bb.Center.y, active_bb.Center.z, cam_h, az, el_deg=ep_cfg["asm_el"])

                badge = f"TẬP {ep_num:02d}/10 · LẮP RÁP {done_cnt:02d}/{len(active_items):02d} CHI TIẾT"
                title = ep_cfg["ep_title"]
                subtitle = f"Đang lắp ghép: {cur_part_name}"
                accent = (56, 189, 248, 255)
                prog = t_asm
            else:
                # Phase 3: Hero Orbit + Kinematic Motion / Integrated Context
                t_hero = (f_idx - 795) / float(TOTAL_FRAMES - 1 - 795)
                blend = ease_in_out_cubic(min(1.0, t_hero * 1.6))
                for item in context_items:
                    fc_vos[item["id"]].Transparency = int(76 - 38 * blend)

                mot = ep_cfg.get("motion")
                mot_pids = set(mot["pids"]) if mot else set()
                s_wave = 0.5 * (1.0 - math.cos(2.0 * math.pi * t_hero))
                mv = mot["vec"] if mot else (0.0, 0.0, 0.0)

                for item in active_items:
                    k_pid = item["id"]
                    ob = orig_bases[k_pid]
                    fc_vos[k_pid].Visibility = True
                    if k_pid in mot_pids:
                        fc_objs[k_pid].Placement.Base = FreeCAD.Vector(
                            ob.x + mv[0] * s_wave, ob.y + mv[1] * s_wave, ob.z + mv[2] * s_wave
                        )
                    else:
                        fc_objs[k_pid].Placement.Base = ob

                cx = active_bb.Center.x + (target_bb.Center.x - active_bb.Center.x) * blend * 0.55
                cy = active_bb.Center.y + (target_bb.Center.y - active_bb.Center.y) * blend * 0.55
                cz = active_bb.Center.z + (target_bb.Center.z - active_bb.Center.z) * blend * 0.55
                d_blend = active_bb.DiagonalLength + (target_bb.DiagonalLength - active_bb.DiagonalLength) * blend * 0.55

                az = ep_cfg["asm_az1"] - 22.0 * ease_in_out_cubic(t_hero)
                cam_h = d_blend * (ep_cfg["asm_zoom"] - 0.06 * math.sin(math.pi * t_hero))
                set_camera(cx, cy, cz, cam_h, az, el_deg=ep_cfg["asm_el"])

                badge = f"TẬP {ep_num:02d}/10 · HOÀN THIỆN KHỐI ({len(active_items)} CHI TIẾT)"
                title = ep_cfg["ep_title"]
                subtitle = mot["label"] if mot else "Kiểm tra tổng thể & Liên kết cụm máy ScopeX"
                accent = (52, 211, 153, 255)
                prog = 1.0

        else:
            # ================= EPISODE 10: GRAND MASTER 158-PART ASSEMBLY =================
            if last_op_stage != 200:
                workgrid_vo.Visibility = False
                sk1_vo.Visibility = False
                sk2_vo.Visibility = False
                blank_vo.Visibility = False
                boss_vo.Visibility = False
                cutter_vo.Visibility = False
                grid_vo.Visibility = True
                last_op_stage = 200

            if f_idx < 675:
                t_m = f_idx / 675.0
                done_cnt = 0
                chap_label = "1/9 · Khung Đế Chịu Lực 2020"
                for (cf0, cf1), ctitle in mod_chapter_titles.items():
                    if cf0 <= f_idx < cf1:
                        chap_label = ctitle
                        break

                for k_pid, f0, f1, off, _ in asm_schedule:
                    ob = orig_bases[k_pid]
                    fc_vos[k_pid].Transparency = 0
                    if f_idx < f0:
                        fc_vos[k_pid].Visibility = False
                    elif f_idx >= f1:
                        fc_vos[k_pid].Visibility = True
                        fc_objs[k_pid].Placement.Base = ob
                        done_cnt += 1
                    else:
                        fc_vos[k_pid].Visibility = True
                        p = ease_out_cubic((f_idx - f0) / float(f1 - f0))
                        rem = 1.0 - p
                        fc_objs[k_pid].Placement.Base = FreeCAD.Vector(
                            ob.x + off[0] * rem, ob.y + off[1] * rem, ob.z + off[2] * rem
                        )

                az = -62.0 + 118.0 * ease_in_out_cubic(t_m)  # Smooth sweep from Rear-Right (-62) to Front-Right (+56)
                el = 33.0 - 6.0 * ease_in_out_cubic(t_m)
                cam_h = full_bb.DiagonalLength * (1.58 - 0.14 * ease_in_out_cubic(t_m))
                set_camera(full_bb.Center.x, full_bb.Center.y, full_bb.Center.z, cam_h, az, el_deg=el)

                badge = f"TẬP 10/10 · TỔNG LẮP RÁP {done_cnt:03d}/{len(active_items):03d} CHI TIẾT"
                title = "ScopeX · Master Assembly"
                subtitle = f"Lộ trình hoàn thiện: {chap_label}"
                accent = (56, 189, 248, 255)
                prog = t_m

            elif f_idx < 795:
                # X-Ray Translucent Shell Cutaway + Simultaneous 3-Axis Motion!
                t_x = (f_idx - 675) / float(795 - 675)
                shell_tr = int(74 * math.sin(math.pi * min(1.0, t_x * 1.15))) if t_x > 0.88 else 74
                if t_x < 0.15:
                    shell_tr = int(74 * (t_x / 0.15))
                elif t_x <= 0.85:
                    shell_tr = 74
                else:
                    shell_tr = int(74 * (1.0 - (t_x - 0.85) / 0.15))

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

                az = 56.0 - 28.0 * ease_in_out_cubic(t_x)
                cam_h = full_bb.DiagonalLength * 1.40
                set_camera(full_bb.Center.x, full_bb.Center.y, full_bb.Center.z, cam_h, az, el_deg=27.0)

                badge = f"TẬP 10/10 · GÓC NHÌN X-RAY XUYÊN THẤU"
                title = "ScopeX · Vận Hành Cơ Quang 3 Trục"
                subtitle = "Kiểm tra phối hợp Bàn XY · Trụ lấy nét Z · Cụm Vật kính"
                accent = (0, 224, 255, 255)
                prog = 1.0
            else:
                # Final Solid Hero Showcase!
                t_f = (f_idx - 795) / float(TOTAL_FRAMES - 1 - 795)
                for item in active_items:
                    k_pid = item["id"]
                    fc_vos[k_pid].Visibility = True
                    fc_vos[k_pid].Transparency = 0
                    fc_objs[k_pid].Placement.Base = orig_bases[k_pid]

                az = 28.0 + 34.0 * ease_in_out_cubic(t_f)
                cam_h = full_bb.DiagonalLength * (1.40 - 0.05 * math.sin(math.pi * t_f))
                set_camera(full_bb.Center.x, full_bb.Center.y, full_bb.Center.z, cam_h, az, el_deg=26.0)

                badge = f"TẬP 10/10 · HOÀN TẤT BẢN VẼ 3D ({len(active_items)} CHI TIẾT)"
                title = "ScopeX Automated Microscope"
                subtitle = "Sẵn sàng chuyển sang gia công & lắp ráp thực tế"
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
    parser.add_argument("--preview", action="store_true", help="Render 8 diagnostic preview PNGs only")
    args = parser.parse_args()
    run_episode(args.ep, preview_only=args.preview)
