"""
Render 600 clean 3D viewport frames (1080x1920, 30fps = 20.0s) from FreeCAD
for ScopeX-Grantry TikTok draft (SXG-Frame + SXG-YLinear):
  - Phase 1 (0.0s - 10.4s, frames 0..311): 6 representative parts modeled via
    4 symbolic CAD commands (Sketch 2D -> Pad/Extrude -> Pocket/Cut + Wireframe -> Final Part)
  - Phase 2 (10.4s - 18.0s, frames 312..539): All 22 parts assemble in 8 mechanical waves
  - Phase 3 (18.0s - 20.0s, frames 540..599): Hero orbit + working Y-axis linear motion test
"""
import os
import sys
import json
import math
import time
from PySide6 import QtWidgets
import FreeCAD
import FreeCADGui
import Part

MANIFEST_PATH = r"C:\Users\kemch\.gemini\antigravity\brain\cd829967-d905-4a20-b76c-f8d71c008cc3\scratch\parts_cache\manifest.json"
RAW_FRAMES_DIR = r"C:\Users\kemch\.gemini\antigravity\brain\cd829967-d905-4a20-b76c-f8d71c008cc3\scratch\frames_raw"
TIMELINE_JSON = r"C:\Users\kemch\.gemini\antigravity\brain\cd829967-d905-4a20-b76c-f8d71c008cc3\scratch\timeline_meta.json"

WIDTH = 1080
HEIGHT = 1920
FPS = 30
TOTAL_FRAMES = 600
BG_COLOR = "#0e1420"


def ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def pick_cad_color(label, module):
    u = label.upper()
    if module == "SXG_Frame":
        return (0.76, 0.80, 0.85)
    if "BASE" in u and "SUPPORT" not in u:
        return (0.64, 0.70, 0.78)
    if "RAIL" in u:
        return (0.50, 0.56, 0.63)
    if "BLOCKMGN" in u or "GUIDE BLOCK" in u:
        return (0.16, 0.66, 0.42)
    if "KP0" in u:
        return (0.40, 0.44, 0.50)
    if "NUTT" in u:
        return (0.88, 0.69, 0.24)
    if "OTS" in u or "SCREW" in u:
        return (0.86, 0.89, 0.93)
    if "STEPPER" in u:
        return (0.23, 0.26, 0.32)
    if "COUPLING" in u:
        return (0.83, 0.86, 0.91)
    if "SENSOR" in u:
        return (0.90, 0.30, 0.24)
    return (0.24, 0.55, 0.88)


def make_rect_wire_xy(xmin, xmax, ymin, ymax, z):
    pts = [
        FreeCAD.Vector(xmin, ymin, z),
        FreeCAD.Vector(xmax, ymin, z),
        FreeCAD.Vector(xmax, ymax, z),
        FreeCAD.Vector(xmin, ymax, z),
        FreeCAD.Vector(xmin, ymin, z),
    ]
    return Part.makePolygon(pts)


def make_rect_wire_xz(xmin, xmax, zmin, zmax, y):
    pts = [
        FreeCAD.Vector(xmin, y, zmin),
        FreeCAD.Vector(xmax, y, zmin),
        FreeCAD.Vector(xmax, y, zmax),
        FreeCAD.Vector(xmin, y, zmax),
        FreeCAD.Vector(xmin, y, zmin),
    ]
    return Part.makePolygon(pts)


def make_circle_xz(cx, cz, y, r):
    return Part.makeCircle(r, FreeCAD.Vector(cx, y, cz), FreeCAD.Vector(0, 1, 0))


def make_circle_xy(cx, cy, z, r):
    return Part.makeCircle(r, FreeCAD.Vector(cx, cy, z), FreeCAD.Vector(0, 0, 1))


def make_floor_grid(xmin, xmax, ymin, ymax, z, step=40.0):
    edges = []
    pad = 50.0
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
    span = max(bb["xlen"], bb["ylen"], bb["zlen"]) * (1.0 + pad_ratio)
    half = span * 0.5
    step = span / divisions
    edges = []
    for i in range(divisions + 1):
        off = -half + i * step
        edges.append(Part.makeLine(FreeCAD.Vector(cx - half, cy + off, z), FreeCAD.Vector(cx + half, cy + off, z)))
        edges.append(Part.makeLine(FreeCAD.Vector(cx + off, cy - half, z), FreeCAD.Vector(cx + off, cy + half, z)))
    return Part.makeCompound(edges)


