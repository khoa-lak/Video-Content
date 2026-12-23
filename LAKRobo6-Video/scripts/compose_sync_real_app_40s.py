"""
Compose synchronized 40.0s (1200 frames @ 30fps) Real-World + LAKRobo6 Studio App
Digital-Twin demonstration videos from LAKRobo6-Video/:
  - Real-world 6-DOF robot video : 2aOboRLWavkz5CkoK8YEi4hePZxhF8YWQ1bZo2qW.mp4 (720x1280, 57.63s)
  - Live App screen recording    : Recording 2026-12-23 175943.mp4 (1912x1024, 72.07s)

Hardware Synchronization Mapping:
  Both videos were captured during the exact same live STM32F103 Bluetooth (COM11) execution:
    t_app = t_real + 3.35s
  - 0.00s - 2.40s (72 fr @ 1.00x): App cursor moves to and clicks "▶ Chạy Thực Tế" (t_app: 0.95s -> 3.35s)
                                   while physical robot waits at Home (t_real: 0.00s).
  - 2.40s - 38.60s (1086 fr @ 1.57x): Continuous 100% lockstep execution of all 6 OLP trajectory phases:
      * t_real: 0.00s -> 56.85s
      * t_app : 3.35s -> 60.20s
  - 38.60s - 40.00s (42 fr @ 1.00x): Both physical robot and 3D twin settle cleanly at Home (61/61 [RX] OK).

Outputs:
  1. output/TikTok_9x16/LAKRobo6_Sync_AppVaThucTe_40s.mp4       (1080x1920, Real full + App PiP in bottom-left corner)
  2. output/TikTok_9x16/LAKRobo6_Sync_AppVaThucTe_40s_Clean.mp4 (1080x1920, No top text banner, pure Real + App PiP)
  3. output/LAKRobo6_Sync_AppVaThucTe_16x9_40s.mp4              (1920x1080, Widescreen Dual View for YouTube / Desktop)

Usage:
  python LAKRobo6-Video\scripts\compose_sync_real_app_40s.py [--preview]
"""
import os
import shutil
import glob
import math
import time
import argparse
import subprocess
from PIL import Image, ImageDraw, ImageFont

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJ_DIR = os.path.dirname(SCRIPT_DIR)
OUT_DIR = os.path.join(PROJ_DIR, "output")
TIKTOK_DIR = os.path.join(OUT_DIR, "TikTok_9x16")
PREVIEW_DIR = os.path.join(OUT_DIR, "_preview")

REAL_MP4 = os.path.join(PROJ_DIR, "2aOboRLWavkz5CkoK8YEi4hePZxhF8YWQ1bZo2qW.mp4")
APP_MP4 = os.path.join(PROJ_DIR, "Recording 2026-12-23 175943.mp4")

FPS = 30
TOTAL_FRAMES = 1200  # 40.00s @ 30fps
SYNC_OFFSET = 3.35   # t_app = t_real + 3.35s

# Timeline frame boundaries (0..1199)
F_INTRO_END = 72     # 0.00s .. 2.40s (72 frames)
F_RUN_END = 1158     # 2.40s .. 38.60s (1086 frames -> 56.85s raw @ 1.5704x)
REAL_RUN_END = 56.85


def find_ffmpeg_exe():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    for cand in glob.glob(
        os.path.join(
            os.environ.get("LOCALAPPDATA", ""),
            "Programs",
            "Python",
            "Python*",
            "Lib",
            "site-packages",
            "imageio_ffmpeg",
            "binaries",
            "ffmpeg*.exe",
        )
    ):
        if os.path.exists(cand):
            return cand
    raise RuntimeError("FFmpeg executable not found!")


FFMPEG_EXE = find_ffmpeg_exe()


def load_font(size, bold=False):
    cands = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\seguisb.ttf", r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for p in cands:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def load_mono_font(size):
    for p in [r"C:\Windows\Fonts\consolab.ttf", r"C:\Windows\Fonts\segoeuib.ttf"]:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


FONT_BADGE = load_mono_font(20)
FONT_PIP_HDR = load_font(19, bold=True)
FONT_PIP_TAG = load_mono_font(17)


