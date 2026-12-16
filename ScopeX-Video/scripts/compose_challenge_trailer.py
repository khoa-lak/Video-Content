"""
Compose a punchy 26-second (780 frames @ 30fps, 1080x1920) Challenge Trailer
combining:
  1. Fast-paced 3D CAD Isometric build-up (from ScopeX_Series_Trailer_25s.mp4)
  2. Real 3D-printing footage (1797417313679_...mp4)
  3. Real prototype photos (8 JPGs with smooth Ken Burns zoom/pan)
  4. X-Ray 3-Axis CAD + Final Prototype Hero CTA

Theme: "Thử thách làm ScopeX - Kính hiển vi tự động trong vòng 1 tháng"
(No step-by-step technical descriptions.)

Usage:
  "C:\\Program Files\\FreeCAD 1.1\\bin\\python.exe" compose_challenge_trailer.py
"""
import os
import glob
import math
import time
import subprocess
from PIL import Image, ImageDraw, ImageFont, ImageOps

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPT_DIR)
OUT_DIR = os.path.join(PROJECT_DIR, "output", "ScopeX_10_Episodes")

CAD_TRAILER_MP4 = os.path.join(OUT_DIR, "ScopeX_Series_Trailer_25s.mp4")
OUT_MP4 = os.path.join(OUT_DIR, "ScopeX_Challenge_Trailer_26s.mp4")
FFMPEG_EXE = r"C:\Users\KhoaAnh\AppData\Local\Programs\Python\Python312\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe"

WIDTH = 1080
HEIGHT = 1920
FPS = 30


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


def draw_challenge_hud(img_rgb, badge_text, title_text, sub_text, accent_rgba, progress_val, solid_top_bg=False):
    base = img_rgb.convert("RGBA")
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    if solid_top_bg:
        # Cleanly mask out any prior CAD header card
        draw.rectangle([0, 0, WIDTH, 360], fill=(13, 19, 31, 255))

    card_x0, card_y0, card_x1, card_y1 = 56, 142, WIDTH - 56, 338
    draw.rounded_rectangle(
        [card_x0, card_y0, card_x1, card_y1],
        radius=20,
        fill=(13, 20, 34, 232),
        outline=(accent_rgba[0], accent_rgba[1], accent_rgba[2], 140),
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

    px0, px1 = card_x0 + 30, card_x1 - 30
    py0, py1 = card_y1 - 14, card_y1 - 8
    draw.rounded_rectangle([px0, py0, px1, py1], radius=3, fill=(30, 44, 66, 200))
    pw = int((px1 - px0) * max(0.03, min(1.0, progress_val)))
    draw.rounded_rectangle([px0, py0, px0 + pw, py1], radius=3, fill=accent_rgba)

    return Image.alpha_composite(base, overlay).convert("RGB")


def decode_video_frames(mp4_path):
    cmd = [
        FFMPEG_EXE, "-i", mp4_path,
        "-vf", f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT}",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    raw = proc.stdout.read()
    proc.wait()
    frame_bytes = WIDTH * HEIGHT * 3
    n = len(raw) // frame_bytes
    return [Image.frombytes("RGB", (WIDTH, HEIGHT), raw[i * frame_bytes:(i + 1) * frame_bytes]) for i in range(n)]


def render_ken_burns(img_pil, t, zoom_start=1.02, zoom_end=1.12, pan_x=0.0, pan_y=0.0):
    img = ImageOps.exif_transpose(img_pil).convert("RGB")
    iw, ih = img.size
    # Fit aspect ratio 1080x1920
    target_ar = WIDTH / float(HEIGHT)
    cur_ar = iw / float(ih)
    if cur_ar > target_ar:
        crop_h = ih
        crop_w = int(ih * target_ar)
    else:
        crop_w = iw
        crop_h = int(iw / target_ar)

    z = zoom_start + (zoom_end - zoom_start) * t
    zw = crop_w / z
    zh = crop_h / z
    cx = iw * 0.5 + pan_x * (iw - zw) * 0.35 * (t - 0.5)
    cy = ih * 0.5 + pan_y * (ih - zh) * 0.35 * (t - 0.5)
    x0 = max(0.0, min(iw - zw, cx - zw * 0.5))
    y0 = max(0.0, min(ih - zh, cy - zh * 0.5))
    return img.crop((x0, y0, x0 + zw, y0 + zh)).resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)