def build_symbolic_shapes(kind, bb_a, bb_b=None):
    if kind == "frame_2020":
        x0, x1 = bb_a["xmin"], bb_a["xmax"]
        z0, z1 = bb_a["zmin"], bb_a["zmax"]
        y0, ylen = bb_a["ymin"], bb_a["ylen"]
        cx, cz = bb_a["cx"], bb_a["cz"]
        sk_parts = [
            make_rect_wire_xz(x0, x1, z0, z1, y0),
            make_rect_wire_xz(x0 + 3.5, x1 - 3.5, z0 + 3.5, z1 - 3.5, y0),
            make_circle_xz(cx, cz, y0, 2.5),
            Part.makeLine(FreeCAD.Vector(x0, y0, z0), FreeCAD.Vector(x1, y0, z1)),
            Part.makeLine(FreeCAD.Vector(x1, y0, z0), FreeCAD.Vector(x0, y0, z1)),
        ]
        sketch = Part.makeCompound(sk_parts)

        def extrude_fn(p):
            cur_y = max(4.0, ylen * p)
            return Part.makeBox(bb_a["xlen"], cur_y, bb_a["zlen"], FreeCAD.Vector(x0, y0, z0))

        base = Part.makeBox(bb_a["xlen"], ylen, bb_a["zlen"], FreeCAD.Vector(x0, y0, z0))
        s_top = Part.makeBox(6.0, ylen + 2, 5.5, FreeCAD.Vector(cx - 3.0, y0 - 1, z1 - 5.5))
        s_bot = Part.makeBox(6.0, ylen + 2, 5.5, FreeCAD.Vector(cx - 3.0, y0 - 1, z0))
        s_lft = Part.makeBox(5.5, ylen + 2, 6.0, FreeCAD.Vector(x0, y0 - 1, cz - 3.0))
        s_rgt = Part.makeBox(5.5, ylen + 2, 6.0, FreeCAD.Vector(x1 - 5.5, y0 - 1, cz - 3.0))
        cut_solid = base.cut(Part.makeCompound([s_top, s_bot, s_lft, s_rgt]))
        return sketch, extrude_fn, cut_solid

    elif kind == "base_plate":
        x0, x1 = bb_a["xmin"], bb_a["xmax"]
        y0, y1 = bb_a["ymin"], bb_a["ymax"]
        z0, zlen = bb_a["zmin"], bb_a["zlen"]
        sk_parts = [
            make_rect_wire_xy(x0, x1, y0, y1, z0),
            make_rect_wire_xy(x0 + 36, x1 - 36, y0 + 28, y1 - 28, z0),
        ]
        for hx in (x0 + 14, x1 - 14):
            for hy in (y0 + 30, (y0 + y1) * 0.5, y1 - 30):
                sk_parts.append(make_circle_xy(hx, hy, z0, 3.0))
        sketch = Part.makeCompound(sk_parts)

        def extrude_fn(p):
            cur_z = max(0.8, zlen * p)
            return Part.makeBox(bb_a["xlen"], bb_a["ylen"], cur_z, FreeCAD.Vector(x0, y0, z0))

        base = Part.makeBox(bb_a["xlen"], bb_a["ylen"], zlen, FreeCAD.Vector(x0, y0, z0))
        win = Part.makeBox(bb_a["xlen"] - 72, bb_a["ylen"] - 56, zlen + 4, FreeCAD.Vector(x0 + 36, y0 + 28, z0 - 2))
        cut_solid = base.cut(win)
        return sketch, extrude_fn, cut_solid

    elif kind == "mgn12_set":
        rx0, rx1, ry0, rylen, rz0, rz1 = bb_a["xmin"], bb_a["xmax"], bb_a["ymin"], bb_a["ylen"], bb_a["zmin"], bb_a["zmax"]
        bx0, bx1, by0, bylen, bz0, bz1 = bb_b["xmin"], bb_b["xmax"], bb_b["ymin"], bb_b["ylen"], bb_b["zmin"], bb_b["zmax"]
        sk_parts = [
            make_rect_wire_xz(rx0, rx1, rz0, rz1, ry0),
            make_rect_wire_xz(bx0, bx1, bz0, bz1, by0),
        ]
        sketch = Part.makeCompound(sk_parts)

        def extrude_fn(p):
            r_box = Part.makeBox(bb_a["xlen"], max(5.0, rylen * p), bb_a["zlen"], FreeCAD.Vector(rx0, ry0, rz0))
            b_box = Part.makeBox(bb_b["xlen"], max(3.0, bylen * p), bb_b["zlen"], FreeCAD.Vector(bx0, by0, bz0))
            return Part.makeCompound([r_box, b_box])

        r_box = Part.makeBox(bb_a["xlen"], rylen, bb_a["zlen"], FreeCAD.Vector(rx0, ry0, rz0))
        g1 = Part.makeBox(2.0, rylen + 2, 2.6, FreeCAD.Vector(rx0 - 0.2, ry0 - 1, rz0 + 2.7))
        g2 = Part.makeBox(2.0, rylen + 2, 2.6, FreeCAD.Vector(rx1 - 1.8, ry0 - 1, rz0 + 2.7))
        r_cut = r_box.cut(Part.makeCompound([g1, g2]))
        b_box = Part.makeBox(bb_b["xlen"], bylen, bb_b["zlen"], FreeCAD.Vector(bx0, by0, bz0))
        slot = Part.makeBox(bb_a["xlen"] + 0.8, bylen + 2, 5.5, FreeCAD.Vector(rx0 - 0.4, by0 - 1, bz0 - 0.5))
        b_cut = b_box.cut(slot)
        return sketch, extrude_fn, Part.makeCompound([r_cut, b_cut])

    elif kind == "nut_support":
        x0, x1 = bb_a["xmin"], bb_a["xmax"]
        z0, z1 = bb_a["zmin"], bb_a["zmax"]
        y0, ylen = bb_a["ymin"], bb_a["ylen"]
        cx, cz = bb_a["cx"], bb_a["cz"]
        sk_parts = [
            make_rect_wire_xz(x0, x1, z0, z1, y0),
            make_circle_xz(cx, cz, y0, 11.0),
            make_circle_xz(cx - 11, cz, y0, 1.8),
            make_circle_xz(cx + 11, cz, y0, 1.8),
        ]
        sketch = Part.makeCompound(sk_parts)

        def extrude_fn(p):
            return Part.makeBox(bb_a["xlen"], max(2.0, ylen * p), bb_a["zlen"], FreeCAD.Vector(x0, y0, z0))

        base = Part.makeBox(bb_a["xlen"], ylen, bb_a["zlen"], FreeCAD.Vector(x0, y0, z0))
        bore = Part.makeCylinder(10.5, ylen + 4, FreeCAD.Vector(cx, y0 - 2, cz), FreeCAD.Vector(0, 1, 0))
        cut_solid = base.cut(bore)
        return sketch, extrude_fn, cut_solid

    elif kind == "leadscrew_set":
        cx, cz = bb_a["cx"], bb_a["cz"]
        y0, ylen = bb_a["ymin"], bb_a["ylen"]
        ny0, nylen = bb_b["ymin"], bb_b["ylen"]
        sk_parts = [
            make_circle_xz(cx, cz, y0, 4.2),
            make_circle_xz(bb_b["cx"], bb_b["cz"], ny0, 11.0),
            make_circle_xz(bb_b["cx"], bb_b["cz"], ny0, 5.2),
        ]
        sketch = Part.makeCompound(sk_parts)

        def extrude_fn(p):
            shaft = Part.makeCylinder(4.2, max(6.0, ylen * p), FreeCAD.Vector(cx, y0, cz), FreeCAD.Vector(0, 1, 0))
            flange = Part.makeCylinder(11.0, max(2.0, 5.0 * p), FreeCAD.Vector(bb_b["cx"], ny0, bb_b["cz"]), FreeCAD.Vector(0, 1, 0))
            barrel = Part.makeCylinder(5.2, max(3.0, nylen * p), FreeCAD.Vector(bb_b["cx"], ny0, bb_b["cz"]), FreeCAD.Vector(0, 1, 0))
            return Part.makeCompound([shaft, flange, barrel])

        cut_solid = extrude_fn(1.0)
        return sketch, extrude_fn, cut_solid

    else:  # "stepper"
        x0, x1 = bb_a["xmin"], bb_a["xmax"]
        z0, z1 = bb_a["zmin"], bb_a["zmax"]
        y0, ylen = bb_a["ymin"], bb_a["ylen"]
        cx, cz = bb_a["cx"], z0 + 21.0
        body_len = ylen * 0.65
        sk_parts = [
            make_rect_wire_xz(x0, x1, z0, z0 + 42.0, y0),
            make_circle_xz(cx, cz, y0 + body_len, 11.0),
            make_circle_xz(cx, cz, y0 + body_len, 2.5),
        ]
        sketch = Part.makeCompound(sk_parts)

        def extrude_fn(p):
            b_box = Part.makeBox(bb_a["xlen"], max(3.0, body_len * p), 42.0, FreeCAD.Vector(x0, y0, z0))
            shaft = Part.makeCylinder(2.5, max(2.0, ylen * p), FreeCAD.Vector(cx, y0, cz), FreeCAD.Vector(0, 1, 0))
            return Part.makeCompound([b_box, shaft])

        b_box = Part.makeBox(bb_a["xlen"], body_len, 42.0, FreeCAD.Vector(x0, y0, z0))
        boss = Part.makeCylinder(11.0, 2.5, FreeCAD.Vector(cx, y0 + body_len, cz), FreeCAD.Vector(0, 1, 0))
        shaft = Part.makeCylinder(2.5, ylen, FreeCAD.Vector(cx, y0, cz), FreeCAD.Vector(0, 1, 0))
        ch_sz = 5.0
        c1 = Part.makeBox(ch_sz, body_len + 2, ch_sz, FreeCAD.Vector(x0 - 1, y0 - 1, z0 - 1))
        c2 = Part.makeBox(ch_sz, body_len + 2, ch_sz, FreeCAD.Vector(x1 - ch_sz + 1, y0 - 1, z0 - 1))
        b_cut = b_box.cut(Part.makeCompound([c1, c2]))
        return sketch, extrude_fn, Part.makeCompound([b_cut, boss, shaft])


