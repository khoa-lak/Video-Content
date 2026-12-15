"""
Post-process the 600 clean FreeCAD 3D frames into two 20s TikTok 9:16 (1080x1920, 30fps) MP4 videos:
  1. ScopeX_TikTok_20s_Clean3D.mp4  - Pure 3D CAD viewport (no text overlays)
  2. ScopeX_TikTok_20s_Draft.mp4    - With sleek minimal technical CAD HUD (Part title, symbolic CAD command stepper, progress bar)
"""
import os
import json
import subprocess
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

RAW_FRAMES_DIR = r"C:\Users\kemch\.gemini\antigravity\brain\cd829967-d905-4a20-b76c-f8d71c008cc3\scratch\frames_raw"
HUD_FRAMES_DIR = r"C:\Users\kemch\.gemini\antigravity\brain\cd829967-d905-4a20-b76c-f8d71c008cc3\scratch\frames_hud"
TIMELINE_JSON = r"C:\Users\kemch\.gemini\antigravity\brain\cd829967-d905-4a20-b76c-f8d71c008cc3\scratch\timeline_meta.json"
OUT_DIR = r"d:\GITHUB\Video-Content\ScopeX-Video\output"

FPS = 30
WIDTH = 1080
HEIGHT = 1920


def load_font(size, bold=False):
    candidates = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\calibrib.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\calibri.ttf"]
    )
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def load_mono_font(size):
    for path in [r"C:\Windows\Fonts\consolab.ttf", r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\segoeuib.ttf"]:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def encode_mp4(frames_dir, out_mp4):
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    pattern = os.path.join(frames_dir, "frame_%04d.png")
    cmd = [
        ffmpeg_exe,
        "-y",
        "-framerate", str(FPS),
        "-i", pattern,
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        out_mp4,
    ]
    subprocess.run(cmd, check=True)


def main():
    os.makedirs(HUD_FRAMES_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)

    with open(TIMELINE_JSON, "r", encoding="utf-8") as f:
        timeline = json.load(f)

    f_badge = load_mono_font(24)
    f_title = load_font(46, bold=True)
    f_sub = load_font(30, bold=False)
    f_cmd = load_mono_font(28)
    f_step_pill = load_mono_font(21)

    step_labels = ["SKETCH", "EXTRUDE", "POCKET", "PART"]
    total = len(timeline)

    clean_mp4 = os.path.join(OUT_DIR, "ScopeX_TikTok_20s_Clean3D.mp4")
    draft_mp4 = os.path.join(OUT_DIR, "ScopeX_TikTok_20s_Draft.mp4")

    print("Encoding Clean 3D MP4...", flush=True)
    encode_mp4(RAW_FRAMES_DIR, clean_mp4)

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    proc = subprocess.Popen(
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
            draft_mp4,
        ],
        stdin=subprocess.PIPE,
    )

    sample_indices = {5, 18, 30, 44, 380, 465, 565}
    print(f"Composing & streaming HUD overlays for {total} frames...", flush=True)
    for meta in timeline:
        idx = meta["frame"]
        raw_path = os.path.join(RAW_FRAMES_DIR, f"frame_{idx:04d}.png")
        img = Image.open(raw_path).convert("RGBA")
        overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        phase = meta["phase"]
        if phase == "MODELING":
            accent = (0, 224, 255, 255)
        elif phase == "ASSEMBLY":
            accent = (56, 189, 248, 255)
        else:
            accent = (52, 211, 153, 255)

        card_x0, card_y0, card_x1, card_y1 = 64, 155, WIDTH - 64, 345
        draw.rounded_rectangle(
            [card_x0, card_y0, card_x1, card_y1],
            radius=20,
            fill=(14, 22, 36, 205),
            outline=(accent[0], accent[1], accent[2], 110),
            width=2,
        )
        draw.rounded_rectangle([card_x0, card_y0 + 18, card_x0 + 8, card_y1 - 18], radius=4, fill=accent)

        draw.text((card_x0 + 32, card_y0 + 20), meta["step_badge"], font=f_badge, fill=accent)
        draw.text((card_x0 + 32, card_y0 + 56), meta["title"], font=f_title, fill=(245, 248, 255, 255))
        draw.text((card_x0 + 32, card_y0 + 122), meta["subtitle"], font=f_sub, fill=(168, 184, 208, 255))

        bot_x0, bot_y0, bot_x1, bot_y1 = 64, 1480, WIDTH - 64, 1638
        draw.rounded_rectangle(
            [bot_x0, bot_y0, bot_x1, bot_y1],
            radius=18,
            fill=(14, 22, 36, 205),
            outline=(60, 82, 115, 120),
            width=2,
        )
        draw.text((bot_x0 + 28, bot_y0 + 20), f"> {meta['cmd']}", font=f_cmd, fill=(235, 245, 255, 255))

        if phase == "MODELING":
            cmd_idx = meta["cmd_idx"]
            pill_w = 205
            gap = 18
            start_x = bot_x0 + 28
            py0, py1 = bot_y0 + 82, bot_y0 + 132
            for s_i, s_name in enumerate(step_labels):
                px0 = start_x + s_i * (pill_w + gap)
                px1 = px0 + pill_w
                if s_i == cmd_idx:
                    p_fill = (accent[0], accent[1], accent[2], 230)
                    t_fill = (10, 16, 26, 255)
                elif s_i < cmd_idx:
                    p_fill = (28, 64, 92, 210)
                    t_fill = (140, 220, 245, 255)
                else:
                    p_fill = (24, 34, 52, 180)
                    t_fill = (110, 128, 154, 220)
                draw.rounded_rectangle([px0, py0, px1, py1], radius=10, fill=p_fill)
                bbox = draw.textbbox((0, 0), s_name, font=f_step_pill)
                tw = bbox[2] - bbox[0]
                th = bbox[3] - bbox[1]
                draw.text((px0 + (pill_w - tw) / 2, py0 + (50 - th) / 2 - 2), s_name, font=f_step_pill, fill=t_fill)
        else:
            bar_x0, bar_y0, bar_x1, bar_y1 = bot_x0 + 28, bot_y0 + 94, bot_x1 - 28, bot_y0 + 118
            draw.rounded_rectangle([bar_x0, bar_y0, bar_x1, bar_y1], radius=12, fill=(28, 38, 58, 220))
            if phase == "ASSEMBLY":
                prog = min(1.0, max(0.05, (idx - 312) / float(539 - 312)))
            else:
                prog = 1.0
            fill_w = int((bar_x1 - bar_x0) * prog)
            draw.rounded_rectangle([bar_x0, bar_y0, bar_x0 + max(24, fill_w), bar_y1], radius=12, fill=accent)

        if idx in (311, 312, 313):
            alpha = 70 if idx == 312 else 35
            draw.rectangle([0, 0, WIDTH, HEIGHT], fill=(180, 230, 255, alpha))

        out_img = Image.alpha_composite(img, overlay).convert("RGB")
        proc.stdin.write(out_img.tobytes())
        if idx in sample_indices:
            out_img.save(os.path.join(HUD_FRAMES_DIR, f"sample_{idx:04d}.png"))

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg exited with code {ret}")

    print("DONE!")
    print(" ->", draft_mp4, os.path.getsize(draft_mp4), "bytes")
    print(" ->", clean_mp4, os.path.getsize(clean_mp4), "bytes")


if __name__ == "__main__":
    main()
