"""
Compose clean 50/50 split-screen 40.0s (1200 frames @ 30fps) synchronized videos
from LAKRobo6-Video/thuc_te.mp4 and LAKRobo6-Video/screen.mp4 (ZERO notes/text/overlays):

  - Piecewise 9-Point Hardware Keyframe Synchronization (locks every gripper snap open/close,
    J6 wrist roll, and 6-DOF trajectory waypoint to 0.00s error):
      (0.00s, 1.50s)   -> Start at Home (gripper closed)
      (2.75s, 3.25s)   -> Gripper snaps OPEN at Home
      (11.20s, 12.25s) -> J6 roll completes & arm pitches down-right
      (26.50s, 27.65s) -> Front-right vertical waypoint
      (38.85s, 39.85s) -> Gripper snaps CLOSED on left
      (43.25s, 44.25s) -> Wrist tilts 45 deg & J6 roll on left
      (64.60s, 65.70s) -> Gripper snaps OPEN on left
      (72.30s, 73.35s) -> Front sweep directly facing camera
      (78.40s, 80.00s) -> Arrives & settles at Home (cuts out camera dip after 79.5s)

Outputs (NO notes, NO headers, NO badges):
  1. output/TikTok_9x16/LAKRobo6_Split_ScreenVaThucTe_9x16_40s.mp4 (1080x1920, Real Top / Screen Bottom)
  2. output/LAKRobo6_Split_ScreenVaThucTe_16x9_40s.mp4             (1920x1080, Real Left / Screen Right)

Usage:
  python LAKRobo6-Video\scripts\compose_split_screen_thucte_40s.py [--preview]
"""
import os
import math
import shutil
import glob
import time
import argparse
import subprocess
from PIL import Image, ImageDraw, ImageFilter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJ_DIR = os.path.dirname(SCRIPT_DIR)
OUT_DIR = os.path.join(PROJ_DIR, "output")
TIKTOK_DIR = os.path.join(OUT_DIR, "TikTok_9x16")
PREVIEW_DIR = os.path.join(OUT_DIR, "_preview")

REAL_MP4 = os.path.join(PROJ_DIR, "thuc_te.mp4")
SCR_MP4 = os.path.join(PROJ_DIR, "screen.mp4")

FPS = 30
TOTAL_FRAMES = 1200  # 40.00s @ 30fps
F_INTRO_END = 18     # 0.00s .. 0.60s clean synchronized start pose at Home (gripper closed)
F_RUN_END = 1164     # 0.60s .. 38.80s (38.20s -> t_real: 0.00s -> 78.40s @ 2.0524x)
REAL_RUN_END = 78.40

APP_BG = (11, 16, 23)
DIV_COLOR = (38, 52, 72)

# Verified piecewise-linear sync anchors: (t_real, t_screen)
SYNC_ANCHORS = [
    (0.00,  1.50),
    (2.75,  3.25),
    (11.20, 12.25),
    (26.50, 27.65),
    (38.85, 39.85),
    (43.25, 44.25),
    (64.60, 65.70),
    (72.30, 73.35),
    (78.40, 80.00),
]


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


def sync_real_to_screen(t_real):
    if t_real <= SYNC_ANCHORS[0][0]:
        return SYNC_ANCHORS[0][1]
    for i in range(len(SYNC_ANCHORS) - 1):
        r0, s0 = SYNC_ANCHORS[i]
        r1, s1 = SYNC_ANCHORS[i + 1]
        if t_real <= r1:
            u = (t_real - r0) / max(1e-6, (r1 - r0))
            return s0 + u * (s1 - s0)
    r_last, s_last = SYNC_ANCHORS[-1]
    return s_last + (t_real - r_last)


def map_timeline(f_idx):
    if f_idx < F_INTRO_END:
        u = f_idx / float(F_INTRO_END)
        t_scr = 1.44 + u * 0.06  # Steady closed-gripper Home pose right as run triggers
        t_real = 0.00
    elif f_idx < F_RUN_END:
        u = (f_idx - F_INTRO_END) / float(F_RUN_END - F_INTRO_END)
        t_real = u * REAL_RUN_END
        t_scr = sync_real_to_screen(t_real)
    else:
        dt = (f_idx - F_RUN_END) / float(FPS)  # 0.00s .. 1.20s
        t_real = min(79.10, REAL_RUN_END + dt * 0.55)  # stops cleanly before camera dip at 79.6s!
        t_scr = 80.00 + dt
    return t_real, t_scr