def fit_font(draw, text, base_size, min_size, max_w, bold=True):
    sz = base_size
    while sz > min_size:
        fnt = load_font(sz, bold=bold)
        tb = draw.textbbox((0, 0), text, font=fnt)
        if (tb[2] - tb[0]) <= max_w:
            return fnt
        sz -= 2
    return load_font(min_size, bold=bold)


def map_timeline(f_idx):
    """
    Given output frame index f_idx in [0..1199], returns exact synchronized
    (t_real, t_app, phase_info_dict).
    """
    if f_idx < F_INTRO_END:
        u = f_idx / float(F_INTRO_END)
        t_app = 0.95 + u * (SYNC_OFFSET - 0.95)  # 0.95s -> 3.35s at 1.0x
        t_real = 0.00
    elif f_idx < F_RUN_END:
        u = (f_idx - F_INTRO_END) / float(F_RUN_END - F_INTRO_END)
        t_real = u * REAL_RUN_END                # 0.00s -> 56.85s
        t_app = t_real + SYNC_OFFSET             # 3.35s -> 60.20s
    else:
        dt = (f_idx - F_RUN_END) / float(FPS)    # 0.00s -> 1.40s
        t_real = min(57.55, REAL_RUN_END + dt * 0.5)
        t_app = REAL_RUN_END + SYNC_OFFSET + dt  # 60.20s -> 61.60s

    # Milestone mapping based on real robot trajectory landmarks
    if f_idx < F_INTRO_END:
        info = {
            "step": "KHỞI ĐỘNG · KẾT NỐI STM32 COM11",
            "title": "Bấm \"Chạy Thực Tế\" Từ Phần Mềm 3D",
            "sub": "Truyền trực tiếp 61 lệnh quỹ đạo OLP xuống mạch điều khiển",
            "pip_tag": "CLICK ▶ CHẠY THỰC TẾ",
            "accent": (0, 224, 255),
        }
    elif t_real < 14.20:
        info = {
            "step": "ĐIỂM #1 / 6 · LỆNH MOVEJ ĐA KHỚP",
            "title": "Phối Hợp 6 Khớp Vươn Đỉnh Phải",
            "sub": "Mô hình 3D & cánh tay thực tế nâng đồng bộ lên Z = 486.8 mm",
            "pip_tag": "MOVEJ -> WP #1",
            "accent": (0, 224, 255),
        }
    elif t_real < 24.50:
        info = {
            "step": "ĐIỂM #2 / 6 · QUÉT CUNG TRÊN CAO",
            "title": "Xoay Trục Đế J1 Sang Đỉnh Trái",
            "sub": "Phản hồi góc khớp thời gian thực giữ quỹ đạo mượt không giật",
            "pip_tag": "MOVEJ -> WP #2",
            "accent": (56, 189, 248),
        }
    elif t_real < 34.00:
        info = {
            "step": "ĐIỂM #3 / 6 · NỘI SUY ĐƯỜNG THẲNG MOVEL",
            "title": "Hạ Cẳng Tay Vươn Ngang Tuyến Tính",
            "sub": "Đầu công tác bám sát đường dẫn xanh lá tới Y = -396.3 mm",
            "pip_tag": "MOVEL -> WP #3",
            "accent": (52, 211, 153),
        }
    elif t_real < 43.00:
        info = {
            "step": "ĐIỂM #4 / 6 · HẠ ĐIỂM THAO TÁC THẤP",
            "title": "Hạ Thẳng Đầu TCP Xuống Z = 96 mm",
            "sub": "Kiểm soát đồng thời tư thế cổ tay J4–J5–J6 ngoài thực tế",
            "pip_tag": "MOVEL -> WP #4",
            "accent": (251, 191, 36),
        }
    elif f_idx < F_RUN_END:
        info = {
            "step": "ĐIỂM #5 -> HOME · NỘI SUY CUNG TRÒN MOVEC",
            "title": "Lượn Cung Tròn MoveC Thu Gọn Về Gốc",
            "sub": "Bám chuẩn đường cung xanh dương quét ngang về tư thế Home",
            "pip_tag": "MOVEC ARC -> HOME",
            "accent": (0, 224, 255),
        }
    else:
        info = {
            "step": "HOÀN TẤT 61/61 LỆNH · [RX] OK",
            "title": "Đồng Bộ Chính Xác Mô Phỏng & Thực Tế",
            "sub": "LAKRobo6 Studio — Lập trình ngoại tuyến & điều khiển 6-DOF",
            "pip_tag": "HOMED ✓ · 61/61 OK",
            "accent": (52, 211, 153),
        }

    return t_real, t_app, info