def main():
    t_start = time.time()
    os.makedirs(RAW_FRAMES_DIR, exist_ok=True)

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    FreeCADGui.showMainWindow()
    from pivy import coin
    QtWidgets.QApplication.processEvents()

    doc = FreeCAD.newDocument("ScopeX_Anim")
    gdoc = FreeCADGui.getDocument(doc.Name)

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    parts_by_id = {}
    fc_objs = {}
    fc_vos = {}
    global_bb = FreeCAD.BoundBox()

    for item in manifest:
        pid = item["id"]
        parts_by_id[pid] = item
        sh = Part.Shape()
        sh.importBrep(item["brep"])
        obj = doc.addObject("Part::Feature", pid)
        obj.Shape = sh
        global_bb.add(sh.BoundBox)

        vo = gdoc.getObject(obj.Name)
        vo.DisplayMode = "Flat Lines"
        vo.ShapeColor = pick_cad_color(item["label"], item["module"])
        vo.LineColor = (0.06, 0.08, 0.12)
        vo.LineWidth = 1.5
        vo.Visibility = False

        fc_objs[pid] = obj
        fc_vos[pid] = vo

    grid_obj = doc.addObject("Part::Feature", "AssemblyGrid")
    grid_obj.Shape = make_floor_grid(
        global_bb.XMin, global_bb.XMax, global_bb.YMin, global_bb.YMax, global_bb.ZMin - 4.0, step=40.0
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

    sketch_obj = doc.addObject("Part::Feature", "SymSketch")
    sketch_vo = gdoc.getObject("SymSketch")
    sketch_vo.DisplayMode = "Wireframe"
    sketch_vo.LineColor = (0.0, 0.90, 1.0)
    sketch_vo.LineWidth = 3.0
    sketch_vo.Visibility = False

    solid_obj = doc.addObject("Part::Feature", "SymSolid")
    solid_vo = gdoc.getObject("SymSolid")
    solid_vo.DisplayMode = "Flat Lines"
    solid_vo.ShapeColor = (0.18, 0.62, 0.96)
    solid_vo.LineColor = (0.0, 0.88, 1.0)
    solid_vo.LineWidth = 2.0
    solid_vo.Transparency = 35
    solid_vo.Visibility = False

    doc.recompute()
    QtWidgets.QApplication.processEvents()

    orig_bases = {pid: FreeCAD.Vector(obj.Placement.Base) for pid, obj in fc_objs.items()}

    view = gdoc.ActiveView
    view.setCameraType("Orthographic")
    cam = view.getCameraNode()

    def set_camera(cx, cy, cz, height, az_deg, el_deg=32.0, dist=1200.0):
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

    showcase = [
        {
            "kind": "frame_2020",
            "pids": ["SXG_Frame_00_Part__Feature"],
            "title": "SXG-Frame (2020 Profile)",
            "subtitle": "Thanh nhôm định hình 2020 · 300mm",
            "cmds": ["1. Sketch 2D (20×20)", "2. Pad / Extrude 300mm", "3. Pocket 4× Rãnh T-Slot", "4. Hoàn thiện Part"],
            "az0": -55.0, "az1": -36.0, "el": 30.0, "zoom": 1.48,
        },
        {
            "kind": "base_plate",
            "pids": ["SXG_YLinear_00_Part__Feature005"],
            "title": "SXG-YLinear-Base",
            "subtitle": "Tấm đế nhôm gia công CNC · 240×220mm",
            "cmds": ["1. Sketch Biên dạng 2D", "2. Pad Đùn tấm 10mm", "3. Pocket Khoét lòng & Lỗ ốc", "4. Hoàn thiện Part"],
            "az0": -58.0, "az1": -38.0, "el": 36.0, "zoom": 1.48,
        },
        {
            "kind": "mgn12_set",
            "pids": ["SXG_YLinear_02_Part__Feature015", "SXG_YLinear_01_MGN12H__LINEAR_GUIDE_BLOCK"],
            "title": "MGN12 Rail & MGN12H",
            "subtitle": "Cụm ray trượt & Con trượt tuyến tính",
            "cmds": ["1. Sketch Tiết diện Ray", "2. Extrude Ray 200mm", "3. Groove Rãnh bi trượt", "4. Hoàn thiện Part"],
            "az0": -54.0, "az1": -34.0, "el": 30.0, "zoom": 1.48,
        },
        {
            "kind": "nut_support",
            "pids": ["SXG_YLinear_05_Part__Feature027"],
            "title": "SXG-NutSupport",
            "subtitle": "Khối gá đai ốc trục Y · Nhôm CNC",
            "cmds": ["1. Sketch 35×28 + Lỗ Ø22", "2. Pad Khối đặc 30mm", "3. Pocket Khoét lỗ Ø22mm", "4. Hoàn thiện Part"],
            "az0": -56.0, "az1": -32.0, "el": 28.0, "zoom": 2.45,
        },
        {
            "kind": "leadscrew_set",
            "pids": ["SXG_YLinear_07_Part__Feature031", "SXG_YLinear_06_SXG_NutT8"],
            "title": "Vít me T8 & Đai ốc đồng",
            "subtitle": "Cụm truyền động trục Y · 252mm",
            "cmds": ["1. Sketch Đồng tâm Ø8/Ø22", "2. Extrude Trục & Mặt bích", "3. Tiện bậc & Lỗ bắt vít", "4. Hoàn thiện Part"],
            "az0": -56.0, "az1": -36.0, "el": 29.0, "zoom": 1.45,
        },
        {
            "kind": "stepper",
            "pids": ["SXG_YLinear_08_Part__Feature032"],
            "title": "SXG-Stepper (NEMA 17)",
            "subtitle": "Động cơ bước dẫn động trục Y",
            "cmds": ["1. Sketch Khung 42×42mm", "2. Pad Thân & Trục Ø5mm", "3. Chamfer Vát 4 góc", "4. Hoàn thiện Part"],
            "az0": -60.0, "az1": -34.0, "el": 28.0, "zoom": 2.30,
        },
    ]

    for sc in showcase:
        bb_a = parts_by_id[sc["pids"][0]]["bbox"]
        bb_b = parts_by_id[sc["pids"][1]]["bbox"] if len(sc["pids"]) > 1 else None
        sk, ex_fn, cut_sh = build_symbolic_shapes(sc["kind"], bb_a, bb_b)
        sc["sketch_shape"] = sk
        sc["extrude_fn"] = ex_fn
        sc["cut_shape"] = cut_sh

        cbb = FreeCAD.BoundBox(fc_objs[sc["pids"][0]].Shape.BoundBox)
        for extra_pid in sc["pids"][1:]:
            cbb.add(fc_objs[extra_pid].Shape.BoundBox)
        sc["cbb"] = {
            "cx": cbb.Center.x, "cy": cbb.Center.y, "cz": cbb.Center.z,
            "xlen": cbb.XLength, "ylen": cbb.YLength, "zlen": cbb.ZLength,
            "zmin": cbb.ZMin, "diag": cbb.DiagonalLength,
        }
        sc["workgrid_shape"] = make_local_workgrid(sc["cbb"])

    assembly_plan = [
        ("SXG_Frame_04_Part__Feature004", 312, 338, (-130, 0, 0), "Lắp khung đế nhôm 2020 (SXG-Frame)"),
        ("SXG_Frame_00_Part__Feature",    314, 340, (130, 0, 0),  "Lắp khung đế nhôm 2020 (SXG-Frame)"),
        ("SXG_Frame_01_Part__Feature001", 320, 344, (0, -110, 40),"Lắp khung đế nhôm 2020 (SXG-Frame)"),
        ("SXG_Frame_02_Part__Feature002", 323, 347, (0, 0, 110),  "Lắp khung đế nhôm 2020 (SXG-Frame)"),
        ("SXG_Frame_03_Part__Feature003", 326, 350, (0, 110, 40), "Lắp khung đế nhôm 2020 (SXG-Frame)"),

        ("SXG_YLinear_00_Part__Feature005", 344, 372, (0, 0, 140), "Hạ tấm đế CNC SXG-YLinear-Base"),

        ("SXG_YLinear_02_Part__Feature015", 368, 394, (0, 0, 120), "Cố định cặp ray dẫn hướng MGN12"),
        ("SXG_YLinear_15_Part__Feature040", 372, 398, (0, 0, 120), "Cố định cặp ray dẫn hướng MGN12"),

        ("SXG_YLinear_01_MGN12H__LINEAR_GUIDE_BLOCK",     394, 420, (0, 120, 0), "Luồn cặp con trượt MGN12H vào ray"),
        ("SXG_YLinear_03_Symmetry_of_SXG_REF_BlockMGN12", 398, 424, (0, 120, 0), "Luồn cặp con trượt MGN12H vào ray"),

        ("SXG_YLinear_04_SXG_KP08",             420, 444, (0, 0, 110), "Lắp gối đỡ KP08 & Gá đai ốc đồng T8"),
        ("SXG_YLinear_10_Symmetry_of_SXG_KP08", 423, 447, (0, 0, 110), "Lắp gối đỡ KP08 & Gá đai ốc đồng T8"),
        ("SXG_YLinear_05_Part__Feature027",     426, 450, (0, 0, 110), "Lắp gối đỡ KP08 & Gá đai ốc đồng T8"),
        ("SXG_YLinear_06_SXG_NutT8",            429, 453, (0, 50, 0),  "Lắp gối đỡ KP08 & Gá đai ốc đồng T8"),

        ("SXG_YLinear_07_Part__Feature031", 448, 478, (0, -180, 0), "Luồn trục vít me T8 xuyên qua gối đỡ"),

        ("SXG_YLinear_13_Part__Feature038", 474, 498, (0, -90, 60), "Gắn gá Motor, Khớp nối & Động cơ NEMA 17"),
        ("SXG_YLinear_09_Part__Feature033", 480, 504, (0, -100, 0), "Gắn gá Motor, Khớp nối & Động cơ NEMA 17"),
        ("SXG_YLinear_08_Part__Feature032", 486, 512, (0, -130, 0), "Gắn gá Motor, Khớp nối & Động cơ NEMA 17"),

        ("SXG_YLinear_11_Part__Feature036", 508, 530, (0, 0, 100), "Hoàn thiện gá đỡ bàn trượt & Cảm biến gốc"),
        ("SXG_YLinear_14_Part__Feature039", 511, 533, (0, 0, 100), "Hoàn thiện gá đỡ bàn trượt & Cảm biến gốc"),
        ("SXG_YLinear_12_Part__Feature037", 515, 536, (0, 0, 110), "Hoàn thiện gá đỡ bàn trượt & Cảm biến gốc"),
        ("SXG_YLinear_16_Part__Feature041", 518, 539, (0, 0, 95),  "Hoàn thiện gá đỡ bàn trượt & Cảm biến gốc"),
    ]

    y_carriage_pids = {
        "SXG_YLinear_01_MGN12H__LINEAR_GUIDE_BLOCK",
        "SXG_YLinear_03_Symmetry_of_SXG_REF_BlockMGN12",
        "SXG_YLinear_05_Part__Feature027",
        "SXG_YLinear_06_SXG_NutT8",
        "SXG_YLinear_11_Part__Feature036",
        "SXG_YLinear_12_Part__Feature037",
        "SXG_YLinear_14_Part__Feature039",
    }

    timeline_meta = []
    frames_per_part = 52
    phase1_end = len(showcase) * frames_per_part  # 312

    asm_cx = global_bb.Center.x
    asm_cy = global_bb.Center.y
    asm_cz = global_bb.Center.z
    asm_diag = global_bb.DiagonalLength

    for f_idx in range(TOTAL_FRAMES):
        need_recompute = False

        if f_idx < phase1_end:
            grid_vo.Visibility = False
            sc_idx = f_idx // frames_per_part
            local_f = f_idx % frames_per_part
            sc = showcase[sc_idx]
            cbb = sc["cbb"]

            if local_f == 0:
                for pid, vo in fc_vos.items():
                    vo.Visibility = False
                    fc_objs[pid].Placement.Base = orig_bases[pid]
                workgrid_obj.Shape = sc["workgrid_shape"]
                sketch_obj.Shape = sc["sketch_shape"]
                workgrid_vo.Visibility = True
                need_recompute = True

            t_part = local_f / float(frames_per_part - 1)
            az = sc["az0"] + (sc["az1"] - sc["az0"]) * ease_in_out_cubic(t_part)
            cam_h = max(95.0, cbb["diag"] * sc["zoom"])

            if local_f <= 10:
                cmd_idx = 0
                sketch_vo.Visibility = True
                solid_vo.Visibility = False
            elif local_f <= 23:
                cmd_idx = 1
                p = ease_out_cubic((local_f - 10) / 13.0)
                sketch_vo.Visibility = True
                solid_obj.Shape = sc["extrude_fn"](0.06 + 0.94 * p)
                solid_vo.ShapeColor = (0.16, 0.58, 0.95)
                solid_vo.Transparency = 38
                solid_vo.Visibility = True
                need_recompute = True
            elif local_f <= 36:
                cmd_idx = 2
                if local_f == 24:
                    sketch_vo.Visibility = False
                    solid_obj.Shape = sc["cut_shape"]
                    solid_vo.ShapeColor = (0.20, 0.66, 0.98)
                    solid_vo.Transparency = 52
                    solid_vo.Visibility = True
                    for pid in sc["pids"]:
                        fc_vos[pid].DisplayMode = "Wireframe"
                        fc_vos[pid].LineColor = (0.0, 0.92, 1.0)
                        fc_vos[pid].LineWidth = 2.0
                        fc_vos[pid].Visibility = True
                    need_recompute = True
            else:
                cmd_idx = 3
                if local_f == 37:
                    sketch_vo.Visibility = False
                    solid_vo.Visibility = False
                    for pid in sc["pids"]:
                        fc_vos[pid].DisplayMode = "Flat Lines"
                        fc_vos[pid].LineColor = (0.06, 0.08, 0.12)
                        fc_vos[pid].LineWidth = 1.5
                        fc_vos[pid].Visibility = True
                pop = 1.0 - 0.06 * math.sin(math.pi * min(1.0, (local_f - 37) / 8.0))
                cam_h *= pop

            set_camera(cbb["cx"], cbb["cy"], cbb["cz"], cam_h, az, el_deg=sc["el"])
            timeline_meta.append({
                "frame": f_idx,
                "phase": "MODELING",
                "step_badge": f"DỰNG PART {sc_idx + 1:02d}/{len(showcase):02d}",
                "title": sc["title"],
                "subtitle": sc["subtitle"],
                "cmd": sc["cmds"][cmd_idx],
                "cmd_idx": cmd_idx,
            })

        elif f_idx < 540:
            if f_idx == phase1_end:
                workgrid_vo.Visibility = False
                sketch_vo.Visibility = False
                solid_vo.Visibility = False
                grid_vo.Visibility = True
                for pid, vo in fc_vos.items():
                    vo.DisplayMode = "Flat Lines"
                    vo.LineColor = (0.06, 0.08, 0.12)
                    vo.LineWidth = 1.5
                    vo.Visibility = False

            active_label = "Lắp ráp cụm Khung & Trục Y"
            assembled_count = 0
            for pid, f0, f1, off, wlabel in assembly_plan:
                ob = orig_bases[pid]
                if f_idx < f0:
                    fc_vos[pid].Visibility = False
                elif f_idx >= f1:
                    fc_vos[pid].Visibility = True
                    fc_objs[pid].Placement.Base = ob
                    assembled_count += 1
                else:
                    fc_vos[pid].Visibility = True
                    p = ease_out_cubic((f_idx - f0) / float(f1 - f0))
                    rem = 1.0 - p
                    fc_objs[pid].Placement.Base = FreeCAD.Vector(
                        ob.x + off[0] * rem, ob.y + off[1] * rem, ob.z + off[2] * rem
                    )
                    active_label = wlabel

            t_asm = (f_idx - phase1_end) / float(540 - phase1_end)
            az = -66.0 + 30.0 * ease_in_out_cubic(t_asm)
            el = 36.0 - 4.0 * ease_in_out_cubic(t_asm)
            cam_h = asm_diag * (1.68 - 0.30 * ease_in_out_cubic(t_asm))
            set_camera(asm_cx, asm_cy, asm_cz, cam_h, az, el_deg=el)

            timeline_meta.append({
                "frame": f_idx,
                "phase": "ASSEMBLY",
                "step_badge": f"LẮP RÁP ASSEMBLY · {assembled_count:02d}/22 PARTS",
                "title": "SXG-Frame + SXG-YLinear",
                "subtitle": active_label,
                "cmd": "Assembly Constraints · Mate & Align",
                "cmd_idx": 4,
            })

        else:
            t_hero = (f_idx - 540) / float(TOTAL_FRAMES - 1 - 540)
            dy = -37.5 * (1.0 - math.cos(2.0 * math.pi * t_hero))
            for pid in fc_objs:
                ob = orig_bases[pid]
                fc_vos[pid].Visibility = True
                if pid in y_carriage_pids:
                    fc_objs[pid].Placement.Base = FreeCAD.Vector(ob.x, ob.y + dy, ob.z)
                else:
                    fc_objs[pid].Placement.Base = ob

            az = -36.0 - 18.0 * ease_in_out_cubic(t_hero)
            el = 32.0 + 3.0 * math.sin(math.pi * t_hero)
            cam_h = asm_diag * (1.38 - 0.06 * math.sin(math.pi * t_hero))
            set_camera(asm_cx, asm_cy, asm_cz, cam_h, az, el_deg=el)

            timeline_meta.append({
                "frame": f_idx,
                "phase": "MOTION_TEST",
                "step_badge": "HOÀN THÀNH · 22/22 PARTS",
                "title": "ScopeX Gantry · Y-Linear Stage",
                "subtitle": f"Kiểm tra chuyển động trượt trục Y ({dy:.0f} mm)",
                "cmd": "Kinematic Motion Simulation",
                "cmd_idx": 5,
            })

        if need_recompute:
            doc.recompute()
        QtWidgets.QApplication.processEvents()
        out_frame = os.path.join(RAW_FRAMES_DIR, f"frame_{f_idx:04d}.png")
        view.saveImage(out_frame, WIDTH, HEIGHT, BG_COLOR)

        if f_idx % 60 == 0 or f_idx == TOTAL_FRAMES - 1:
            elapsed = time.time() - t_start
            print(f"[{f_idx + 1:03d}/{TOTAL_FRAMES}] ({elapsed:.1f}s) {timeline_meta[-1]['phase']} - {timeline_meta[-1]['title']}", flush=True)

    with open(TIMELINE_JSON, "w", encoding="utf-8") as f:
        json.dump(timeline_meta, f, indent=2, ensure_ascii=False)

    print(f"FINISHED 600 FRAMES in {time.time() - t_start:.1f}s!", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