def build_synced_audio_wav(out_wav):
    """
    Build natural pitch-preserved robot stepper/gripper audio matching the 40.0s timeline:
      - 0.00s..0.60s : quiet room tone from 78.4s..79.0s
      - 0.60s..38.80s: real clip 0.00s..78.40s compressed to 38.20s (2.05236x = two chained sqrt atempo stages!)
      - 38.80s..40.00s: settle room tone 78.4s..79.2s padded to 1.20s
    """
    intro_dur = F_INTRO_END / float(FPS)                  # 0.60s
    run_out_dur = (F_RUN_END - F_INTRO_END) / float(FPS)  # 38.20s
    speed_total = REAL_RUN_END / run_out_dur              # 2.052356x
    s_half = math.sqrt(speed_total)                       # ~1.43260

    filter_complex = (
        f"[0:a]atrim=78.40:79.15,asetpts=PTS-STARTPTS,"
        f"atrim=0:{intro_dur:.3f},asetpts=PTS-STARTPTS,highpass=f=90,volume=0.8[a0];"
        f"[0:a]atrim=0.00:{REAL_RUN_END:.3f},asetpts=PTS-STARTPTS,"
        f"highpass=f=90,atempo={s_half:.5f},atempo={s_half:.5f},volume=1.55,"
        f"apad=whole_dur={run_out_dur:.3f},atrim=0:{run_out_dur:.3f},asetpts=PTS-STARTPTS[a1];"
        f"[0:a]atrim=78.40:79.15,asetpts=PTS-STARTPTS,aloop=loop=2:size=44100,"
        f"highpass=f=90,volume=0.95,atrim=0:1.20,asetpts=PTS-STARTPTS[a2];"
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


def grab_single_frame(mp4_path, t_sec, w, h, extra_vf=""):
    vf_parts = []
    if extra_vf:
        vf_parts.append(extra_vf)
    vf_parts.append(f"scale={w}:{h}:flags=lanczos")
    p = subprocess.Popen(
        [FFMPEG_EXE, "-loglevel", "error", "-ss", f"{t_sec:.3f}", "-i", mp4_path, "-vf", ",".join(vf_parts), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    raw = p.stdout.read(w * h * 3)
    p.wait()
    return Image.frombytes("RGB", (w, h), raw)


def fit_real_with_blurred_bg(real_720, out_w, out_h):
    """
    Trim top 44px empty wall & bottom 156px (removes cameraman knee/finger at bottom edge!)
    leaving clean 720x1080 robot+table region, then fit unclipped over darkened blurred fill.
    """
    clean_r = real_720.crop((0, 44, 720, 1124))  # 720x1080
    rw, rh = clean_r.size

    bg_scale = max(out_w / float(rw), out_h / float(rh))
    bw, bh = int(round(rw * bg_scale)), int(round(rh * bg_scale))
    bg = clean_r.resize((bw, bh), Image.Resampling.BILINEAR)
    bx0, by0 = (bw - out_w) // 2, (bh - out_h) // 2
    bg = bg.crop((bx0, by0, bx0 + out_w, by0 + out_h))
    bg = bg.resize((out_w // 4, out_h // 4), Image.Resampling.BILINEAR)
    bg = bg.filter(ImageFilter.GaussianBlur(radius=9))
    bg = bg.point(lambda p: int(p * 0.42))
    bg = bg.resize((out_w, out_h), Image.Resampling.BILINEAR)

    fg_h = out_h
    fg_w = int(round(rw * (fg_h / float(rh))))
    fg = clean_r.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
    bg.paste(fg, ((out_w - fg_w) // 2, 0))
    return bg


def fit_screen_panel(scr_1908, out_w, out_h, is_intro=False):
    """
    Consistent, spotless 3D Digital Twin + Green 2-Finger Gripper + Full Trajectory framing
    from 0.0s to 40.0s (x=220..1240, y=195..950 -> zero toolbar, zero tooltip, zero red warning box,
    and full clearance below the green gripper tip at lowest downward extension!).
    """
    sub = scr_1908.crop((220, 195, 1240, 950))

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
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true", help="Render 6-landmark preview strips first")
    args = parser.parse_args()

    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(TIKTOK_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)

    if args.preview:
        # Check: Intro click, Gripper Open @ Home, Peak High Reach (t_real~31s), Left Gripper Close (t_real~39s), Left Gripper Open (t_real~65s), Front Sweep (t_real~72.3s)
        sample_frames = [30, 98, 495, 608, 970, 1078]
        strip_9 = Image.new("RGB", (len(sample_frames) * 360, 640))
        strip_16 = Image.new("RGB", (3 * 640, 2 * 360))
        for k, f_idx in enumerate(sample_frames):
            tr, ts = map_timeline(f_idx)
            is_intro = f_idx < F_INTRO_END
            im_r = grab_single_frame(REAL_MP4, tr, 720, 1280, extra_vf="eq=contrast=1.04:saturation=1.06")
            im_s = grab_single_frame(SCR_MP4, ts, 1908, 1020)

            c9 = Image.new("RGB", (1080, 1920), APP_BG)
            c9.paste(fit_real_with_blurred_bg(im_r, 1080, 960), (0, 0))
            c9.paste(fit_screen_panel(im_s, 1080, 960, is_intro), (0, 960))
            ImageDraw.Draw(c9).line([(0, 960), (1080, 960)], fill=DIV_COLOR, width=4)
            strip_9.paste(c9.resize((360, 640), Image.Resampling.LANCZOS), (k * 360, 0))

            c16 = Image.new("RGB", (1920, 1080), APP_BG)
            c16.paste(fit_real_with_blurred_bg(im_r, 960, 1080), (0, 0))
            c16.paste(fit_screen_panel(im_s, 960, 1080, is_intro), (960, 0))
            ImageDraw.Draw(c16).line([(960, 0), (960, 1080)], fill=DIV_COLOR, width=4)
            strip_16.paste(c16.resize((640, 360), Image.Resampling.LANCZOS), ((k % 3) * 640, (k // 3) * 360))

        p9 = os.path.join(PREVIEW_DIR, "split_screen_thucte_9x16_preview.jpg")
        p16 = os.path.join(PREVIEW_DIR, "split_screen_thucte_16x9_preview.jpg")
        strip_9.save(p9, quality=90)
        strip_16.save(p16, quality=90)
        print("Saved previews:\n ", p9, "\n ", p16, flush=True)
        return

    wav_path = os.path.join(OUT_DIR, "_split_screen_thucte_40s.wav")
    build_synced_audio_wav(wav_path)

    out_9x16 = os.path.join(TIKTOK_DIR, "LAKRobo6_Split_ScreenVaThucTe_9x16_40s.mp4")
    out_16x9 = os.path.join(OUT_DIR, "LAKRobo6_Split_ScreenVaThucTe_16x9_40s.mp4")

    real_stream = SequentialVideoStream(REAL_MP4, 720, 1280, fps=30, extra_vf="eq=contrast=1.04:saturation=1.06")
    scr_stream = SequentialVideoStream(SCR_MP4, 1908, 1020, fps=30)

    enc_9 = spawn_encoder(out_9x16, 1080, 1920, wav_path)
    enc_16 = spawn_encoder(out_16x9, 1920, 1080, wav_path)

    print(f"Rendering {TOTAL_FRAMES} clean 50/50 split frames (9:16 & 16:9)...", flush=True)
    try:
        for f_idx in range(TOTAL_FRAMES):
            tr, ts = map_timeline(f_idx)
            is_intro = f_idx < F_INTRO_END
            im_r = real_stream.get_frame(tr)
            im_s = scr_stream.get_frame(ts)

            c9 = Image.new("RGB", (1080, 1920), APP_BG)
            c9.paste(fit_real_with_blurred_bg(im_r, 1080, 960), (0, 0))
            c9.paste(fit_screen_panel(im_s, 1080, 960, is_intro), (0, 960))
            ImageDraw.Draw(c9).line([(0, 960), (1080, 960)], fill=DIV_COLOR, width=4)
            enc_9.stdin.write(c9.tobytes())

            c16 = Image.new("RGB", (1920, 1080), APP_BG)
            c16.paste(fit_real_with_blurred_bg(im_r, 960, 1080), (0, 0))
            c16.paste(fit_screen_panel(im_s, 960, 1080, is_intro), (960, 0))
            ImageDraw.Draw(c16).line([(960, 0), (960, 1080)], fill=DIV_COLOR, width=4)
            enc_16.stdin.write(c16.tobytes())

            if (f_idx + 1) % 300 == 0 or f_idx == TOTAL_FRAMES - 1:
                print(f"  [{f_idx+1:04d}/{TOTAL_FRAMES}] out={(f_idx+1)/FPS:4.1f}s | REAL={tr:5.2f}s <-> SCR={ts:5.2f}s ({time.time()-t0:.1f}s)", flush=True)
    finally:
        real_stream.close()
        scr_stream.close()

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