def build_synced_audio_wav(out_wav):
    """
    Build natural pitch-preserved robot stepper audio matching the 40.0s timeline:
      - 0.00s..2.40s : quiet ambient room tone from end of real clip (56.9s..57.6s looped softly)
      - 2.40s..38.60s: real clip 0.00s..56.85s time-compressed to 36.20s via pitch-preserving atempo=1.57044
      - 38.60s..40.00s: tail 56.85s..57.60s padded cleanly to 1.40s
    """
    speed_factor = REAL_RUN_END / ((F_RUN_END - F_INTRO_END) / float(FPS))  # 56.85 / 36.20 = 1.570442
    filter_complex = (
        f"[0:a]atrim=56.85:57.60,asetpts=PTS-STARTPTS,aloop=loop=4:size=44100,"
        f"atrim=0:2.40,asetpts=PTS-STARTPTS,highpass=f=90,volume=0.8[a0];"
        f"[0:a]atrim=0.00:{REAL_RUN_END:.3f},asetpts=PTS-STARTPTS,"
        f"highpass=f=90,atempo={speed_factor:.5f},volume=1.55,"
        f"apad=whole_dur=36.20,atrim=0:36.20,asetpts=PTS-STARTPTS[a1];"
        f"[0:a]atrim=56.85:57.62,asetpts=PTS-STARTPTS,highpass=f=90,volume=1.0,"
        f"apad=whole_dur=1.40,atrim=0:1.40,asetpts=PTS-STARTPTS[a2];"
        f"[a0][a1][a2]concat=n=3:v=0:a=1,"
        f"afade=t=in:st=0:d=0.15,afade=t=out:st=39.45:d=0.55,alimiter=limit=0.85[aout]"
    )
    cmd = [
        FFMPEG_EXE, "-y",
        "-i", REAL_MP4,
        "-filter_complex", filter_complex,
        "-map", "[aout]",
        "-c:a", "pcm_s16le",
        out_wav,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"Audio build failed: {res.stderr[-500:]}")


