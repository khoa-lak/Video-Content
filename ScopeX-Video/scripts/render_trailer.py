"""
Render a high-energy 25-second (750 frames @ 30fps, 1080x1920) ScopeX Series Trailer:
  - Front-Right Orthographic Isometric view (az = +45 deg, el = 35.264 deg)
  - Full panoramic framing, in-place CAD build-up from empty grid -> full machine
  - Act 1 (0..105): Blueprint Datum -> Base Frame CAD build
  - Act 2 (105..480): Rapid-fire 8-module in-place CAD build-up (Y, X, Table, Z, LED, Lens, Elec, Shell)
  - Act 3 (480..645): X-Ray Shell Cutaway + 3-Axis synchronized motion showcase
  - Act 4 (645..750): Solid Hero Finale + 10-Episode Series CTA

Usage:
  "C:\\Program Files\\FreeCAD 1.1\\bin\\python.exe" render_trailer.py
"""
import os
import sys
import json
import math
import time
import subprocess
from PySide6 import QtWidgets
import FreeCAD
import FreeCADGui
import Part
from PIL import Image

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPT_DIR)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from episodes_config import ISO_EL
from cad_feature_engine import build_part_cad_stages, make_datum_frame
from render_episode import (
    SCRATCH_DIR,
    MANIFEST_PATH,
    OUT_DIR,
    WIDTH,
    HEIGHT,
    FPS,
    BG_COLOR,
    find_ffmpeg_exe,
    ease_out_cubic,
    ease_in_out_cubic,
    pick_cad_color,
    make_floor_grid,
    draw_top_header_only,
)

TRAILER_FRAMES = 750  # 25.0s @ 30fps
OUT_MP4 = os.path.join(OUT_DIR, "ScopeX_Series_Trailer_25s.mp4")