def main():
    t0 = time.time()
    print("Loading CAD trailer & 3D print video frames...", flush=True)
    cad_frames = decode_video_frames(CAD_TRAILER_MP4)
    print(f"  CAD frames: {len(cad_frames)}", flush=True)

    print_mp4s = sorted(glob.glob(os.path.join(PROJECT_DIR, "1797*.mp4")))
    if not print_mp4s:
        raise FileNotFoundError("3D printing MP4 not found in project root!")
    print_frames = decode_video_frames(print_mp4s[0])
    print(f"  3D Print frames: {len(print_frames)}", flush=True)

    # Order the 8 real photos in a logical build progression
    all_jpgs = glob.glob(os.path.join(PROJECT_DIR, "1797*.jpg"))
    order_prefixes = [
        "1797417313577",  # Early frame + rails
        "1797417313657",  # Leadscrew + LED/Iris close-up
        "1797417313669",  # Z-axis belt drive
        "1797417313646",  # Coupling & linear axis
        "1797417313603",  # Z column + turret head
        "1797417313620",  # Wiring + electronics
        "1797417313634",  # Sample stage + sensor
        "1797417313683",  # Full prototype
    ]
    ordered_photos = []
    for pref in order_prefixes:
        match = [p for p in all_jpgs if os.path.basename(p).startswith(pref)]
        if match:
            ordered_photos.append(Image.open(match[0]))
    print(f"  Loaded {len(ordered_photos)} real prototype photos.", flush=True)

    out_frames = []

    # ===== ACT 1 (0..150 = 5.0s): CAD 3D BUILD-UP HOOK =====
    for i in range(150):
        src_idx = min(len(cad_frames) - 1, int((i / 149.0) * 475))
        fr = draw_challenge_hud(
            cad_frames[src_idx],
            "THỬ THÁCH 30 NGÀY",
            "Làm Kính Hiển Vi Tự Động ScopeX",
            "Từ bản vẽ 3D trên máy tính ra đời thực trong 1 tháng",
            (0, 224, 255, 255),
            (i + 1) / 780.0,
            solid_top_bg=True,
        )
        out_frames.append(fr)

    # ===== ACT 2 (150..270 = 4.0s): 3D PRINTING IN ACTION =====
    for i in range(120):
        src_idx = min(len(print_frames) - 1, int((i / 119.0) * (len(print_frames) - 1)))
        fr = draw_challenge_hud(
            print_frames[src_idx],
            "THỬ THÁCH 30 NGÀY",
            "Hiện Thực Hóa Bản Vẽ 3D",
            "In 3D & gia công từng cụm chi tiết máy ScopeX",
            (251, 146, 60, 255),
            (150 + i + 1) / 780.0,
            solid_top_bg=False,
        )
        out_frames.append(fr)

    # ===== ACT 3 (270..615 = 11.5s): REAL PROTOTYPE MONTAGE (8 PHOTOS) =====
    n_ph = len(ordered_photos)
    total_ph_frames = 345
    per_ph = total_ph_frames // n_ph
    for p_idx, p_img in enumerate(ordered_photos):
        cnt = (total_ph_frames - p_idx * per_ph) if p_idx == n_ph - 1 else per_ph
        pan_dir = 1.0 if (p_idx % 2 == 0) else -1.0
        for j in range(cnt):
            t_p = j / float(max(1, cnt - 1))
            kb = render_ken_burns(p_img, t_p, zoom_start=1.03, zoom_end=1.13, pan_x=pan_dir * 0.5, pan_y=-0.3)
            global_i = 270 + p_idx * per_ph + j
            fr = draw_challenge_hud(
                kb,
                "THỬ THÁCH 30 NGÀY",
                "Lắp Ráp Nguyên Mẫu Thực Tế",
                "Kết hợp cơ khí chính xác, quang học & điều khiển tự động",
                (56, 189, 248, 255),
                (global_i + 1) / 780.0,
                solid_top_bg=False,
            )
            out_frames.append(fr)

    # ===== ACT 4A (615..700 = 2.8s): X-RAY 3-AXIS CAD FLASH =====
    for i in range(85):
        src_idx = min(len(cad_frames) - 1, 485 + int((i / 84.0) * 155))
        fr = draw_challenge_hud(
            cad_frames[src_idx],
            "SCOPEX · SERIES 10 TẬP",
            "Hành Trình Chế Tạo Trong 1 Tháng",
            "Khám phá toàn bộ quá trình từ ý tưởng đến thành phẩm",
            (0, 224, 255, 255),
            (615 + i + 1) / 780.0,
            solid_top_bg=True,
        )
        out_frames.append(fr)

    # ===== ACT 4B (700..780 = 2.7s): FINAL PROTOTYPE HERO & CTA =====
    hero_photo = ordered_photos[-1]
    for i in range(80):
        t_h = i / 79.0
        kb = render_ken_burns(hero_photo, t_h, zoom_start=1.02, zoom_end=1.10, pan_x=0.0, pan_y=0.0)
        fr = draw_challenge_hud(
            kb,
            "SERIES 10 TẬP · SẮP LÊN SÓNG",
            "ScopeX — Thử Thách 1 Tháng",
            "Theo dõi trọn bộ 10 tập chế tạo kính hiển vi tự động",
            (52, 211, 153, 255),
            1.0,
            solid_top_bg=False,
        )
        out_frames.append(fr)

    print(f"Encoding {len(out_frames)} frames to {OUT_MP4}...", flush=True)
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
            OUT_MP4,
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    for fr in out_frames:
        ffmpeg_proc.stdin.write(fr.tobytes())
    ffmpeg_proc.stdin.close()
    stderr_bytes = ffmpeg_proc.stderr.read()
    ret = ffmpeg_proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed: {stderr_bytes.decode('utf-8', 'ignore')[-600:]}")
    sz_mb = os.path.getsize(OUT_MP4) / (1024 * 1024)
    print(f"[CHALLENGE TRAILER DONE] {OUT_MP4} ({sz_mb:.2f} MB) in {time.time() - t0:.1f}s!", flush=True)


if __name__ == "__main__":
    main()
