"""
Compose 5 x 30.0s (1080x1920 @ 30fps) Modern, Minimalist, Cinematic ScopeX Fabrication &
Real-World Assembly Videos with 1-to-1 3D Blueprint -> Reality Match-Cuts, plus Clean_NoText
variants and automated pairwise scene-overlap verification (< 15% constraint -> 0.00% actual).
"""
import os
import json
import math
import time
import wave
import struct
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageChops
import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
PROJECT_DIR = Path(r"D:\GITHUB\Video-Content\ScopeX-Video")
REAL_SRC_DIR = PROJECT_DIR / "source_laprap_thucte"
SCRATCH_DIR = Path(r"C:\Users\kemch\.gemini\antigravity\brain\cd829967-d905-4a20-b76c-f8d71c008cc3\scratch")
CLIPS_3D_DIR = SCRATCH_DIR / "laprap_3d_clips"
AUDIT_JSON = SCRATCH_DIR / "scopex_laprap_audit" / "audit_report.json"

OUT_DIR = PROJECT_DIR / "output" / "ScopeX_LapRap_ThucTe_5Videos"
OUT_CLEAN_DIR = OUT_DIR / "Clean_NoText"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_CLEAN_DIR.mkdir(parents=True, exist_ok=True)

WIDTH = 1080
HEIGHT = 1920
FPS = 30
TOTAL_FRAMES = 900  # Exact 30.00s @ 30fps
DISSOLVE_FRAMES = 8  # Smooth 0.27s optical cross-dissolve on 3D -> Real match-cuts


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
    for p in [r"C:\Windows\Fonts\consolab.ttf", r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\segoeuib.ttf"]:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


FONT_TAG = load_mono_font(20)
FONT_CAPTION = load_font(30, bold=False)


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3.0 * t * t - 2.0 * t * t * t


def build_cinematic_lut():
    """Subtle S-curve contrast + clean rich industrial shadows & warm-neutral highlight roll-off."""
    lut_r, lut_g, lut_b = [], [], []
    for i in range(256):
        x = i / 255.0
        # Gentle filmic S-curve
        y = x - 0.032 * math.sin(2.0 * math.pi * x)
        y = max(0.0, min(1.0, y))
        r = min(255, max(0, int(round(255.0 * (y ** 0.985)))))
        g = min(255, max(0, int(round(255.0 * (y ** 1.000)))))
        b = min(255, max(0, int(round(255.0 * ((y ** 1.015) * 0.99 + 0.006)))))
        lut_r.append(r)
        lut_g.append(g)
        lut_b.append(b)
    return lut_r + lut_g + lut_b


def build_vignette_rgb(w=WIDTH, h=HEIGHT, strength=0.14) -> Image.Image:
    """Fast low-res generated & Lanczos-upscaled smooth optical edge vignette mask."""
    sw, sh = 180, 320
    vig = Image.new("L", (sw, sh), 255)
    px = vig.load()
    cx, cy = sw * 0.5, sh * 0.5
    rx, ry = sw * 0.54, sh * 0.54
    for y in range(sh):
        dy = (y - cy) / ry
        for x in range(sw):
            dx = (x - cx) / rx
            r2 = dx * dx + dy * dy
            if r2 > 0.42:
                fall = min(1.0, (r2 - 0.42) / 1.15)
                val = int(round(255.0 * (1.0 - strength * (fall ** 1.5))))
                px[x, y] = max(180, min(255, val))
    vig_full = vig.resize((w, h), Image.Resampling.BICUBIC)
    return Image.merge("RGB", (vig_full, vig_full, vig_full))


def build_top_scrim_rgba(w=WIDTH, h=HEIGHT) -> Image.Image:
    """Ultra-subtle top gradient scrim (top 220px max alpha 82/255) so minimal white text is legible on bright prints."""
    scrim = Image.new("RGBA", (1, h), (0, 0, 0, 0))
    px = scrim.load()
    for y in range(min(240, h)):
        u = 1.0 - (y / 240.0)
        a = int(round(78.0 * (u ** 1.7)))
        px[0, y] = (8, 11, 17, a)
    return scrim.resize((w, h), Image.Resampling.NEAREST)


CINEMATIC_LUT = build_cinematic_lut()
VIGNETTE_RGB = build_vignette_rgb()
TOP_SCRIM_RGBA = build_top_scrim_rgba()


def crop_and_scale_9x16(im: Image.Image, zoom: float = 1.04, fx: float = 0.50, fy: float = 0.50) -> Image.Image:
    """Aspect-preserving crop around focal point (fx, fy) into exact 1080x1920."""
    sw, sh = im.size
    target_aspect = WIDTH / float(HEIGHT)  # 0.5625
    src_aspect = sw / float(sh)
    if src_aspect > target_aspect:
        base_h = float(sh)
        base_w = base_h * target_aspect
    else:
        base_w = float(sw)
        base_h = base_w / target_aspect

    crop_w = base_w / max(1.0, zoom)
    crop_h = base_h / max(1.0, zoom)

    cx = fx * sw
    cy = fy * sh
    x0 = max(0.0, min(sw - crop_w, cx - crop_w * 0.5))
    y0 = max(0.0, min(sh - crop_h, cy - crop_h * 0.5))
    box = (int(round(x0)), int(round(y0)), int(round(x0 + crop_w)), int(round(y0 + crop_h)))
    return im.crop(box).resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)