class SequentialVideoStream:
    """
    Zero-disk-IO sequential frame streamer! Since t_real(f) and t_app(f) are strictly
    monotonically non-decreasing across f = 0..1199, we stream frames forward directly
    from an FFmpeg stdout pipe holding ONLY 1 frame in RAM (~6 MB total, 0 MB disk).
    """
    def __init__(self, mp4_path, w, h, fps=30, extra_vf=""):
        self.mp4_path = mp4_path
        self.w = w
        self.h = h
        self.fps = fps
        self.frame_bytes = w * h * 3

        vf_parts = [f"fps={fps}"]
        if extra_vf:
            vf_parts.append(extra_vf)
        vf_parts.append(f"scale={w}:{h}:flags=lanczos")
        vf = ",".join(vf_parts)

        self.proc = subprocess.Popen(
            [
                FFMPEG_EXE,
                "-loglevel", "error",
                "-i", mp4_path,
                "-vf", vf,
                "-f", "rawvideo",
                "-pix_fmt", "rgb24",
                "-",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        self.cur_idx = -1
        self.cur_img = None
        self.eof = False

    def get_frame(self, t_sec):
        target_idx = max(0, int(round(t_sec * self.fps)))
        if self.cur_img is not None and target_idx <= self.cur_idx:
            return self.cur_img
        while self.cur_idx < target_idx and not self.eof:
            buf = self.proc.stdout.read(self.frame_bytes)
            if len(buf) < self.frame_bytes:
                self.eof = True
                break
            self.cur_idx += 1
            if self.cur_idx == target_idx or self.cur_img is None:
                self.cur_img = Image.frombytes("RGB", (self.w, self.h), buf)
        return self.cur_img

    def close(self):
        if self.proc:
            try:
                self.proc.stdout.close()
                self.proc.terminate()
                self.proc.wait(timeout=3)
            except Exception:
                pass
            self.proc = None


def grab_single_frame(mp4_path, t_sec, w, h, extra_vf=""):
    vf_parts = []
    if extra_vf:
        vf_parts.append(extra_vf)
    vf_parts.append(f"scale={w}:{h}:flags=lanczos")
    p = subprocess.Popen(
        [
            FFMPEG_EXE, "-loglevel", "error",
            "-ss", f"{t_sec:.3f}", "-i", mp4_path,
            "-vf", ",".join(vf_parts),
            "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    raw = p.stdout.read(w * h * 3)
    p.wait()
    return Image.frombytes("RGB", (w, h), raw)


def draw_9x16_frame(real_1080, app_1912, f_idx, t_real, t_app, info, include_top_text=True):
    """
    Compose 1080x1920 vertical frame:
      - Main screen: Physical 6-DOF robot (shifted down +156px when top header is enabled, or +40px when Clean)
      - Bottom-Left Corner: LAKRobo6 Studio App PiP card (never covers physical robot or STM32 board!)
    """
    canvas = Image.new("RGB", (1080, 1920), (10, 15, 24))
    y_shift = 156 if include_top_text else 36
    canvas.paste(real_1080.crop((0, 0, 1080, 1920 - y_shift)), (0, y_shift))

    dr = ImageDraw.Draw(canvas)
    accent = info["accent"]
    prog = (f_idx + 1) / float(TOTAL_FRAMES)

    # 1. Optional Sleek Top Milestone Header Card (y = 18 .. 148)
    if include_top_text:
        cx0, cy0, cx1, cy1 = 24, 16, 1056, 146
        dr.rounded_rectangle(
            [cx0, cy0, cx1, cy1],
            radius=18,
            fill=(12, 19, 33),
            outline=accent,
            width=2,
        )
        dr.rounded_rectangle([cx0, cy0 + 14, cx0 + 8, cy1 - 14], radius=4, fill=accent)

        max_tw = (cx1 - cx0) - 52
        f_title = fit_font(dr, info["title"], 33, 24, max_tw, bold=True)
        f_sub = fit_font(dr, info["sub"], 21, 16, max_tw, bold=False)

        dr.text((cx0 + 26, cy0 + 10), info["step"], font=FONT_BADGE, fill=accent)
        dr.text((cx0 + 26, cy0 + 38), info["title"], font=f_title, fill=(248, 250, 255))
        dr.text((cx0 + 26, cy0 + 84), info["sub"], font=f_sub, fill=(180, 198, 224))

        # Thin progress line at bottom of top card
        px0, px1 = cx0 + 26, cx1 - 26
        py0, py1 = cy1 - 11, cy1 - 6
        dr.rounded_rectangle([px0, py0, px1, py1], radius=3, fill=(30, 44, 68))
        pw = int((px1 - px0) * max(0.02, min(1.0, prog)))
        dr.rounded_rectangle([px0, py0, px0 + pw, py1], radius=3, fill=accent)

    # 2. Bottom-Left Corner App PiP Window (x = 24..704, y = 1384..1896 -> 680x512)
    pip_x0, pip_y0 = 24, 1384
    pip_w, pip_h = 680, 512
    pip_x1, pip_y1 = pip_x0 + pip_w, pip_y0 + pip_h

    # Subtle outer shadow + card body
    dr.rounded_rectangle([pip_x0 + 4, pip_y0 + 6, pip_x1 + 6, pip_y1 + 8], radius=18, fill=(4, 7, 12))
    dr.rounded_rectangle([pip_x0, pip_y0, pip_x1, pip_y1], radius=16, fill=(11, 17, 29), outline=accent, width=3)

    # PiP Top Mini Title Bar (36px)
    dr.rounded_rectangle([pip_x0 + 3, pip_y0 + 3, pip_x1 - 3, pip_y0 + 38], radius=13, fill=(17, 26, 44))
    dr.ellipse([pip_x0 + 16, pip_y0 + 14, pip_x0 + 28, pip_y0 + 26], fill=(52, 211, 153))
    dr.text((pip_x0 + 36, pip_y0 + 8), "LAKROBO6 STUDIO · MÔ PHỎNG 3D", font=FONT_PIP_HDR, fill=(240, 246, 255))

    tb_tag = dr.textbbox((0, 0), info["pip_tag"], font=FONT_PIP_TAG)
    tw_tag = tb_tag[2] - tb_tag[0]
    dr.text((pip_x1 - tw_tag - 16, pip_y0 + 10), info["pip_tag"], font=FONT_PIP_TAG, fill=accent)

    # PiP Main Video Area (672 x 420 at y = pip_y0 + 40)
    vid_w, vid_h = 672, 420
    if f_idx < F_INTRO_END:
        # Show 3D Twin + Right OLP Control Panel so viewer sees mouse click "▶ Chạy Thực Tế"!
        # Raw app is 1912x1024; crop x=548..1908 (1360), y=124..974 (850) -> 1.60:1 aspect!
        cx_a, cy_a, cw_a, ch_a = 548, 124, 1360, 850
        app_crop = app_1912.crop((cx_a, cy_a, cx_a + cw_a, cy_a + ch_a)).resize((vid_w, vid_h), Image.Resampling.LANCZOS)
        # Highlight ring around "▶ Chạy Thực Tế" button (in raw 1912x1024, button center is x=1790, y=628)
        if 1.90 <= t_app <= 3.30:
            bx = int((1790 - cx_a) * (vid_w / float(cw_a)))
            by = int((628 - cy_a) * (vid_h / float(ch_a)))
            bdr = ImageDraw.Draw(app_crop)
            bdr.rounded_rectangle([bx - 48, by - 16, bx + 48, by + 16], radius=8, outline=(255, 230, 0), width=3)
    else:
        # Zoom cleanly onto 3D Digital Twin + Full Green/Blue OLP Trajectory!
        # Crop x=512..1376 (864), y=248..788 (540) -> 1.60:1 aspect!
        app_crop = app_1912.crop((512, 248, 512 + 864, 248 + 540)).resize((vid_w, vid_h), Image.Resampling.LANCZOS)

    canvas.paste(app_crop, (pip_x0 + 4, pip_y0 + 40))

    # PiP Bottom Authentic Live Telemetry Bar (46px at y = pip_y0 + 462):
    # Left half: live "STM32F103: MOVING | J1..J6" cropped from raw app (16..396, 900..966 -> 380x66)
    # Right half: live "TCP: X / Y / Z" cropped from raw app (1086..1466, 954..992 -> 380x38)
    stm_strip = app_1912.crop((14, 898, 398, 984)).resize((346, 44), Image.Resampling.LANCZOS)
    tcp_strip = app_1912.crop((1084, 952, 1472, 992)).resize((322, 34), Image.Resampling.LANCZOS)
    dr.rectangle([pip_x0 + 4, pip_y0 + 461, pip_x1 - 4, pip_y1 - 4], fill=(13, 20, 32))
    canvas.paste(stm_strip, (pip_x0 + 6, pip_y0 + 463))
    canvas.paste(tcp_strip, (pip_x0 + 354, pip_y0 + 468))
    dr.line([(pip_x0 + 4, pip_y0 + 461), (pip_x1 - 4, pip_y0 + 461)], fill=(38, 58, 88), width=1)

    return canvas


def draw_16x9_frame(real_1080, app_1912, f_idx, t_real, t_app, info):
    """
    Compose 1920x1080 widescreen dual-view frame for Desktop / YouTube / Thesis defense:
      - Left/Center (x=24..1316, y=126..1056): Full LAKRobo6 Studio Desktop UI (1292x692) + milestone bar
      - Right Hero Panel (x=1336..1896, y=24..1056): Full uncropped Real Physical 6-DOF Robot (560x1032)
    """
    canvas = Image.new("RGB", (1920, 1080), (10, 15, 24))
    dr = ImageDraw.Draw(canvas)
    accent = info["accent"]
    prog = (f_idx + 1) / float(TOTAL_FRAMES)

    # Top-Left Header Card (x=24..1316, y=24..138)
    dr.rounded_rectangle([24, 24, 1316, 138], radius=16, fill=(13, 21, 36), outline=accent, width=2)
    dr.rounded_rectangle([24, 38, 32, 124], radius=4, fill=accent)
    f_t16 = fit_font(dr, info["title"], 32, 24, 820, bold=True)
    f_s16 = fit_font(dr, info["sub"], 21, 16, 1220, bold=False)
    dr.text((52, 34), f"LAKROBO6 DIGITAL TWIN · {info['step']}", font=FONT_BADGE, fill=accent)
    dr.text((52, 62), info["title"], font=f_t16, fill=(248, 250, 255))
    dr.text((52, 102), info["sub"], font=f_s16, fill=(180, 198, 224))

    # Progress bar on top-right of header card
    px0, px1 = 920, 1292
    dr.rounded_rectangle([px0, 42, px1, 50], radius=4, fill=(30, 44, 68))
    dr.rounded_rectangle([px0, 42, px0 + int((px1 - px0) * prog), 50], radius=4, fill=accent)

    # Left Main Panel: Full App UI (1292 x 692 at x=24, y=156) + Bottom zoomed 3D+Telemetry dock
    app_w, app_h = 1292, 692
    app_scaled = app_1912.resize((app_w, app_h), Image.Resampling.LANCZOS)
    if f_idx < F_INTRO_END and 1.90 <= t_app <= 3.30:
        bx = int(1790 * (app_w / 1912.0))
        by = int(628 * (app_h / 1024.0))
        adr = ImageDraw.Draw(app_scaled)
        adr.rounded_rectangle([bx - 48, by - 16, bx + 48, by + 16], radius=8, outline=(255, 230, 0), width=3)

    dr.rounded_rectangle([22, 154, 24 + app_w + 2, 156 + app_h + 2], radius=14, outline=(48, 72, 108), width=2)
    canvas.paste(app_scaled, (24, 156))

    # Bottom-left status strip (y=866..1056) showing zoomed live STM32 telemetry + trajectory sync note
    dr.rounded_rectangle([24, 866, 1316, 1056], radius=14, fill=(13, 20, 34), outline=(38, 58, 88), width=2)
    stm_big = app_1912.crop((10, 896, 405, 986)).resize((560, 126), Image.Resampling.LANCZOS)
    term_big = app_1912.crop((1485, 896, 1904, 1016)).resize((660, 158), Image.Resampling.LANCZOS)
    canvas.paste(stm_big, (42, 908))
    canvas.paste(term_big, (636, 882))
    dr.text((44, 876), "PHẢN HỒI GÓC KHỚP STM32F103 REALTIME (J1–J6)", font=FONT_PIP_TAG, fill=accent)

    # Right Full-Height Real Physical Robot Panel (560 x 996 inside x=1336..1896, y=24..1056)
    dr.rounded_rectangle([1334, 22, 1898, 1058], radius=16, fill=(12, 19, 33), outline=accent, width=3)
    dr.rounded_rectangle([1337, 25, 1895, 62], radius=13, fill=(17, 26, 44))
    dr.ellipse([1352, 37, 1364, 49], fill=(52, 211, 153))
    dr.text((1374, 31), "CÁNH TAY 6-DOF THỰC TẾ (LIVE)", font=FONT_PIP_HDR, fill=(244, 248, 255))
    real_panel = real_1080.resize((556, 988), Image.Resampling.LANCZOS)
    canvas.paste(real_panel, (1338, 64))

    return canvas


def spawn_mp4_encoder(target_mp4, w, h, wav_path):
    return subprocess.Popen(
        [
            FFMPEG_EXE, "-y",
            "-loglevel", "error",
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", f"{w}x{h}",
            "-r", str(FPS),
            "-i", "-",
            "-i", wav_path,
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "160k",
            "-shortest",
            "-movflags", "+faststart",
            target_mp4,
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true", help="Render quick 6-phase preview sheets only")
    args = parser.parse_args()

    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(TIKTOK_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)

    cache_dir = os.path.join(PREVIEW_DIR, "_raw_cache")
    if os.path.exists(cache_dir):
        shutil.rmtree(cache_dir, ignore_errors=True)

    if args.preview:
        sample_frames = [45, 220, 440, 630, 815, 1040]
        strip_9x16 = Image.new("RGB", (len(sample_frames) * 360, 640))
        strip_16x9 = Image.new("RGB", (2 * 640, 3 * 360))
        for k, f_idx in enumerate(sample_frames):
            tr, ta, info = map_timeline(f_idx)
            im_r = grab_single_frame(REAL_MP4, tr, 1080, 1920, extra_vf="eq=contrast=1.04:saturation=1.06")
            im_a = grab_single_frame(APP_MP4, ta, 1912, 1024)
            c9 = draw_9x16_frame(im_r, im_a, f_idx, tr, ta, info, include_top_text=True)
            c16 = draw_16x9_frame(im_r, im_a, f_idx, tr, ta, info)
            strip_9x16.paste(c9.resize((360, 640), Image.Resampling.LANCZOS), (k * 360, 0))
            strip_16x9.paste(c16.resize((640, 360), Image.Resampling.LANCZOS), ((k % 2) * 640, (k // 2) * 360))

        p9 = os.path.join(PREVIEW_DIR, "sync_40s_9x16_preview.jpg")
        p16 = os.path.join(PREVIEW_DIR, "sync_40s_16x9_preview.jpg")
        strip_9x16.save(p9, quality=90)
        strip_16x9.save(p16, quality=90)
        print("Saved previews:\n ", p9, "\n ", p16, flush=True)
        return

    real_reader = SequentialVideoStream(
        REAL_MP4, 1080, 1920, fps=30, extra_vf="eq=contrast=1.04:saturation=1.06"
    )
    app_reader = SequentialVideoStream(APP_MP4, 1912, 1024, fps=30)

    try:

        wav_path = os.path.join(PREVIEW_DIR, "_sync_40s_audio.wav")
        build_synced_audio_wav(wav_path)

        out_9x16 = os.path.join(TIKTOK_DIR, "LAKRobo6_Sync_AppVaThucTe_40s.mp4")
        out_9x16_clean = os.path.join(TIKTOK_DIR, "LAKRobo6_Sync_AppVaThucTe_40s_Clean.mp4")
        out_16x9 = os.path.join(OUT_DIR, "LAKRobo6_Sync_AppVaThucTe_16x9_40s.mp4")

        enc_9 = spawn_mp4_encoder(out_9x16, 1080, 1920, wav_path)
        enc_9c = spawn_mp4_encoder(out_9x16_clean, 1080, 1920, wav_path)
        enc_16 = spawn_mp4_encoder(out_16x9, 1920, 1080, wav_path)

        print(f"Rendering {TOTAL_FRAMES} synchronized frames (40.00s @ 30fps)...", flush=True)
        for f_idx in range(TOTAL_FRAMES):
            tr, ta, info = map_timeline(f_idx)
            im_r = real_reader.get_frame(tr)
            im_a = app_reader.get_frame(ta)

            fr_9 = draw_9x16_frame(im_r, im_a, f_idx, tr, ta, info, include_top_text=True)
            fr_9c = draw_9x16_frame(im_r, im_a, f_idx, tr, ta, info, include_top_text=False)
            fr_16 = draw_16x9_frame(im_r, im_a, f_idx, tr, ta, info)

            enc_9.stdin.write(fr_9.tobytes())
            enc_9c.stdin.write(fr_9c.tobytes())
            enc_16.stdin.write(fr_16.tobytes())

            if (f_idx + 1) % 240 == 0 or f_idx == TOTAL_FRAMES - 1:
                print(
                    f"  [{f_idx+1:04d}/{TOTAL_FRAMES}] out={((f_idx+1)/FPS):4.1f}s | "
                    f"REAL={tr:5.2f}s <-> APP={ta:5.2f}s | {info['pip_tag']} ({time.time() - t0:.1f}s)",
                    flush=True,
                )

        for enc in (enc_9, enc_9c, enc_16):
            enc.stdin.close()
        for name, enc in (("9x16", enc_9), ("9x16_Clean", enc_9c), ("16x9", enc_16)):
            rc = enc.wait()
            if rc != 0:
                raise RuntimeError(f"Encoder {name} failed with exit code {rc}")

        if os.path.exists(wav_path):
            os.remove(wav_path)

        for p in (out_9x16, out_9x16_clean, out_16x9):
            print(f"  [DONE] {p} ({os.path.getsize(p)/(1024*1024):.2f} MB)", flush=True)
        print(f"ALL FINISHED in {time.time() - t0:.1f}s!", flush=True)

    finally:
        real_reader.close()
        app_reader.close()


if __name__ == "__main__":
    main()
