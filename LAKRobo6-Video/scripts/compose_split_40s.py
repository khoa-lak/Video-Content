"""
Compose clean 50/50 split-screen 40.0s (1200 frames @ 30fps) synchronized
Real-World + LAKRobo6 Studio App videos with ZERO text/notes/overlays:
  - Synchronization: t_app = t_real + 3.35s (hardware-verified across all 6 waypoints)
  - 0.00s - 2.40s (72 fr @ 1.00x): App click "▶ Chạy Thực Tế" (t_app 0.95s -> 3.35s)
                                   while real robot rests at Home (t_real = 0.00s).
  - 2.40s - 38.60s (1086 fr @ 1.57x): Continuous lockstep run (t_real 0.00s -> 56.85s).
  - 38.60s - 40.00s (42 fr @ 1.00x): Settled at Home (61/61 [RX] OK).

Outputs (NO notes, NO headers, NO badges, NO highlight boxes):
  1. output/TikTok_9x16/LAKRobo6_Split_AppVaThucTe_9x16_40s.mp4  (1080x1920, Real Top / App Bottom)
  2. output/LAKRobo6_Split_AppVaThucTe_16x9_40s.mp4              (1920x1080, Real Left / App Right)
"""
import os
import shutil
import glob
import time
import subprocess
from PIL import Image, ImageDraw, ImageFilter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJ_DIR = os.path.dirname(SCRIPT_DIR)
OUT_DIR = os.path.join(PROJ_DIR, "output")
TIKTOK_DIR = os.path.join(OUT_DIR, "TikTok_9x16")

REAL_MP4 = os.path.join(PROJ_DIR, "2aOboRLWavkz5CkoK8YEi4hePZxhF8YWQ1bZo2qW.mp4")
APP_MP4 = os.path.join(PROJ_DIR, "Recording 2026-12-23 175943.mp4")

FPS = 30
TOTAL_FRAMES = 1200  # 40.00s @ 30fps
SYNC_OFFSET = 3.35   # t_app = t_real + 3.35s
F_INTRO_END = 72     # 0.00s .. 2.40s
F_RUN_END = 1158     # 2.40s .. 38.60s
REAL_RUN_END = 56.85

APP_BG = (11, 16, 23)     # Seamless match to LAKRobo6 Studio dark 3D canvas
DIV_COLOR = (38, 52, 72)  # Clean subtle 4px hairline divider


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


def map_timeline(f_idx):
    if f_idx < F_INTRO_END:
        u = f_idx / float(F_INTRO_END)
        t_app = 0.95 + u * (SYNC_OFFSET - 0.95)
        t_real = 0.00
    elif f_idx < F_RUN_END:
        u = (f_idx - F_INTRO_END) / float(F_RUN_END - F_INTRO_END)
        t_real = u * REAL_RUN_END
        t_app = t_real + SYNC_OFFSET
    else:
        dt = (f_idx - F_RUN_END) / float(FPS)
        t_real = min(57.55, REAL_RUN_END + dt * 0.5)
        t_app = REAL_RUN_END + SYNC_OFFSET + dt
    return t_real, t_app