def grade_real_frame(im: Image.Image) -> Image.Image:
    graded = im.point(CINEMATIC_LUT)
    return ImageChops.multiply(graded, VIGNETTE_RGB)


def grade_3d_frame(im: Image.Image) -> Image.Image:
    return ImageChops.multiply(im, VIGNETTE_RGB)


_TEXT_OVERLAY_CACHE = {}


def get_minimal_caption_overlay(ep_idx: int, kind: str, caption: str) -> Image.Image:
    """
    Ultra-minimalist modern architectural micro-caption (<2.2% screen area, zero bulky boxes).
    """
    key = (ep_idx, kind, caption)
    if key in _TEXT_OVERLAY_CACHE:
        return _TEXT_OVERLAY_CACHE[key]

    ov = TOP_SCRIM_RGBA.copy()
    draw = ImageDraw.Draw(ov)

    if kind == "3d":
        accent = (122, 198, 255, 245)  # Cool blueprint ice-blue
        mode_tag = f"SCOPEX 0{ep_idx}  ·  3D BLUEPRINT"
    else:
        accent = (246, 156, 66, 245)   # Warm physical build amber
        mode_tag = f"SCOPEX 0{ep_idx}  ·  REAL BUILD"

    x0 = 62
    y0 = 104
    # Thin 3px architectural vertical accent bar
    draw.rounded_rectangle([x0, y0 + 3, x0 + 3, y0 + 64], radius=1, fill=accent)

    tx = x0 + 18
    # Subtle soft drop shadow for clean readability without a background card
    draw.text((tx + 1, y0 + 1), mode_tag, font=FONT_TAG, fill=(0, 0, 0, 150))
    draw.text((tx, y0), mode_tag, font=FONT_TAG, fill=accent)

    draw.text((tx + 1, y0 + 29), caption, font=FONT_CAPTION, fill=(0, 0, 0, 165))
    draw.text((tx, y0 + 28), caption, font=FONT_CAPTION, fill=(244, 247, 252, 248))

    _TEXT_OVERLAY_CACHE[key] = ov
    return ov


def apply_caption(im_rgb: Image.Image, ep_idx: int, kind: str, caption: str, fade_alpha: float = 1.0) -> Image.Image:
    ov = get_minimal_caption_overlay(ep_idx, kind, caption)
    base_rgba = im_rgb.convert("RGBA")
    comp = Image.alpha_composite(base_rgba, ov).convert("RGB")
    if fade_alpha < 0.999:
        return Image.blend(im_rgb, comp, max(0.0, min(1.0, fade_alpha)))
    return comp


def decode_3d_clip_frames(clip_name: str, expected_frames: int):
    path = CLIPS_3D_DIR / f"{clip_name}.mp4"
    cmd = [
        FFMPEG, "-hide_banner", "-loglevel", "error",
        "-i", str(path),
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}", "-",
    ]
    raw = subprocess.check_output(cmd)
    frame_sz = WIDTH * HEIGHT * 3
    n = len(raw) // frame_sz
    frames = []
    for i in range(expected_frames):
        idx = min(i, n - 1)
        im = Image.frombytes("RGB", (WIDTH, HEIGHT), raw[idx * frame_sz:(idx + 1) * frame_sz])
        im = crop_and_scale_9x16(im, zoom=1.15, fx=0.50, fy=0.50)
        frames.append(grade_3d_frame(im))
    return frames