def run_trailer():
    t_start = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(SCRATCH_DIR, exist_ok=True)
    ffmpeg_exe = find_ffmpeg_exe()
    temp_png = os.path.join(SCRATCH_DIR, "_tmp_trailer.png")

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    FreeCADGui.showMainWindow()
    from pivy import coin
    QtWidgets.QApplication.processEvents()

    doc = FreeCAD.newDocument("ScopeX_Trailer")
    gdoc = FreeCADGui.getDocument(doc.Name)

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        all_manifest = json.load(f)

    exclude_set = {"M05_SXG_LED_00"}
    active_items = [m for m in all_manifest if m["id"] not in exclude_set]

    parts_by_id = {}
    fc_objs = {}
    fc_vos = {}
    full_bb = FreeCAD.BoundBox()

    for idx_i, item in enumerate(active_items):
        pid = item["id"]
        parts_by_id[pid] = item
        sh = Part.Shape()
        sh.importBrep(item["brep"])
        obj = doc.addObject("Part::Feature", pid)
        obj.Shape = sh
        full_bb.add(sh.BoundBox)

        vo = gdoc.getObject(obj.Name)
        vo.DisplayMode = "Flat Lines"
        vo.ShapeColor = pick_cad_color(item["label"], item["module"], idx_i)
        vo.LineColor = (0.06, 0.08, 0.12)
        vo.LineWidth = 1.4
        vo.Visibility = False

        fc_objs[pid] = obj
        fc_vos[pid] = vo

    # Floor grid & global datum
    grid_obj = doc.addObject("Part::Feature", "AssemblyGrid")
    grid_obj.Shape = make_floor_grid(
        full_bb.XMin, full_bb.XMax, full_bb.YMin, full_bb.YMax, full_bb.ZMin - 4.0, step=40.0
    )
    grid_vo = gdoc.getObject("AssemblyGrid")
    grid_vo.DisplayMode = "Wireframe"
    grid_vo.LineColor = (0.16, 0.23, 0.34)
    grid_vo.LineWidth = 1.0
    grid_vo.Visibility = True

    global_datum_bb = {
        "xmin": full_bb.XMin, "xmax": full_bb.XMax,
        "ymin": full_bb.YMin, "ymax": full_bb.YMax,
        "zmin": full_bb.ZMin, "zmax": full_bb.ZMax,
        "xlen": full_bb.XLength, "ylen": full_bb.YLength, "zlen": full_bb.ZLength,
        "cx": full_bb.Center.x, "cy": full_bb.Center.y, "cz": full_bb.Center.z,
    }
    gdatum_obj = doc.addObject("Part::Feature", "GlobalDatum")
    gdatum_obj.Shape = make_datum_frame(global_datum_bb, "Z")
    gdatum_vo = gdoc.getObject("GlobalDatum")
    gdatum_vo.DisplayMode = "Wireframe"
    gdatum_vo.LineColor = (0.0, 0.85, 1.0)
    gdatum_vo.LineWidth = 1.8
    gdatum_vo.Visibility = False

    sk_obj = doc.addObject("Part::Feature", "CadSketch")
    sk_vo = gdoc.getObject("CadSketch")
    sk_vo.DisplayMode = "Wireframe"
    sk_vo.LineColor = (0.0, 0.90, 1.0)
    sk_vo.LineWidth = 2.8
    sk_vo.Visibility = False

    blank_obj = doc.addObject("Part::Feature", "CadBlank")
    blank_vo = gdoc.getObject("CadBlank")
    blank_vo.DisplayMode = "Flat Lines"
    blank_vo.ShapeColor = (0.20, 0.56, 0.90)
    blank_vo.LineColor = (0.0, 0.86, 1.0)
    blank_vo.LineWidth = 1.8
    blank_vo.Transparency = 20
    blank_vo.Visibility = False

    doc.recompute()
    QtWidgets.QApplication.processEvents()

    orig_bases = {pid: FreeCAD.Vector(obj.Placement.Base) for pid, obj in fc_objs.items()}

    view = gdoc.ActiveView
    view.setCameraType("Orthographic")
    cam = view.getCameraNode()
    iso_az = 45.0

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

    # Precompute hero stages for Frame + 8 modules
    frame_pids = [m["id"] for m in active_items if m["module"] == "SXG_Frame"]
    frame_stages = build_part_cad_stages(parts_by_id["M00_SXG_Frame_00"])

    rapid_mods = [
        ("SXG_YLinear",     "Hệ Trượt Tuyến Tính Trục Y",      "M01_SXG_YLinear_00"),
        ("SXG_XLinear",     "Hệ Trượt Tuyến Tính Trục X",      "M02_SXG_XLinear_00"),
        ("SXG_TableSample", "Bàn Gá Tiêu Bản Quang Học",       "M03_SXG_TableSample_00"),
        ("SXG_ZLinear",     "Trụ Nâng Hạ Lấy Nét Trục Z",      "M04_SXG_ZLinear_00"),
        ("SXG_LED",         "Nguồn Sáng & Khẩu Độ Iris Kép",   "M05_SXG_LED_01"),
        ("SXG_Lens",        "Mâm Xoay Vật Kính Tự Động",       "M06_SXG_Lens_01"),
        ("SXG_Elec",        "Hệ Thống Bo Mạch Điều Khiển",     "M07_SXG_Elec_03"),
        ("SXG_Shell",       "Hệ Vỏ Máy Công Nghiệp ScopeX",    "M08_SXG_Shell_12"),
    ]
    mod_data = []
    act2_start, act2_end = 105, 480
    slot_len = (act2_end - act2_start) // len(rapid_mods)
    for idx_m, (m_name, m_label, hero_pid) in enumerate(rapid_mods):
        f0 = act2_start + idx_m * slot_len
        f1 = act2_end if idx_m == len(rapid_mods) - 1 else (act2_start + (idx_m + 1) * slot_len)
        m_pids = [
            m["id"] for m in sorted(
                [x for x in active_items if x["module"] == m_name],
                key=lambda z: (z["bbox"]["zmin"], z["id"]),
            )
        ]
        mod_data.append({
            "idx": idx_m,
            "module": m_name,
            "label": m_label,
            "f0": f0,
            "f1": f1,
            "hero_pid": hero_pid,
            "hero_stages": build_part_cad_stages(parts_by_id[hero_pid]),
            "pids": m_pids,
        })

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
            OUT_MP4,
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    last_mod_idx = -1
    last_stage = -1
    scene_cam_h = full_bb.DiagonalLength * 1.44

    for f_idx in range(TRAILER_FRAMES):
        need_recompute = False

        if f_idx < 105:
            # ===== ACT 1: BLUEPRINT DATUM -> BASE FRAME CAD BUILD =====
            u = f_idx / 104.0
            if u < 0.30:
                gdatum_vo.Visibility = True
                sk_obj.Shape = frame_stages["sketch_1"]
                sk_vo.Visibility = (u > 0.12)
                blank_vo.Visibility = False
                for p in frame_pids:
                    fc_vos[p].Visibility = False
            elif u < 0.65:
                gdatum_vo.Visibility = False
                sk_vo.Visibility = True
                p = ease_out_cubic((u - 0.30) / 0.35)
                blank_obj.Shape = frame_stages["extrude_primary_fn"](0.08 + 0.92 * p)
                blank_vo.Visibility = True
                need_recompute = True
            else:
                gdatum_vo.Visibility = False
                sk_vo.Visibility = False
                blank_vo.Visibility = False
                p_f = (u - 0.65) / 0.35
                for fi, fp in enumerate(frame_pids):
                    fc_vos[fp].Visibility = (p_f >= fi / float(len(frame_pids)))
                    fc_objs[fp].Placement.Base = orig_bases[fp]

            set_camera(full_bb.Center.x, full_bb.Center.y, full_bb.Center.z, scene_cam_h * (1.06 - 0.06 * ease_out_cubic(u)))
            badge = "SCOPEX · SERIES TRAILER"
            title = "Từ Bản Vẽ 3D Tới Thực Tế"
            subtitle = "Khởi tạo khung đế chịu lực & kết cấu máy"
            accent = (0, 224, 255, 255)
            prog = u

        elif f_idx < 480:
            # ===== ACT 2: RAPID-FIRE IN-PLACE 8-MODULE BUILD-UP =====
            gdatum_vo.Visibility = False
            md = mod_data[0]
            for cand in mod_data:
                if cand["f0"] <= f_idx < cand["f1"]:
                    md = cand
                    break
            m_idx = md["idx"]
            u_m = (f_idx - md["f0"]) / float(max(1, md["f1"] - md["f0"] - 1))

            if m_idx != last_mod_idx:
                for fp in frame_pids:
                    fc_vos[fp].Visibility = True
                    fc_vos[fp].Transparency = 0
                    fc_objs[fp].Placement.Base = orig_bases[fp]
                for prev_i in range(m_idx):
                    for pk in mod_data[prev_i]["pids"]:
                        fc_vos[pk].DisplayMode = "Flat Lines"
                        fc_vos[pk].Transparency = 0
                        fc_vos[pk].Visibility = True
                        fc_objs[pk].Placement.Base = orig_bases[pk]
                for fut_i in range(m_idx, len(mod_data)):
                    for fk in mod_data[fut_i]["pids"]:
                        fc_vos[fk].Visibility = False
                sk_obj.Shape = md["hero_stages"]["sketch_1"]
                last_mod_idx = m_idx
                last_stage = -1
                need_recompute = True

            if u_m < 0.25:
                sk_vo.Visibility = True
                blank_vo.Visibility = False
            elif u_m < 0.52:
                sk_vo.Visibility = True
                p = ease_out_cubic((u_m - 0.25) / 0.27)
                blank_obj.Shape = md["hero_stages"]["extrude_primary_fn"](0.10 + 0.90 * p)
                blank_vo.Visibility = True
                need_recompute = True
            else:
                if last_stage != 60:
                    sk_vo.Visibility = False
                    blank_vo.Visibility = False
                    last_stage = 60
                p_rest = (u_m - 0.52) / 0.48
                n_p = len(md["pids"])
                for pi, pk in enumerate(md["pids"]):
                    fc_vos[pk].DisplayMode = "Flat Lines"
                    fc_vos[pk].Transparency = 0
                    fc_vos[pk].Visibility = (p_rest >= 0.85 * (pi / float(max(1, n_p))))
                    fc_objs[pk].Placement.Base = orig_bases[pk]

            set_camera(full_bb.Center.x, full_bb.Center.y, full_bb.Center.z, scene_cam_h)
            badge = f"SCOPEX · MODULE {m_idx + 2:02d}/09"
            title = md["label"]
            subtitle = "Dựng hình & lắp ghép trực tiếp từng cụm máy"
            accent = (56, 189, 248, 255)
            prog = (f_idx - 105) / float(480 - 105)

        elif f_idx < 645:
            # ===== ACT 3: X-RAY CUTAWAY + 3-AXIS SYNCHRONIZED ACTION =====
            gdatum_vo.Visibility = False
            sk_vo.Visibility = False
            blank_vo.Visibility = False
            t_x = (f_idx - 480) / float(645 - 480)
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

            set_camera(full_bb.Center.x, full_bb.Center.y, full_bb.Center.z, scene_cam_h)
            badge = "SCOPEX · VẬN HÀNH ĐỒNG BỘ"
            title = "Cơ Khí · Quang Học · Tự Động"
            subtitle = "Góc nhìn X-Ray hệ truyền động 3 trục bên trong"
            accent = (0, 224, 255, 255)
            prog = 1.0

        else:
            # ===== ACT 4: SOLID HERO FINALE & SERIES CTA =====
            t_f = (f_idx - 645) / float(TRAILER_FRAMES - 1 - 645)
            for item in active_items:
                k_pid = item["id"]
                fc_vos[k_pid].Visibility = True
                fc_vos[k_pid].Transparency = 0
                fc_objs[k_pid].Placement.Base = orig_bases[k_pid]

            cam_h = scene_cam_h * (1.0 - 0.05 * ease_in_out_cubic(t_f))
            set_camera(full_bb.Center.x, full_bb.Center.y, full_bb.Center.z, cam_h)
            badge = "SCOPEX · SERIES 10 TẬP"
            title = "ScopeX Automated Microscope"
            subtitle = "Theo dõi trọn bộ 10 tập dựng & lắp ráp chi tiết"
            accent = (52, 211, 153, 255)
            prog = 1.0

        if need_recompute:
            doc.recompute()
        QtWidgets.QApplication.processEvents()
        view.saveImage(temp_png, WIDTH, HEIGHT, BG_COLOR)

        raw_img = Image.open(temp_png).convert("RGBA")
        final_rgb = draw_top_header_only(raw_img, badge, title, subtitle, accent, progress_val=prog)
        ffmpeg_proc.stdin.write(final_rgb.tobytes())

        if f_idx % 150 == 0 or f_idx == TRAILER_FRAMES - 1:
            print(f"[TRAILER] Frame {f_idx + 1:03d}/{TRAILER_FRAMES} ({time.time() - t_start:.1f}s)", flush=True)

    ffmpeg_proc.stdin.close()
    stderr_bytes = ffmpeg_proc.stderr.read()
    ret = ffmpeg_proc.wait()
    if os.path.exists(temp_png):
        try:
            os.remove(temp_png)
        except Exception:
            pass
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed on Trailer: {stderr_bytes.decode('utf-8', 'ignore')[-600:]}")
    sz_mb = os.path.getsize(OUT_MP4) / (1024 * 1024)
    print(f"[TRAILER DONE] {OUT_MP4} ({sz_mb:.2f} MB) in {time.time() - t_start:.1f}s!", flush=True)
    os._exit(0)


if __name__ == "__main__":
    run_trailer()