def build_synced_audio_wav(out_wav):
    speed_factor = REAL_RUN_END / ((F_RUN_END - F_INTRO_END) / float(FPS))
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
    res = subprocess.run(
        [FFMPEG_EXE, "-y", "-i", REAL_MP4, "-filter_complex", filter_complex, "-map", "[aout]", "-c:a", "pcm_s16le", out_wav],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if res.returncode != 0:
        raise RuntimeError(f"Audio build failed: {res.stderr[-500:]}")


class SequentialVideoStream:
    def __init__(self, mp4_path, w, h, fps=30, extra_vf=""):
        self.w = w
        self.h = h
        self.fps = fps
        self.frame_bytes = w * h * 3
        vf_parts = [f"fps={fps}"]
        if extra_vf:
            vf_parts.append(extra_vf)
        vf_parts.append(f"scale={w}:{h}:flags=lanczos")
        self.proc = subprocess.Popen(
            [FFMPEG_EXE, "-loglevel", "error", "-i", mp4_path, "-vf", ",".join(vf_parts), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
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


def fit_real_with_blurred_bg(real_720, out_w, out_h):
    """Fit full unclipped 720x1280 robot video inside (out_w, out_h) over a darkened blurred fill."""
    rw, rh = real_720.size
    # Blurred dimmed fill covering out_w x out_h
    bg_scale = max(out_w / float(rw), out_h / float(rh))
    bw, bh = int(round(rw * bg_scale)), int(round(rh * bg_scale))
    bg = real_720.resize((bw, bh), Image.Resampling.BILINEAR)
    bx0, by0 = (bw - out_w) // 2, (bh - out_h) // 2
    bg = bg.crop((bx0, by0, bx0 + out_w, by0 + out_h))
    # Downscale before Gaussian blur for crisp, fast cinematic bokeh
    bg = bg.resize((out_w // 4, out_h // 4), Image.Resampling.BILINEAR)
    bg = bg.filter(ImageFilter.GaussianBlur(radius=9))
    bg = bg.point(lambda p: int(p * 0.42))
    bg = bg.resize((out_w, out_h), Image.Resampling.BILINEAR)

    # Full unclipped sharp foreground fitted to height
    fg_h = out_h
    fg_w = int(round(rw * (fg_h / float(rh))))
    fg = real_720.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
    bg.paste(fg, ((out_w - fg_w) // 2, 0))
    return bg


def fit_app_panel(app_1912, out_w, out_h, is_intro):
    """Fit LAKRobo6 Studio cleanly into (out_w, out_h) with zero clipped toolbar clutter."""
    if is_intro:
        # Show 3D twin + right OLP panel so user sees clicking "▶ Chạy Thực Tế" (no added box/notes)
        sub = app_1912.crop((520, 128, 1906, 976))
    else:
        # Clean 3D viewport + complete green/blue trajectory (below top toolbar, above footer)
        sub = app_1912.crop((470, 200, 1410, 936))

    sw, sh = sub.size
    scale = min(out_w / float(sw), out_h / float(sh))
    nw, nh = int(round(sw * scale)), int(round(sh * scale))
    fg = sub.resize((nw, nh), Image.Resampling.LANCZOS)
    panel = Image.new("RGB", (out_w, out_h), APP_BG)
    panel.paste(fg, ((out_w - nw) // 2, (out_h - nh) // 2))
    return panel


def spawn_encoder(target_mp4, w, h, wav_path):
    return subprocess.Popen(
        [
            FFMPEG_EXE, "-y", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
            "-i", wav_path,
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k",
            "-shortest", "-movflags", "+faststart",
            target_mp4,
        ],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def main():
    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(TIKTOK_DIR, exist_ok=True)

    wav_path = os.path.join(OUT_DIR, "_split_40s_audio.wav")
    build_synced_audio_wav(wav_path)

    out_9x16 = os.path.join(TIKTOK_DIR, "LAKRobo6_Split_AppVaThucTe_9x16_40s.mp4")
    out_16x9 = os.path.join(OUT_DIR, "LAKRobo6_Split_AppVaThucTe_16x9_40s.mp4")

    real_stream = SequentialVideoStream(REAL_MP4, 720, 1280, fps=30, extra_vf="eq=contrast=1.04:saturation=1.06")
    app_stream = SequentialVideoStream(APP_MP4, 1912, 1024, fps=30)

    enc_9 = spawn_encoder(out_9x16, 1080, 1920, wav_path)
    enc_16 = spawn_encoder(out_16x9, 1920, 1080, wav_path)

    print(f"Rendering {TOTAL_FRAMES} clean 50/50 split frames (9:16 & 16:9)...", flush=True)
    try:
        for f_idx in range(TOTAL_FRAMES):
            tr, ta = map_timeline(f_idx)
            is_intro = f_idx < F_INTRO_END
            im_r = real_stream.get_frame(tr)
            im_a = app_stream.get_frame(ta)

            # 1) 9:16 Vertical 50/50 Split: Real Top (1080x960) | App Bottom (1080x960)
            c9 = Image.new("RGB", (1080, 1920), APP_BG)
            top_r = fit_real_with_blurred_bg(im_r, 1080, 960)
            bot_a = fit_app_panel(im_a, 1080, 960, is_intro)
            c9.paste(top_r, (0, 0))
            c9.paste(bot_a, (0, 960))
            ImageDraw.Draw(c9).line([(0, 960), (1080, 960)], fill=DIV_COLOR, width=4)
            enc_9.stdin.write(c9.tobytes())

            # 2) 16:9 Horizontal 50/50 Split: Real Left (960x1080) | App Right (960x1080)
            c16 = Image.new("RGB", (1920, 1080), APP_BG)
            left_r = fit_real_with_blurred_bg(im_r, 960, 1080)
            right_a = fit_app_panel(im_a, 960, 1080, is_intro)
            c16.paste(left_r, (0, 0))
            c16.paste(right_a, (960, 0))
            ImageDraw.Draw(c16).line([(960, 0), (960, 1080)], fill=DIV_COLOR, width=4)
            enc_16.stdin.write(c16.tobytes())

            if (f_idx + 1) % 300 == 0 or f_idx == TOTAL_FRAMES - 1:
                print(f"  [{f_idx+1:04d}/{TOTAL_FRAMES}] out={(f_idx+1)/FPS:4.1f}s | REAL={tr:5.2f}s <-> APP={ta:5.2f}s ({time.time()-t0:.1f}s)", flush=True)
    finally:
        real_stream.close()
        app_stream.close()

    for enc in (enc_9, enc_16):
        enc.stdin.close()
    for name, enc in (("9x16", enc_9), ("16x9", enc_16)):
        rc = enc.wait()
        if rc != 0:
            raise RuntimeError(f"Encoder {name} failed with code {rc}")
    if os.path.exists(wav_path):
        os.remove(wav_path)

    for p in (out_9x16, out_16x9):
        print(f"  [DONE] {p} ({os.path.getsize(p)/(1024*1024):.2f} MB)", flush=True)
    print(f"FINISHED in {time.time() - t0:.1f}s!", flush=True)


if __name__ == "__main__":
    main()