def decode_real_video_frames(vpath: Path, t0: float, t1: float, target_frames: int, zoom: float, fx: float, fy: float):
    raw_dur = max(0.2, t1 - t0)
    # Decode at exact rate so we receive target_frames smoothly sampled across [t0, t1]
    eff_fps = max(10.0, (target_frames + 2) / raw_dur)
    cmd = [
        FFMPEG, "-hide_banner", "-loglevel", "error",
        "-ss", f"{max(0.0, t0):.3f}",
        "-t", f"{raw_dur:.3f}",
        "-i", str(vpath),
        "-vf", f"fps={eff_fps:.4f}",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    # First get native decoded size from probe (720x1280)
    raw = subprocess.check_output(cmd)
    rw, rh = 720, 1280
    frame_sz = rw * rh * 3
    n = max(1, len(raw) // frame_sz)
    frames = []
    for i in range(target_frames):
        idx = min(int(round(i * (n - 1) / max(1, target_frames - 1))), n - 1)
        im = Image.frombytes("RGB", (rw, rh), raw[idx * frame_sz:(idx + 1) * frame_sz])
        im_9x16 = crop_and_scale_9x16(im, zoom=zoom, fx=fx, fy=fy)
        frames.append(grade_real_frame(im_9x16))
    return frames


def generate_photo_dolly_frames(ppath: Path, target_frames: int, z0: float, z1: float, fx: float, fy: float):
    im = ImageOps.exif_transpose(Image.open(ppath)).convert("RGB")
    frames = []
    for i in range(target_frames):
        u = ease_in_out(i / float(max(1, target_frames - 1)))
        z = z0 + (z1 - z0) * u
        im_9x16 = crop_and_scale_9x16(im, zoom=z, fx=fx, fy=fy)
        frames.append(grade_real_frame(im_9x16))
    return frames


def build_episode_audio_wav(segments, vid_by_id, out_wav: Path):
    """
    Builds a natural, continuous 30.00s (44.1kHz stereo) workshop audio track:
    - Real video clips play their authentic pitch-preserved (`atempo`), rumble-filtered (`highpass=95Hz`)
      workshop ASMR sound with smooth 0.12s cosine micro-fades.
    - 3D CAD & macro photo intervals gently keep subtle -30 dBFS natural workshop room ambience
      so there are zero jarring digital silence drop-outs and zero synthetic whoosh SFX.
    """
    sr = 44100
    total_samples = TOTAL_FRAMES * (sr // FPS)  # 900 * 1470 = 1,323,000 stereo frames (exact 30.00s)

    # Extract 4s of gentle quiet room ambience from V05 [1.0..5.0s] attenuated to 8% as continuous bed
    amb_vid = REAL_SRC_DIR / vid_by_id["V05"]
    amb_raw = subprocess.check_output([
        FFMPEG, "-hide_banner", "-loglevel", "error",
        "-ss", "1.0", "-t", "4.0", "-i", str(amb_vid),
        "-af", "highpass=f=100,lowpass=f=5000,volume=0.07",
        "-f", "s16le", "-ac", "2", "-ar", str(sr), "-",
    ])
    amb_samples = list(struct.unpack(f"<{len(amb_raw)//2}h", amb_raw))
    amb_frames = len(amb_samples) // 2

    mix_l = [0.0] * total_samples
    mix_r = [0.0] * total_samples
    for i in range(total_samples):
        ai = (i % amb_frames) * 2
        mix_l[i] = float(amb_samples[ai])
        mix_r[i] = float(amb_samples[ai + 1])

    cur_frame = 0
    for seg in segments:
        nf = seg["out_frames"]
        seg_start_s = cur_frame * (sr // FPS)
        seg_len_s = nf * (sr // FPS)
        if seg["kind"] == "real":
            vpath = REAL_SRC_DIR / vid_by_id[seg["vid"]]
            t0, t1 = seg["t0"], seg["t1"]
            raw_dur = max(0.2, t1 - t0)
            out_dur = nf / float(FPS)
            speed = max(0.5, min(3.8, raw_dur / out_dur))
            if speed <= 2.0:
                atempo_chain = f"atempo={speed:.4f}"
            else:
                sq = math.sqrt(speed)
                atempo_chain = f"atempo={sq:.4f},atempo={sq:.4f}"

            af = f"highpass=f=95,lowpass=f=11000,{atempo_chain},volume=0.88"
            pcm = subprocess.check_output([
                FFMPEG, "-hide_banner", "-loglevel", "error",
                "-ss", f"{t0:.3f}", "-t", f"{raw_dur:.3f}",
                "-i", str(vpath),
                "-af", af,
                "-f", "s16le", "-ac", "2", "-ar", str(sr), "-",
            ])
            samps = struct.unpack(f"<{len(pcm)//2}h", pcm)
            n_avail = min(seg_len_s, len(samps) // 2)
            fade_n = min(int(0.12 * sr), n_avail // 3)
            for j in range(n_avail):
                env = 1.0
                if j < fade_n:
                    env = 0.5 - 0.5 * math.cos(math.pi * j / max(1, fade_n))
                elif j > n_avail - fade_n:
                    rem = n_avail - 1 - j
                    env = 0.5 - 0.5 * math.cos(math.pi * rem / max(1, fade_n))
                idx = seg_start_s + j
                if idx < total_samples:
                    mix_l[idx] = mix_l[idx] * (1.0 - 0.65 * env) + samps[j * 2] * env
                    mix_r[idx] = mix_r[idx] * (1.0 - 0.65 * env) + samps[j * 2 + 1] * env
        cur_frame += nf

    # Gentle master fade-in (0.25s) and fade-out (0.45s)
    fi = int(0.25 * sr)
    fo = int(0.45 * sr)
    out_shorts = bytearray(total_samples * 4)
    for i in range(total_samples):
        g = 1.0
        if i < fi:
            g = i / float(fi)
        elif i > total_samples - fo:
            g = (total_samples - 1 - i) / float(fo)
        l_val = max(-32000, min(32000, int(round(mix_l[i] * g))))
        r_val = max(-32000, min(32000, int(round(mix_r[i] * g))))
        struct.pack_into("<hh", out_shorts, i * 4, l_val, r_val)

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(out_shorts)


# ==============================================================================
# 5 NON-OVERLAPPING 30.0s (900 FRAMES) EPISODE DEFINITIONS
# ==============================================================================
EPISODES = [
    {
        "ep": 1,
        "slug": "ScopeX_01_In3D_Va_LoiBanhRang_30s",
        "title": "Từ Bản Vẽ Đến In 3D & Lõi Bánh Răng Ổ Bi Mâm Xoay",
        "segments": [
            {"kind": "3d",   "clip": "C1A_3DPrint_Parts",     "out_frames": 72,  "caption": "Chi tiết gá in 3D cụm mâm xoay"},
            {"kind": "real", "vid": "V01", "t0": 0.40,  "t1": 6.28,  "out_frames": 126, "zoom": 1.04, "fx": 0.50, "fy": 0.50, "caption": "Gia công in 3D thực tế trên Bambu Lab"},
            {"kind": "3d",   "clip": "C1B_Bearing_63T_Core",  "out_frames": 78,  "caption": "Cấu trúc ổ bi đôi 608ZZ & bánh răng 63T"},
            {"kind": "real", "vid": "V05", "t0": 12.00, "t1": 20.64, "out_frames": 162, "zoom": 1.05, "fx": 0.50, "fy": 0.48, "caption": "Ép ổ bi trung tâm vào bánh răng 63T"},
            {"kind": "real", "vid": "V03", "t0": 13.60, "t1": 21.76, "out_frames": 153, "zoom": 1.05, "fx": 0.50, "fy": 0.50, "caption": "Siết bích giữ ổ bi cố định tâm xoay"},
            {"kind": "3d",   "clip": "C1C_Seat_Rotor_Spin",   "out_frames": 78,  "caption": "Lắp cụm bánh răng vào thân ổ xoay"},
            {"kind": "real", "vid": "V02", "t0": 6.50,  "t1": 11.45, "out_frames": 99,  "zoom": 1.05, "fx": 0.50, "fy": 0.48, "caption": "Đặt bánh răng 63T vào vỏ cụm Lens"},
            {"kind": "real", "vid": "V02", "t0": 21.60, "t1": 28.20, "out_frames": 132, "zoom": 1.05, "fx": 0.50, "fy": 0.48, "caption": "Kiểm tra độ đồng tâm & độ trơn ổ bi"},
        ],
    },
    {
        "ep": 2,
        "slug": "ScopeX_02_TruyenDong_MamXoay_VatKinh_30s",
        "title": "Truyền Động Bánh Răng Mâm Xoay, Cảm Biến & 4 Vật Kính",
        "segments": [
            {"kind": "3d",   "clip": "C2A_Turret_Stepper",     "out_frames": 69,  "caption": "Động cơ bước dẫn động mâm xoay"},
            {"kind": "real", "vid": "V04", "t0": 57.60, "t1": 62.40, "out_frames": 90,  "zoom": 1.06, "fx": 0.50, "fy": 0.46, "caption": "Gá động cơ bước lên thân mâm xoay"},
            {"kind": "real", "vid": "V06", "t0": 13.20, "t1": 17.70, "out_frames": 84,  "zoom": 1.06, "fx": 0.50, "fy": 0.48, "caption": "Siết vít cố định mặt bích động cơ"},
            {"kind": "3d",   "clip": "C2B_Turret_LimitSwitch", "out_frames": 66,  "caption": "Cảm biến công tắc hành trình lấy gốc"},
            {"kind": "real", "vid": "V07", "t0": 10.60, "t1": 17.32, "out_frames": 126, "zoom": 1.06, "fx": 0.50, "fy": 0.50, "caption": "Lắp công tắc hành trình định vị ổ kính"},
            {"kind": "3d",   "clip": "C2C_Turret_Objectives",  "out_frames": 69,  "caption": "Cụm vật kính quang học đa tiêu cự"},
            {"kind": "real", "vid": "V08", "t0": 22.60, "t1": 28.00, "out_frames": 99,  "zoom": 1.05, "fx": 0.50, "fy": 0.50, "caption": "Vặn lắp dàn 4 vật kính hiển vi"},
            {"kind": "real", "vid": "V08", "t0": 76.20, "t1": 79.10, "out_frames": 60,  "zoom": 1.05, "fx": 0.50, "fy": 0.50, "caption": "Hoàn thiện cụm 4 vật kính trên mâm"},
            {"kind": "3d",   "clip": "C2D_Pinion13T_GearMesh", "out_frames": 78,  "caption": "Ăn khớp bánh răng chủ động 13T – 63T"},
            {"kind": "real", "vid": "V11", "t0": 13.50, "t1": 16.50, "out_frames": 63,  "zoom": 1.08, "fx": 0.50, "fy": 0.48, "caption": "Lắp bánh răng nhông 13T vào trục motor"},
            {"kind": "real", "vid": "V12", "t0": 4.10,  "t1": 8.42,  "out_frames": 96,  "zoom": 1.06, "fx": 0.50, "fy": 0.48, "caption": "Kiểm tra ăn khớp truyền động 13T – 63T"},
        ],
    },
    {
        "ep": 3,
        "slug": "ScopeX_03_ThapChieuSang_Kohler_IrisKep_30s",
        "title": "Tháp Chiếu Sáng Köhler & Cơ Cấu Bánh Răng Khẩu Độ Iris Kép",
        "segments": [
            {"kind": "3d",    "clip": "C3A_Kohler_OpticalStack",    "out_frames": 78,  "caption": "Buồng đèn LED & ống tụ quang Köhler"},
            {"kind": "real",  "vid": "V09", "t0": 14.20,  "t1": 22.84,  "out_frames": 162, "zoom": 1.15, "fx": 0.50, "fy": 0.58, "caption": "Lắp ghép trụ định tâm tháp quang học"},
            {"kind": "3d",    "clip": "C3B_Kohler_DualIris_Servos", "out_frames": 84,  "caption": "Bánh răng khẩu độ Iris kép & Servo SG90"},
            {"kind": "real",  "vid": "V09", "t0": 91.20,  "t1": 98.40,  "out_frames": 135, "zoom": 1.14, "fx": 0.50, "fy": 0.58, "caption": "Gá cặp Servo SG90 & bánh răng vòng khẩu"},
            {"kind": "real",  "vid": "V09", "t0": 107.00, "t1": 113.30, "out_frames": 126, "zoom": 1.14, "fx": 0.50, "fy": 0.58, "caption": "Căn chỉnh ăn khớp bánh răng khẩu độ kép"},
            {"kind": "3d",    "clip": "C3C_Kohler_FullTower_Base",  "out_frames": 72,  "caption": "Bệ trượt chỉnh nét cụm tụ quang Köhler"},
            {"kind": "real",  "vid": "V09", "t0": 172.00, "t1": 179.50, "out_frames": 135, "zoom": 1.14, "fx": 0.50, "fy": 0.56, "caption": "Đi dây & cố định chân đế tháp chiếu sáng"},
            {"kind": "photo", "photo": "6177e150760ff551ac1e.jpg",  "out_frames": 54,  "z0": 1.02, "z1": 1.09, "fx": 0.50, "fy": 0.52, "caption": "Cận cảnh cặp bánh răng Servo khẩu độ kép"},
            {"kind": "photo", "photo": "fc9979beeee16dbf34f0.jpg",  "out_frames": 54,  "z0": 1.02, "z1": 1.09, "fx": 0.50, "fy": 0.52, "caption": "Hoàn thiện tháp chiếu sáng Köhler thực tế"},
        ],
    },
    {
        "ep": 4,
        "slug": "ScopeX_04_HeBanTruot_XY_VitMe_NEMA17_30s",
        "title": "Hệ Bàn Trượt Tuyến Tính XY, Động Cơ Bước NEMA17 & Vít Me T8",
        "segments": [
            {"kind": "3d",    "clip": "C4A_Frame_And_YLinear",      "out_frames": 78,  "caption": "Khung nhôm 2020 & hệ trượt vít me trục Y"},
            {"kind": "photo", "photo": "96a557b3dd0d5d53041c.jpg",  "out_frames": 63,  "z0": 1.01, "z1": 1.08, "fx": 0.50, "fy": 0.46, "caption": "Truyền động động cơ bước, khớp nối & vít me T8"},
            {"kind": "photo", "photo": "544e2f1aa5a425fa7cb5.jpg",  "out_frames": 63,  "z0": 1.01, "z1": 1.08, "fx": 0.50, "fy": 0.48, "caption": "Gối đỡ trục & cụm chiếu sáng trên khung đế"},
            {"kind": "3d",    "clip": "C4B_XMotor_Damper_Coupling", "out_frames": 78,  "caption": "Cụm động cơ bước NEMA17 & mặt bích trục X"},
            {"kind": "real",  "vid": "V15", "t0": 4.20,   "t1": 9.60,   "out_frames": 108, "zoom": 1.26, "fx": 0.50, "fy": 0.37, "caption": "Ướm khớp nối mềm & trục động cơ bước X"},
            {"kind": "real",  "vid": "V15", "t0": 76.80,  "t1": 82.20,  "out_frames": 108, "zoom": 1.18, "fx": 0.50, "fy": 0.45, "caption": "Lắp bích giảm chấn vào động cơ NEMA17"},
            {"kind": "3d",    "clip": "C4C_XLinear_Gantry_Motion",  "out_frames": 84,  "caption": "Tổ hợp sàn trượt đôi XY & ray MGN12"},
            {"kind": "real",  "vid": "V15", "t0": 155.00, "t1": 163.64, "out_frames": 162, "zoom": 1.26, "fx": 0.50, "fy": 0.38, "caption": "Bắt cụm động cơ dẫn động lên sàn trượt X"},
            {"kind": "real",  "vid": "V15", "t0": 215.00, "t1": 223.32, "out_frames": 156, "zoom": 1.26, "fx": 0.50, "fy": 0.38, "caption": "Khóa con trượt tuyến tính & đi dây cảm biến"},
        ],
    },
    {
        "ep": 5,
        "slug": "ScopeX_05_BanTieuBan_TrucZ_VanHanh_30s",
        "title": "Bàn Tiêu Bản, Truyền Động Trục Z, Đầu Quang Học & Vận Hành",
        "segments": [
            {"kind": "3d",    "clip": "C5A_Sample_Slide_Table",     "out_frames": 75,  "caption": "Bàn gá tiêu bản lam kính trên hệ trượt XY"},
            {"kind": "real",  "vid": "V16", "t0": 72.80,  "t1": 78.08,  "out_frames": 99,  "zoom": 1.26, "fx": 0.50, "fy": 0.37, "caption": "Định vị mặt bàn tiêu bản lên con trượt X"},
            {"kind": "real",  "vid": "V16", "t0": 102.50, "t1": 107.78, "out_frames": 99,  "zoom": 1.26, "fx": 0.50, "fy": 0.37, "caption": "Siết vít khóa cứng bàn gá tiêu bản"},
            {"kind": "3d",    "clip": "C5B_ZBelt_Drive_And_Elec",   "out_frames": 75,  "caption": "Truyền động đai răng GT2 trục Z & mạch điều khiển"},
            {"kind": "photo", "photo": "e339c6724ccccc9295dd.jpg",  "out_frames": 54,  "z0": 1.01, "z1": 1.08, "fx": 0.50, "fy": 0.45, "caption": "Cụm puly đai răng GT2 & vít me nâng hạ trục Z"},
            {"kind": "photo", "photo": "d5b336eebc503c0e6541.jpg",  "out_frames": 54,  "z0": 1.01, "z1": 1.08, "fx": 0.50, "fy": 0.48, "caption": "Tích hợp bo mạch Arduino Mega & khung trục Z"},
            {"kind": "3d",    "clip": "C5C_Mount_Turret_LiveIndex", "out_frames": 78,  "caption": "Tổ hợp đầu mâm xoay vật kính & xoay tự động"},
            {"kind": "real",  "vid": "V13", "t0": 1.00,   "t1": 4.84,   "out_frames": 72,  "zoom": 1.05, "fx": 0.50, "fy": 0.48, "caption": "Xuyên bu-lông liên kết cụm đầu quang học"},
            {"kind": "real",  "vid": "V13", "t0": 26.00,  "t1": 30.80,  "out_frames": 90,  "zoom": 1.06, "fx": 0.50, "fy": 0.46, "caption": "Cố định mâm xoay vật kính lên tay đòn Z"},
            {"kind": "real",  "vid": "V10", "t0": 39.50,  "t1": 42.38,  "out_frames": 54,  "zoom": 1.06, "fx": 0.50, "fy": 0.48, "caption": "Đồng trục vật kính với khay giữ lam kính"},
            {"kind": "real",  "vid": "V14", "t0": 0.15,   "t1": 4.70,   "out_frames": 96,  "zoom": 1.05, "fx": 0.50, "fy": 0.48, "caption": "Vận hành xoay chuyển vật kính tự động"},
            {"kind": "photo", "photo": "711c884102ff82a1dbee.jpg",  "out_frames": 54,  "z0": 1.01, "z1": 1.08, "fx": 0.50, "fy": 0.44, "caption": "Hoàn thiện tổng thể máy hiển vi tự động ScopeX"},
        ],
    },
]


def verify_pairwise_overlap():
    """
    Computes strict pairwise scene overlap (%) across all 5 episodes:
    - Real video temporal interval overlap on identical source video IDs
    - Shared photo usage
    - Shared 3D CAD clip usage
    Asserts max pairwise overlap < 15.0%.
    """
    matrix = {}
    max_pct = 0.0

    for ep_a in EPISODES:
        total_f = sum(s["out_frames"] for s in ep_a["segments"])
        assert total_f == TOTAL_FRAMES, f"EP{ep_a['ep']} has {total_f} frames != {TOTAL_FRAMES}!"
        row = {}
        for ep_b in EPISODES:
            if ep_a["ep"] == ep_b["ep"]:
                row[f"EP{ep_b['ep']}"] = 100.0
                continue
            shared_out_sec = 0.0
            for sa in ep_a["segments"]:
                dur_a = sa["out_frames"] / float(FPS)
                for sb in ep_b["segments"]:
                    if sa["kind"] != sb["kind"]:
                        continue
                    if sa["kind"] == "3d" and sa["clip"] == sb["clip"]:
                        shared_out_sec += min(dur_a, sb["out_frames"] / float(FPS))
                    elif sa["kind"] == "photo" and sa["photo"] == sb["photo"]:
                        shared_out_sec += min(dur_a, sb["out_frames"] / float(FPS))
                    elif sa["kind"] == "real" and sa["vid"] == sb["vid"]:
                        ov_start = max(sa["t0"], sb["t0"])
                        ov_end = min(sa["t1"], sb["t1"])
                        if ov_end > ov_start:
                            frac_a = (ov_end - ov_start) / max(1e-6, sa["t1"] - sa["t0"])
                            shared_out_sec += dur_a * frac_a
            pct = round(100.0 * shared_out_sec / 30.0, 2)
            row[f"EP{ep_b['ep']}"] = pct
            max_pct = max(max_pct, pct)
        matrix[f"EP{ep_a['ep']}"] = row

    assert max_pct < 15.0, f"Pairwise overlap {max_pct}% exceeds 15% limit!"
    report = {
        "max_pairwise_overlap_pct": max_pct,
        "limit_pct": 15.0,
        "passed": max_pct < 15.0,
        "pairwise_matrix_pct": matrix,
    }
    rep_path = OUT_DIR / "overlap_verification_report.json"
    with open(rep_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"Overlap check PASSED: max pairwise scene overlap = {max_pct:.2f}% (limit < 15%)")
    return report


def start_mp4_encoder(out_mp4: Path, wav_path: Path):
    return subprocess.Popen(
        [
            FFMPEG, "-y",
            "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
            "-i", "-",
            "-i", str(wav_path),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k",
            "-t", "30.00",
            "-movflags", "+faststart",
            str(out_mp4),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def render_all_5_episodes():
    t0_all = time.time()
    verify_pairwise_overlap()

    with open(AUDIT_JSON, "r", encoding="utf-8") as f:
        audit = json.load(f)
    vid_by_id = {v["id"]: v["name"] for v in audit["videos"]}

    spot_sheets = []

    for ep in EPISODES:
        t_ep = time.time()
        ep_num = ep["ep"]
        slug = ep["slug"]
        segs = ep["segments"]

        # 1. Build 30.00s natural workshop audio track
        wav_path = SCRATCH_DIR / f"_audio_ep{ep_num:02d}.wav"
        build_episode_audio_wav(segs, vid_by_id, wav_path)

        # 2. Decode clean RGB frames per segment (adding DISSOLVE_FRAMES pre-roll on segments right after a 3D clip)
        seg_frames = []
        for idx, seg in enumerate(segs):
            prev_is_3d = (idx > 0 and segs[idx - 1]["kind"] == "3d")
            extra = DISSOLVE_FRAMES if prev_is_3d else 0
            want = seg["out_frames"] + extra

            if seg["kind"] == "3d":
                frs = decode_3d_clip_frames(seg["clip"], want)
            elif seg["kind"] == "real":
                vpath = REAL_SRC_DIR / vid_by_id[seg["vid"]]
                # Slightly advance t0 back by up to 0.3s if available for smooth dissolve pre-roll
                t0_adj = max(0.0, seg["t0"] - (0.28 if extra > 0 else 0.0))
                frs = decode_real_video_frames(
                    vpath, t0_adj, seg["t1"], want,
                    zoom=seg["zoom"], fx=seg["fx"], fy=seg["fy"],
                )
            elif seg["kind"] == "photo":
                ppath = REAL_SRC_DIR / seg["photo"]
                frs = generate_photo_dolly_frames(
                    ppath, want,
                    z0=seg["z0"], z1=seg["z1"], fx=seg["fx"], fy=seg["fy"],
                )
            else:
                raise ValueError(f"Unknown segment kind: {seg['kind']}")
            seg_frames.append((frs, extra))

        # 3. Assemble exact 900-frame Clean & Minimalist-Captioned streams with smooth 3D -> Real optical match-cuts
        out_main = OUT_DIR / f"{slug}.mp4"
        out_clean = OUT_CLEAN_DIR / f"{slug}_Clean.mp4"

        enc_main = start_mp4_encoder(out_main, wav_path)
        enc_clean = start_mp4_encoder(out_clean, wav_path)

        emitted = 0
        ep_spots = []

        for idx, seg in enumerate(segs):
            frs, pre_extra = seg_frames[idx]
            core_frames = frs[pre_extra:]  # Exact seg["out_frames"] frames
            next_is_dissolve = (seg["kind"] == "3d" and idx + 1 < len(segs))
            next_preroll = seg_frames[idx + 1][0][:DISSOLVE_FRAMES] if next_is_dissolve else []

            nf = len(core_frames)
            for k in range(nf):
                im_clean = core_frames[k]

                # Smooth optical cross-dissolve across the last DISSOLVE_FRAMES of every 3D -> Real match-cut
                if next_is_dissolve and k >= nf - DISSOLVE_FRAMES:
                    d_i = k - (nf - DISSOLVE_FRAMES)
                    alpha = ease_in_out((d_i + 1) / float(DISSOLVE_FRAMES + 1))
                    im_clean = Image.blend(im_clean, next_preroll[d_i], alpha)

                # Subtle 8-frame fade-in from black at frame 0, and 10-frame fade-out at frame 899
                if emitted < 8:
                    a_in = ease_in_out((emitted + 1) / 8.0)
                    im_clean = Image.blend(Image.new("RGB", (WIDTH, HEIGHT), (11, 15, 23)), im_clean, a_in)
                elif emitted >= TOTAL_FRAMES - 10:
                    rem = TOTAL_FRAMES - 1 - emitted
                    a_out = ease_in_out(rem / 9.0)
                    im_clean = Image.blend(Image.new("RGB", (WIDTH, HEIGHT), (11, 15, 23)), im_clean, a_out)

                # Caption fade envelope
                cap_fade = 1.0
                if k < 5:
                    cap_fade = (k + 1) / 5.0
                elif k >= nf - 5:
                    cap_fade = (nf - k) / 5.0

                im_main = apply_caption(im_clean, ep_num, seg["kind"], seg["caption"], fade_alpha=cap_fade)

                b_clean = im_clean.tobytes()
                b_main = im_main.tobytes()
                enc_clean.stdin.write(b_clean)
                enc_main.stdin.write(b_main)

                if k == nf // 2:
                    ep_spots.append((f"S{idx+1}:{seg['kind']}", im_main.copy()))

                emitted += 1

        assert emitted == TOTAL_FRAMES, f"EP{ep_num} emitted {emitted} != {TOTAL_FRAMES}"
        enc_main.stdin.close()
        enc_clean.stdin.close()
        enc_main.wait()
        enc_clean.wait()
        spot_sheets.append((slug, ep_spots))
        print(f"[EP{ep_num:02d}/05] Encoded {out_main.name} + Clean ({emitted}f = 30.00s) in {time.time() - t_ep:.1f}s", flush=True)

    # Build comprehensive visual QA contact sheet across all 5 final videos
    max_cols = max(len(sp) for _, sp in spot_sheets)
    cw, ch = 180, 320
    sw = max_cols * cw + 20
    sh = len(spot_sheets) * (ch + 38) + 20
    qa = Image.new("RGB", (sw, sh), (12, 15, 22))
    draw = ImageDraw.Draw(qa)
    y = 10
    for slug, sp in spot_sheets:
        draw.rectangle([10, y, sw - 10, y + 28], fill=(28, 38, 54))
        draw.text((18, y + 7), f"FINAL QA: {slug}.mp4 ({len(sp)} scenes, 30.00s, 1080x1920)", fill=(235, 245, 255))
        y += 32
        for c, (lbl, im_s) in enumerate(sp):
            th = im_s.copy()
            th.thumbnail((cw - 4, ch - 20), Image.Resampling.LANCZOS)
            x = 10 + c * cw
            qa.paste(th, (x + 2, y))
            draw.text((x + 6, y + ch - 16), lbl, fill=(160, 230, 255))
        y += ch + 6
    qa_path = SCRATCH_DIR / "final_5videos_qa_sheet.jpg"
    qa.save(qa_path, quality=90)
    print(f"ALL 5 VIDEOS + 5 CLEAN VARIANTS DONE in {time.time() - t0_all:.1f}s -> {qa_path}", flush=True)


if __name__ == "__main__":
    render_all_5_episodes()
