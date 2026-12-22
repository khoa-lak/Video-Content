"""
Drive the live LAKRobo6Studio.exe desktop app via its WebView2 DevTools protocol
and record two 25.0s (750 frames @ 30fps) demonstration videos with synchronized
Vietnamese voiceover, 5 multi-joint waypoints (all 6 joints J1..J6 rotating together),
and 100% pixel-accurate live DOM cursor targeting:
  1. Full Desktop 16:9 (1920x1080):
       - LAKRobo6_Video1_MoPhong_NeVatCan_25s.mp4
       - LAKRobo6_Video2_QuyDaoDaDiem_NeCumVatCan_25s.mp4
  2. TikTok Vertical 9:16 (1080x1920):
       - TikTok_9x16/LAKRobo6_TikTok1_MoPhong_NeVatCan_25s.mp4
       - TikTok_9x16/LAKRobo6_TikTok2_QuyDaoDaDiem_NeCumVatCan_25s.mp4
"""
import os
import io
import json
import math
import time
import base64
import shutil
import asyncio
import argparse
import subprocess
import urllib.request
import websockets
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

EXE_DIR = r"C:\Users\KhoaAnh\OneDrive\Desktop\GitHub\Robot-System\LAKRobo6-API\dist\LAKRobo6Studio"
EXE_PATH = os.path.join(EXE_DIR, "LAKRobo6Studio.exe")
MODEL_JSON = os.path.join(EXE_DIR, "user_data", "robot_models", "lakrobo6_default", "model.json")

PROJ_DIR = r"C:\Users\KhoaAnh\OneDrive\Desktop\GitHub\Video-Content\LAKRobo6-Video"
VOICE_DIR = os.path.join(PROJ_DIR, "voiceover")
OUT_DIR = os.path.join(PROJ_DIR, "output")
TIKTOK_DIR = os.path.join(OUT_DIR, "TikTok_9x16")
PREVIEW_DIR = os.path.join(OUT_DIR, "_preview")

FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
FPS = 30
TOTAL_FRAMES = 750  # 25.00s @ 30fps
W16, H16 = 1920, 1080
WT, HT = 1080, 1920


def ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def ease_quintic(t):
    t = max(0.0, min(1.0, t))
    return 10 * (t ** 3) - 15 * (t ** 4) + 6 * (t ** 5)


def lerp_joints(q0, q1, u):
    s = ease_in_out(u)
    return [round(q0[i] + (q1[i] - q0[i]) * s, 3) for i in range(6)]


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


FONT_SUB_16 = load_font(28, bold=True)
FONT_STAGE_16 = load_mono_font(19)
FONT_TT_BADGE = load_mono_font(21)
FONT_TT_SUB = load_font(25, bold=True)


class CDPClient:
    def __init__(self, ws_url):
        self.ws_url = ws_url
        self.ws = None
        self.msg_id = 0

    async def connect(self):
        self.ws = await websockets.connect(self.ws_url, max_size=50 * 1024 * 1024)

    async def close(self):
        if self.ws:
            await self.ws.close()

    async def send(self, method, params=None):
        self.msg_id += 1
        cur_id = self.msg_id
        payload = {"id": cur_id, "method": method, "params": params or {}}
        await self.ws.send(json.dumps(payload))
        while True:
            raw = await self.ws.recv()
            msg = json.loads(raw)
            if msg.get("id") == cur_id:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method} error: {msg['error']}")
                return msg.get("result", {})

    async def eval_js(self, expr, await_promise=True):
        res = await self.send(
            "Runtime.evaluate",
            {"expression": expr, "returnByValue": True, "awaitPromise": await_promise},
        )
        if "exceptionDetails" in res:
            raise RuntimeError(f"JS Exception: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    async def screenshot_pil(self):
        res = await self.send("Page.captureScreenshot", {"format": "jpeg", "quality": 93})
        data = base64.b64decode(res["data"])
        return Image.open(io.BytesIO(data)).convert("RGB")


SCENARIOS = [
    {
        "key": "v1",
        "out_16x9": "LAKRobo6_Video1_MoPhong_NeVatCan_25s.mp4",
        "out_9x16": "LAKRobo6_TikTok1_MoPhong_NeVatCan_25s.mp4",
        "voice_wav": "v1_master_25s.wav",
        "tt_header": "MÔ PHỎNG 5 ĐIỂM ĐA KHỚP & NÉ VẬT CẢN 6-DOF",
        # 5 waypoints with simultaneous rotation across ALL 6 joints (J1, J2, J3, J4, J5, J6)!
        "waypoints": [
            {"q": [24, 124, 102, 35, 95, -75],   "type": "MoveJ", "t_jog0": 0.80, "t_jog1": 1.55, "t_click": 1.78},
            {"q": [58, 96, 136, 115, 148, 25],   "type": "MoveJ", "t_jog0": 1.96, "t_jog1": 2.72, "t_click": 2.95},
            {"q": [92, 125, 108, 70, 110, -40],  "type": "MoveJ", "t_jog0": 3.13, "t_jog1": 3.88, "t_click": 4.10},
            {"q": [126, 98, 134, 135, 152, 65],  "type": "MoveJ", "t_jog0": 4.28, "t_jog1": 5.02, "t_click": 5.24},
            {"q": [160, 124, 104, 45, 100, -55], "type": "MoveJ", "t_jog0": 5.42, "t_jog1": 6.08, "t_click": 6.28},
        ],
        "t_sim1_click": 6.68,
        "t_sim1_end": 11.15,
        "obstacles": [
            {
                "kind": "box",
                "btn": "#btn-add-prim-box",
                "t_click": 11.80,
                "t_move0": 11.92,
                "t_move1": 12.68,
                # Box default (70,70,180) -> scale (1.286, 1.639, 1.286) => 90x90x295 at X=350, Y=125, Z_center=147.5
                "target_three_pos": [350.0, 147.5, -125.0],
                "target_three_scale": [1.286, 1.639, 1.286],
            },
            {
                "kind": "cylinder",
                "btn": "#btn-add-prim-cyl",
                "t_click": 13.08,
                "t_move0": 13.20,
                "t_move1": 13.95,
                # Cylinder default R=38, H=210 -> scale (1.21, 1.428, 1.21) => R=46, H=300 at X=320, Y=-160, Z_center=150
                "target_three_pos": [320.0, 150.0, 160.0],
                "target_three_scale": [1.21, 1.428, 1.21],
            },
        ],
        "t_safety_env": 14.32,
        "t_scan_col": 14.92,
        "t_auto_avoid": 16.45,
        "t_sim2_click": 18.75,
        "t_sim2_end": 24.55,
        "subtitles": [
            (0.10, 6.42, "BƯỚC 1 · DẠY 5 ĐIỂM ĐA KHỚP", "Trong mục Mô phỏng trên LAKRobo6 Studio, điều khiển đồng thời các khớp và dạy 5 điểm quỹ đạo.", (56, 189, 248)),
            (6.48, 11.32, "BƯỚC 2 · CHẠY MÔ PHỎNG 6 TRỤC", "Bấm Chạy mô phỏng — cánh tay 6 bậc tự do phối hợp đa khớp mượt mà qua 5 điểm.", (52, 211, 153)),
            (11.38, 18.38, "BƯỚC 3 · THÊM VẬT CẢN & RRT", "Thêm hộp cản & trụ cản chắn đường đi, quét va chạm rồi bấm sinh quỹ đạo né vật cản tự động.", (251, 191, 36)),
            (18.42, 24.95, "BƯỚC 4 · MÔ PHỎNG NÉ VẬT CẢN", "Chạy mô phỏng lại — robot tự động nhấc cao và lượn vòng qua mọi vật cản an toàn tuyệt đối.", (56, 189, 248)),
        ],
    },
    {
        "key": "v2",
        "out_16x9": "LAKRobo6_Video2_QuyDaoDaDiem_NeCumVatCan_25s.mp4",
        "out_9x16": "LAKRobo6_TikTok2_QuyDaoDaDiem_NeCumVatCan_25s.mp4",
        "voice_wav": "v2_master_25s.wav",
        "tt_header": "QUỸ ĐẠO 5 ĐIỂM ĐA KHỚP & TRÁNH CỤM 3 VẬT CẢN",
        # 5 waypoints with simultaneous rotation across ALL 6 joints (J1, J2, J3, J4, J5, J6)!
        "waypoints": [
            {"q": [18, 122, 105, 135, 145, 85],  "type": "MoveJ", "t_jog0": 0.80, "t_jog1": 1.55, "t_click": 1.78},
            {"q": [56, 110, 124, 45, 105, -55],  "type": "MoveJ", "t_jog0": 1.96, "t_jog1": 2.72, "t_click": 2.95},
            {"q": [92, 125, 108, 120, 135, 50],  "type": "MoveJ", "t_jog0": 3.13, "t_jog1": 3.88, "t_click": 4.10},
            {"q": [128, 108, 126, 50, 105, -65], "type": "MoveJ", "t_jog0": 4.28, "t_jog1": 5.02, "t_click": 5.24},
            {"q": [165, 122, 105, 140, 148, 90], "type": "MoveJ", "t_jog0": 5.42, "t_jog1": 6.08, "t_click": 6.28},
        ],
        "t_sim1_click": 6.68,
        "t_sim1_end": 11.15,
        "obstacles": [
            {
                "kind": "cylinder",
                "btn": "#btn-add-prim-cyl",
                "t_click": 11.72,
                "t_move0": 11.84,
                "t_move1": 12.42,
                # R=42, H=275 at X=315, Y=305, Z_center=137.5
                "target_three_pos": [315.0, 137.5, -305.0],
                "target_three_scale": [1.105, 1.310, 1.105],
            },
            {
                "kind": "box",
                "btn": "#btn-add-prim-box",
                "t_click": 12.74,
                "t_move0": 12.86,
                "t_move1": 13.44,
                # 90x90x290 at X=380, Y=50, Z_center=145
                "target_three_pos": [380.0, 145.0, -50.0],
                "target_three_scale": [1.286, 1.611, 1.286],
            },
            {
                "kind": "cylinder",
                "btn": "#btn-add-prim-cyl",
                "t_click": 13.76,
                "t_move0": 13.88,
                "t_move1": 14.42,
                # R=42, H=275 at X=215, Y=-365, Z_center=137.5
                "target_three_pos": [215.0, 137.5, 365.0],
                "target_three_scale": [1.105, 1.310, 1.105],
            },
        ],
        "t_safety_env": 14.72,
        "t_scan_col": 15.22,
        "t_auto_avoid": 16.50,
        "t_sim2_click": 18.75,
        "t_sim2_end": 24.55,
        "subtitles": [
            (0.10, 6.42, "BƯỚC 1 · DẠY 5 ĐIỂM ĐA KHỚP", "Lập trình ngoại tuyến trên LAKRobo6 Studio: phối hợp cả 6 khớp tạo chuỗi 5 điểm quỹ đạo.", (56, 189, 248)),
            (6.48, 11.32, "BƯỚC 2 · MÔ PHỎNG ĐA KHỚP", "Khi không gian còn trống, bấm Chạy mô phỏng để kiểm tra chuyển động đa khớp qua 5 điểm.", (52, 211, 153)),
            (11.38, 18.38, "BƯỚC 3 · ĐẶT 3 VẬT CẢN & NÉ RRT", "Đặt cụm 3 vật cản khóa chặt hành lang, rồi bấm Né vật cản để tự sinh đường vòng màu vàng.", (251, 191, 36)),
            (18.42, 24.95, "BƯỚC 4 · LƯỢN NÉ CỤM 3 VẬT CẢN", "Mô phỏng lại trên 3D — cánh tay lượn mượt qua cả 3 chướng ngại vật chính xác từng milimet.", (56, 189, 248)),
        ],
    },
]


def wrap_text_lines(draw, text, font, max_w):
    words = text.split()
    lines = []
    cur = ""
    for w in words:
        cand = (cur + " " + w).strip()
        tb = draw.textbbox((0, 0), cand, font=font)
        if (tb[2] - tb[0]) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_16x9_overlay(frame_rgb, t_sec, subtitles):
    active = None
    for t0, t1, stage, text, col in subtitles:
        if t0 <= t_sec <= t1:
            active = (t0, t1, stage, text, col)
            break

    base = frame_rgb.convert("RGBA")
    ov = Image.new("RGBA", (W16, H16), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)

    prog = min(1.0, max(0.01, t_sec / 25.0))
    dr.rectangle([0, 0, W16, 4], fill=(15, 23, 42, 180))
    p_col = active[4] if active else (56, 189, 248)
    dr.rectangle([0, 0, int(W16 * prog), 4], fill=(p_col[0], p_col[1], p_col[2], 245))

    if active:
        t0, t1, stage, text, col = active
        fade = 1.0
        if t_sec - t0 < 0.16:
            fade = (t_sec - t0) / 0.16
        elif t1 - t_sec < 0.16:
            fade = (t1 - t_sec) / 0.16
        fade = max(0.0, min(1.0, fade))

        box_x0, box_x1 = 440, 1480
        lines = wrap_text_lines(dr, text, FONT_SUB_16, (box_x1 - box_x0) - 56)
        line_h = 36
        box_h = 44 + len(lines) * line_h + 14
        box_y1 = 1042
        box_y0 = box_y1 - box_h

        bg_a = int(224 * fade)
        bd_a = int(185 * fade)
        tx_a = int(252 * fade)

        dr.rounded_rectangle(
            [box_x0, box_y0, box_x1, box_y1],
            radius=16,
            fill=(10, 16, 28, bg_a),
            outline=(col[0], col[1], col[2], bd_a),
            width=2,
        )
        dr.rounded_rectangle(
            [box_x0, box_y0 + 14, box_x0 + 7, box_y1 - 14],
            radius=3,
            fill=(col[0], col[1], col[2], tx_a),
        )
        dr.text((box_x0 + 24, box_y0 + 10), f"● {stage}  ·  LAKROBO6 STUDIO", font=FONT_STAGE_16, fill=(col[0], col[1], col[2], tx_a))
        for li, ln in enumerate(lines):
            dr.text((box_x0 + 24, box_y0 + 38 + li * line_h), ln, font=FONT_SUB_16, fill=(245, 249, 255, tx_a))

    return Image.alpha_composite(base, ov).convert("RGB")


def compose_9x16_tiktok_frame(raw_16x9, t_sec, tt_header, subtitles):
    canvas = Image.new("RGB", (WT, HT), (9, 13, 21))

    # Hero crop covering full 3D robot viewport + full right OLP/Obstacle sidebar (x=400..1920)
    hero_crop = raw_16x9.crop((400, 52, 1920, 1080))
    hero_resized = hero_crop.resize((WT, 730), Image.Resampling.BILINEAR)
    canvas.paste(hero_resized, (0, 268))

    # Full 16:9 desktop overview strip right below
    full_resized = raw_16x9.resize((WT, 608), Image.Resampling.BILINEAR)
    canvas.paste(full_resized, (0, 1026))

    base = canvas.convert("RGBA")
    ov = Image.new("RGBA", (WT, HT), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)

    active = None
    for t0, t1, stage, text, col in subtitles:
        if t0 <= t_sec <= t1:
            active = (t0, t1, stage, text, col)
            break
    col = active[4] if active else (56, 189, 248)
    stage_lbl = active[2] if active else "LAKROBO6 3D OLP STUDIO"

    dr.rounded_rectangle([32, 58, WT - 32, 232], radius=20, fill=(13, 20, 35, 242), outline=(col[0], col[1], col[2], 165), width=2)
    dr.rounded_rectangle([32, 76, 40, 214], radius=4, fill=(col[0], col[1], col[2], 255))
    dr.text((58, 74), f"LAKROBO6 STUDIO (.EXE)  ·  {stage_lbl}", font=FONT_TT_BADGE, fill=(col[0], col[1], col[2], 255))
    dr.text((58, 108), tt_header, font=load_font(31, bold=True), fill=(246, 249, 255, 255))
    dr.text((58, 158), "Dạy 5 điểm đa khớp → Mô phỏng → Thêm vật cản → RRT-Connect tự né", font=load_font(22, bold=False), fill=(176, 194, 218, 255))

    prog = min(1.0, max(0.02, t_sec / 25.0))
    dr.rounded_rectangle([58, 210, WT - 58, 217], radius=3, fill=(30, 44, 68, 220))
    dr.rounded_rectangle([58, 210, 58 + int((WT - 116) * prog), 217], radius=3, fill=(col[0], col[1], col[2], 255))

    dr.rectangle([0, 1018, WT, 1026], fill=(20, 32, 52, 255))
    dr.rounded_rectangle([36, 1036, 290, 1068], radius=8, fill=(12, 19, 33, 220), outline=(col[0], col[1], col[2], 130), width=1)
    dr.text((50, 1041), "🖥 TOÀN CẢNH GIAO DIỆN APP", font=load_mono_font(16), fill=(190, 215, 245, 255))

    if active:
        _, _, stage, text, _ = active
        dr.rounded_rectangle([32, 1674, WT - 32, 1874], radius=20, fill=(13, 20, 35, 242), outline=(col[0], col[1], col[2], 170), width=2)
        dr.text((56, 1690), f"🎙 THUYẾT MINH  ·  {stage}", font=FONT_TT_BADGE, fill=(col[0], col[1], col[2], 255))
        lines = wrap_text_lines(dr, text, FONT_TT_SUB, WT - 120)
        for li, ln in enumerate(lines[:3]):
            dr.text((56, 1728 + li * 38), ln, font=FONT_TT_SUB, fill=(248, 250, 255, 255))

    return Image.alpha_composite(base, ov).convert("RGB")


# Live DOM Cursor Engine:
# - Arrow tip is at exact (0, 0) of #demo-cursor so (left=x, top=y) places the tip dead-on (x, y)!
# - Target coordinates are queried LIVE on EVERY frame via getBoundingClientRect() / 3D TCP projection / 3D obstacle projection!
# - Even when adding 5 waypoints + RRT avoidance waypoints shifts buttons dynamically, the cursor always hits the exact live button center!
INJECT_LIVE_CURSOR_JS = r"""
(() => {
  let old = document.getElementById('demo-cursor-layer');
  if (old) old.remove();
  let oldStyle = document.getElementById('demo-cursor-style');
  if (oldStyle) oldStyle.remove();

  const st = document.createElement('style');
  st.id = 'demo-cursor-style';
  st.textContent = `
    .demo-btn-hover {
      outline: 2px solid rgba(56, 189, 248, 0.85) !important;
      outline-offset: 1px !important;
      filter: brightness(1.14) !important;
    }
    .demo-btn-pressed {
      outline: 3px solid #38bdf8 !important;
      outline-offset: 2px !important;
      box-shadow: 0 0 18px rgba(56, 189, 248, 0.9) !important;
      transform: scale(0.96) !important;
      filter: brightness(1.25) !important;
    }
  `;
  document.head.appendChild(st);

  const layer = document.createElement('div');
  layer.id = 'demo-cursor-layer';
  layer.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:999999;overflow:hidden;';
  layer.innerHTML = `
    <div id="demo-ripple" style="position:absolute;width:48px;height:48px;margin-left:-24px;margin-top:-24px;border-radius:50%;border:3px solid #38bdf8;background:rgba(56,189,248,0.28);opacity:0;transform:scale(0.3);pointer-events:none;"></div>
    <div id="demo-drag-ring" style="position:absolute;width:30px;height:30px;margin-left:-15px;margin-top:-15px;border-radius:50%;border:2px dashed #fbbf24;background:rgba(251,191,36,0.14);opacity:0;pointer-events:none;"></div>
    <div id="demo-cursor" style="position:absolute;left:760px;top:420px;width:30px;height:30px;pointer-events:none;filter:drop-shadow(0 3px 6px rgba(0,0,0,0.78));">
      <svg width="30" height="30" viewBox="0 0 30 30" fill="none">
        <path d="M0.8 0.8L2.2 23.5L7.8 18.2L12.4 26.8L16.2 24.8L11.6 16.2L19.5 15.6L0.8 0.8Z" fill="#ffffff" stroke="#0284c7" stroke-width="2.0" stroke-linejoin="round"/>
      </svg>
    </div>
  `;
  document.body.appendChild(layer);

  window.__project3DWorldToScreen = (wx, wy, wz) => {
    const vp = window.app?.viewport;
    if (!vp || !vp.camera || !vp.canvas) return { x: 800, y: 450 };
    const rect = vp.canvas.getBoundingClientRect();
    const v = new THREE.Vector3(wx, wy, wz);
    v.project(vp.camera);
    return {
      x: rect.left + (v.x * 0.5 + 0.5) * rect.width,
      y: rect.top + (-v.y * 0.5 + 0.5) * rect.height
    };
  };

  window.__resolveCursorTarget = (node) => {
    if (!node) return { x: 800, y: 450, el: null };
    if (node.kind === 'tcp3d') {
      const tcp = window.app?.robot?.tcpTarget;
      if (tcp) {
        const wv = new THREE.Vector3();
        tcp.getWorldPosition(wv);
        const p = window.__project3DWorldToScreen(wv.x, wv.y, wv.z);
        return { x: p.x, y: p.y, el: null, dragging: true };
      }
    }
    if (node.kind === 'obs3d') {
      const obj = window.stlManager?.workcellObjects?.[node.obsIndex];
      if (obj && obj.mesh) {
        const p = window.__project3DWorldToScreen(obj.mesh.position.x, obj.mesh.position.y + 30, obj.mesh.position.z);
        return { x: p.x, y: p.y, el: null, dragging: true };
      }
    }
    if (node.kind === 'pos') {
      return { x: node.x, y: node.y, el: null };
    }
    if (node.sel) {
      const el = document.querySelector(node.sel);
      if (el) {
        // Ensure target inside scrollable sidebar is scrolled cleanly into view!
        const panelContent = el.closest('.panel-content');
        if (panelContent) {
          const pr = panelContent.getBoundingClientRect();
          const er = el.getBoundingClientRect();
          if (er.bottom > pr.bottom - 18) {
            panelContent.scrollTop += (er.bottom - (pr.bottom - 28));
          } else if (er.top < pr.top + 18) {
            panelContent.scrollTop -= ((pr.top + 28) - er.top);
          }
        }
        const b = el.getBoundingClientRect();
        if (b.width > 0 && b.height > 0) {
          return { x: b.left + b.width * 0.5, y: b.top + b.height * 0.5, el };
        }
      }
    }
    return { x: node.fallbackX || 800, y: node.fallbackY || 450, el: null };
  };

  window.__cursorSchedule = [];
  window.__setCursorSchedule = (sched) => {
    window.__cursorSchedule = sched || [];
  };

  window.__updateLiveCursor = (t) => {
    document.querySelectorAll('.demo-btn-hover, .demo-btn-pressed').forEach(el => {
      el.classList.remove('demo-btn-hover', 'demo-btn-pressed');
    });

    const sched = window.__cursorSchedule;
    if (!sched || sched.length === 0) return;

    const ease = (u) => {
      const c = Math.max(0, Math.min(1, u));
      return 3 * c * c - 2 * c * c * c;
    };

    let x = 800, y = 450;
    let ripple = -1;
    let isDrag = false;

    // Check active click ripple & button highlight states
    for (const node of sched) {
      if (node.click && typeof node.t_click === 'number') {
        const dt = t - node.t_click;
        if (dt >= 0 && dt <= 0.36) {
          ripple = dt / 0.36;
        }
      }
    }

    // Determine which segment or hold interval we are in
    let placed = false;
    if (t <= sched[0].t0) {
      const r0 = window.__resolveCursorTarget(sched[0]);
      x = r0.x; y = r0.y; isDrag = !!r0.dragging;
      placed = true;
    } else {
      for (let i = 0; i < sched.length; i++) {
        const cur = sched[i];
        if (t >= cur.t0 && t <= cur.t1) {
          const rc = window.__resolveCursorTarget(cur);
          x = rc.x; y = rc.y; isDrag = !!rc.dragging;
          if (rc.el) {
            if (cur.click && Math.abs(t - cur.t_click) <= 0.11) {
              rc.el.classList.add('demo-btn-pressed');
            } else {
              rc.el.classList.add('demo-btn-hover');
            }
          }
          placed = true;
          break;
        }
        if (i < sched.length - 1) {
          const nxt = sched[i + 1];
          if (t > cur.t1 && t < nxt.t0) {
            const rA = window.__resolveCursorTarget(cur);
            const rB = window.__resolveCursorTarget(nxt);
            const u = ease((t - cur.t1) / Math.max(0.04, nxt.t0 - cur.t1));
            x = rA.x + (rB.x - rA.x) * u;
            y = rA.y + (rB.y - rA.y) * u;
            placed = true;
            break;
          }
        }
      }
    }
    if (!placed) {
      const rl = window.__resolveCursorTarget(sched[sched.length - 1]);
      x = rl.x; y = rl.y;
    }

    const cEl = document.getElementById('demo-cursor');
    const rEl = document.getElementById('demo-ripple');
    const dEl = document.getElementById('demo-drag-ring');
    if (cEl) {
      cEl.style.left = `${x.toFixed(1)}px`;
      cEl.style.top = `${y.toFixed(1)}px`;
    }
    if (rEl) {
      rEl.style.left = `${x.toFixed(1)}px`;
      rEl.style.top = `${y.toFixed(1)}px`;
      if (ripple >= 0 && ripple <= 1) {
        const sc = 0.35 + 1.2 * ripple;
        rEl.style.opacity = String((1.0 - ripple).toFixed(3));
        rEl.style.transform = `scale(${sc.toFixed(3)})`;
      } else {
        rEl.style.opacity = '0';
      }
    }
    if (dEl) {
      dEl.style.left = `${x.toFixed(1)}px`;
      dEl.style.top = `${y.toFixed(1)}px`;
      dEl.style.opacity = isDrag ? '0.9' : '0';
    }
  };
  return true;
})()
"""


def build_cursor_schedule(scen):
    """
    Build live-selector cursor schedule where every clicked button has:
      - t0 = t_click - 0.13s (cursor arrives & hovers dead-center on button BEFORE click!)
      - t_click (exact click frame: ripple + button press glow + action fires!)
      - t1 = t_click + 0.15s (cursor holds dead-center on button AFTER click so viewer sees it clearly!)
    """
    sched = [
        {"kind": "pos", "x": 760, "y": 400, "t0": 0.0, "t1": 0.18, "click": False},
        # Click Tab 2: "2. Điều Khiển & OLP"
        {"sel": '[data-ws="ws-control"]', "t0": 0.44, "t_click": 0.56, "t1": 0.72, "click": True},
    ]

    # Teach all 5 multi-joint waypoints: drag 3D TCP tip -> glide to +MoveJ / +MoveL -> click dead-center!
    for wp in scen["waypoints"]:
        btn_sel = "#btn-add-movel" if wp["type"] == "MoveL" else "#btn-add-movej"
        tc = wp["t_click"]
        sched.append({"kind": "tcp3d", "t0": wp["t_jog0"] + 0.08, "t1": wp["t_jog1"] - 0.04, "click": False})
        sched.append({"sel": btn_sel, "t0": tc - 0.13, "t_click": tc, "t1": tc + 0.13, "click": True})

    # Click "▶ Chạy Mô Phỏng" (Act 2)
    t_s1 = scen["t_sim1_click"]
    sched.append({"sel": "#btn-play-sim", "t0": t_s1 - 0.14, "t_click": t_s1, "t1": t_s1 + 0.18, "click": True})
    sched.append({"kind": "pos", "x": 960, "y": 195, "t0": t_s1 + 0.65, "t1": scen["t_sim1_end"], "click": False})

    # Add & drag each obstacle in Act 3
    for o_i, obs in enumerate(scen["obstacles"]):
        tc = obs["t_click"]
        sched.append({"sel": obs["btn"], "t0": tc - 0.13, "t_click": tc, "t1": tc + 0.12, "click": True})
        sched.append({"kind": "obs3d", "obsIndex": o_i, "t0": obs["t_move0"] + 0.10, "t1": obs["t_move1"], "click": False})

    # Click "Vùng an toàn" checkbox
    t_env = scen["t_safety_env"]
    sched.append({"sel": "#chk-show-safety-env", "t0": t_env - 0.12, "t_click": t_env, "t1": t_env + 0.13, "click": True})

    # Click "🔍 Quét va chạm"
    t_col = scen["t_scan_col"]
    sched.append({"sel": "#btn-check-collision", "t0": t_col - 0.14, "t_click": t_col, "t1": t_col + 0.22, "click": True})

    # Click "🛡 Né vật cản"
    t_av = scen["t_auto_avoid"]
    sched.append({"sel": "#btn-auto-avoid", "t0": t_av - 0.15, "t_click": t_av, "t1": t_av + 0.25, "click": True})
    sched.append({"kind": "pos", "x": 960, "y": 195, "t0": t_av + 0.75, "t1": scen["t_sim2_click"] - 0.45, "click": False})

    # Click "▶ Chạy Mô Phỏng" (Act 4 - obstacle avoidance simulation!)
    t_s2 = scen["t_sim2_click"]
    sched.append({"sel": "#btn-play-sim", "t0": t_s2 - 0.15, "t_click": t_s2, "t1": t_s2 + 0.20, "click": True})
    sched.append({"kind": "pos", "x": 960, "y": 195, "t0": t_s2 + 0.75, "t1": 25.0, "click": False})

    return sched


async def boot_lakrobo6_exe():
    env = os.environ.copy()
    env["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = "--remote-debugging-port=9229"
    proc = subprocess.Popen([EXE_PATH], cwd=EXE_DIR, env=env)
    print(f"[EXE] Launched LAKRobo6Studio.exe (PID={proc.pid})", flush=True)

    ws_url = None
    for _ in range(50):
        await asyncio.sleep(0.4)
        try:
            with urllib.request.urlopen("http://127.0.0.1:9229/json", timeout=1.5) as r:
                targets = json.loads(r.read().decode("utf-8"))
                for t in targets:
                    u = t.get("url", "")
                    if "127.0.0.1:" in u and t.get("webSocketDebuggerUrl"):
                        ws_url = t["webSocketDebuggerUrl"]
                        break
                if ws_url:
                    break
        except Exception:
            pass

    if not ws_url:
        proc.terminate()
        raise RuntimeError("Could not connect to LAKRobo6Studio.exe WebView2 CDP port 9229!")

    cdp = CDPClient(ws_url)
    await cdp.connect()
    await cdp.send("Page.enable")
    await cdp.send("Runtime.enable")
    await cdp.send(
        "Emulation.setDeviceMetricsOverride",
        {"width": 1600, "height": 900, "deviceScaleFactor": 1.2, "mobile": False},
    )

    for _ in range(40):
        ready = await cdp.eval_js(
            """Boolean(
                window.app &&
                window.stlManager &&
                window.trajectoryManager &&
                window.app.ws &&
                window.app.ws.readyState === 1 &&
                Object.keys(window.stlManager.savedStlInfo || {}).length >= 7
            )"""
        )
        if ready:
            break
        await asyncio.sleep(0.3)

    await cdp.eval_js("window.app.viewport.onResize(); true;")
    await asyncio.sleep(0.35)
    print("[EXE] LAKRobo6Studio.exe 3D STL scene & backend WebSocket ready!", flush=True)
    return proc, cdp


def sample_planned_trajectory(segments, waypoints, u_global):
    if not segments:
        return waypoints[0]["joints"], 0
    n_seg = len(segments)
    pos = max(0.0, min(float(n_seg) - 1e-6, u_global * n_seg))
    s_idx = int(pos)
    local_u = ease_quintic(pos - s_idx)
    seg = segments[s_idx]
    pts = seg.get("points") or []
    if len(pts) < 2:
        return waypoints[seg.get("to_index", 0)]["joints"], seg.get("to_index", 0)
    f_idx = local_u * (len(pts) - 1)
    i0 = min(len(pts) - 2, int(f_idx))
    frac = f_idx - i0
    qA = pts[i0]["joint_angles"]
    qB = pts[i0 + 1]["joint_angles"]
    q = [round(qA[j] + (qB[j] - qA[j]) * frac, 3) for j in range(6)]
    return q, seg.get("to_index", s_idx + 1)


async def reset_scene_clean(cdp, cursor_schedule):
    await cdp.eval_js(
        """(async () => {
            // Lock UI zoom to exact 1.0 so getBoundingClientRect() and fixed overlay match 100.0% pixel-for-pixel!
            try { localStorage.setItem('lakrobo6_ui_scale', '1'); } catch (_) {}
            document.body.style.zoom = '1';
            const uiSel = document.getElementById('ui-scale-select');
            if (uiSel) uiSel.value = '1';

            window.trajectoryManager.isPlaying = false;
            window.trajectoryManager.waypoints = [];
            window.trajectoryManager.editingIndex = -1;
            window.trajectoryManager.updateListUI(true);
            await window.stlManager.restoreWorkcellObjects([]);
            window.stlManager.setSafetyEnvelopeVisible(false);
            const chk = document.getElementById('chk-show-safety-env');
            if (chk) chk.checked = false;
            const rep = document.getElementById('collision-report');
            if (rep) { rep.className = 'collision-report'; rep.innerHTML = ''; }
            const gbox = document.getElementById('generated-code-box');
            if (gbox) gbox.style.display = 'none';
            document.getElementById('toast-container').innerHTML = '';
            window.app.robot.clearCollisionHighlight?.();
            window.app.setOperationMode('sim', true);
            window.app.switchWorkspace('ws-assembly');
            window.app.deselectPart();
            window.app.syncFromJoints([0, 0, 0, 0, 0, 0]);
            document.querySelectorAll('.panel-content').forEach(p => { p.scrollTop = 0; });

            const vp = window.app.viewport;
            vp.camera.position.set(760, 520, 540);
            vp.controls.target.set(145, 185, -35);
            vp.controls.update();
            vp.onResize();
            return true;
        })()"""
    )
    await cdp.eval_js(INJECT_LIVE_CURSOR_JS)
    await cdp.eval_js(f"window.__setCursorSchedule({json.dumps(cursor_schedule)}); true;")
    await asyncio.sleep(0.25)


def spawn_mp4_encoder(out_path, w, h, wav_path):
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
            "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            out_path,
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


async def record_scenario(cdp, scen, preview_only=False):
    t_wall0 = time.time()
    key = scen["key"]
    print(f"\n=== Recording Scenario [{key}] -> {scen['out_16x9']} ===", flush=True)

    cursor_schedule = build_cursor_schedule(scen)
    await reset_scene_clean(cdp, cursor_schedule)

    # In preview mode, capture the EXACT frame of EVERY important click so we verify 100% dead-center cursor alignment!
    click_times = [node["t_click"] for node in cursor_schedule if node.get("click")]
    preview_frame_set = {min(TOTAL_FRAMES - 1, int(round(tc * FPS))) for tc in click_times}
    preview_frame_set.add(int(round(21.5 * FPS)))  # Plus one mid-avoidance 3D shot

    done_events = set()
    initial_plan_segments = []
    initial_wps_snapshot = []
    avoid_plan_segments = []
    avoid_wps_snapshot = []
    obs_start_pos = {}
    preview_captures = []

    proc_16x9 = None
    proc_9x16 = None
    if not preview_only:
        os.makedirs(OUT_DIR, exist_ok=True)
        os.makedirs(TIKTOK_DIR, exist_ok=True)
        wav_path = os.path.join(VOICE_DIR, scen["voice_wav"])
        proc_16x9 = spawn_mp4_encoder(os.path.join(OUT_DIR, scen["out_16x9"]), W16, H16, wav_path)
        proc_9x16 = spawn_mp4_encoder(os.path.join(TIKTOK_DIR, scen["out_9x16"]), WT, HT, wav_path)

    wps_cfg = scen["waypoints"]
    t_sim1_click = scen["t_sim1_click"]
    t_sim1_end = scen["t_sim1_end"]
    t_sim2_click = scen["t_sim2_click"]
    t_sim2_end = scen["t_sim2_end"]

    for f_idx in range(TOTAL_FRAMES):
        t = f_idx / float(FPS)

        # 1. Trigger discrete LAKRobo6Studio.exe UI actions at exact click timestamps
        if t >= 0.56 and "tab_control" not in done_events:
            done_events.add("tab_control")
            await cdp.eval_js(
                """(() => {
                    window.app.switchWorkspace('ws-control');
                    window.app.viewport.detachGizmo();
                    window.app.viewport.onResize();
                    window.app.toast('🖥 Chế độ Mô Phỏng OLP — Phối hợp 6 khớp dạy 5 điểm quỹ đạo', 'info', 2200);
                    return true;
                })()"""
            )

        for w_i, wp in enumerate(wps_cfg):
            ev_name = f"add_wp_{w_i}"
            if t >= wp["t_click"] and ev_name not in done_events:
                done_events.add(ev_name)
                q_js = json.dumps(wp["q"])
                t_str = wp["type"]
                await cdp.eval_js(
                    f"""(async () => {{
                        window.app.syncFromJoints({q_js});
                        window.trajectoryManager.addWaypoint('{t_str}');
                        const wl = document.getElementById('waypoint-list');
                        if (wl) wl.scrollTop = wl.scrollHeight;
                        await window.trajectoryManager.renderTrajectoryPreview3D();
                        return true;
                    }})()"""
                )

        if t >= t_sim1_click and "sim1_start" not in done_events:
            done_events.add("sim1_start")
            plan_data = await cdp.eval_js(
                """(async () => {
                    const btn = document.getElementById('btn-play-sim');
                    if (btn) btn.innerText = '⏹ Dừng Mô Phỏng';
                    window.app.toast('▶ Đang mô phỏng chuyển động đa khớp qua 5 điểm quỹ đạo...', 'info', 2200);
                    const p = await window.trajectoryManager._fetchPlannedProgram(30);
                    return { segments: p.segments || [], waypoints: window.trajectoryManager.waypoints };
                })()"""
            )
            initial_plan_segments = plan_data["segments"]
            initial_wps_snapshot = plan_data["waypoints"]

        if t >= t_sim1_end and "sim1_end" not in done_events:
            done_events.add("sim1_end")
            await cdp.eval_js(
                """(() => {
                    const btn = document.getElementById('btn-play-sim');
                    if (btn) btn.innerText = '▶ Chạy Mô Phỏng';
                    document.querySelectorAll('.waypoint-card').forEach(el => el.classList.remove('active'));
                    window.app.toast('✅ Đã hoàn tất mô phỏng 5 điểm quỹ đạo đa khớp', 'success', 1800);
                    return true;
                })()"""
            )

        for o_i, obs in enumerate(scen["obstacles"]):
            ev_obs = f"add_obs_{o_i}"
            if t >= obs["t_click"] and ev_obs not in done_events:
                done_events.add(ev_obs)
                fn_call = "addPrimitiveBox()" if obs["kind"] == "box" else "addPrimitiveCylinder()"
                init_p = await cdp.eval_js(
                    f"""(() => {{
                        window.stlManager.{fn_call};
                        const idx = window.stlManager.workcellObjects.length - 1;
                        const m = window.stlManager.workcellObjects[idx].mesh;
                        const box = document.getElementById('part-inspector-box');
                        if (box) box.style.display = 'none';
                        return [m.position.x, m.position.y, m.position.z];
                    }})()"""
                )
                obs_start_pos[o_i] = init_p

        if t >= scen["t_safety_env"] and "safety_env" not in done_events:
            done_events.add("safety_env")
            await cdp.eval_js(
                """(() => {
                    window.app.deselectPart();
                    window.app.viewport.detachGizmo();
                    const chk = document.getElementById('chk-show-safety-env');
                    if (chk) chk.checked = true;
                    window.stlManager.setSafetyEnvelopeVisible(true);
                    return true;
                })()"""
            )

        if t >= scen["t_scan_col"] and "scan_col" not in done_events:
            done_events.add("scan_col")
            await cdp.eval_js("window.trajectoryManager.checkTrajectoryCollisionsUI()")

        if t >= scen["t_auto_avoid"] and "auto_avoid" not in done_events:
            done_events.add("auto_avoid")
            await cdp.eval_js(
                """(async () => {
                    await window.trajectoryManager.autoAvoidObstacles();
                    await window.trajectoryManager.renderTrajectoryPreview3D();
                    return true;
                })()"""
            )

        if t >= t_sim2_click and "sim2_start" not in done_events:
            done_events.add("sim2_start")
            plan_data2 = await cdp.eval_js(
                """(async () => {
                    window.app.deselectPart();
                    window.app.viewport.detachGizmo();
                    const gbox = document.getElementById('generated-code-box');
                    if (gbox) gbox.style.display = 'none';
                    const btn = document.getElementById('btn-play-sim');
                    if (btn) btn.innerText = '⏹ Dừng Mô Phỏng';
                    window.app.toast('🛡 Đang mô phỏng cánh tay lượn né vật cản qua 5 trạm!', 'success', 2600);
                    const p = await window.trajectoryManager._fetchPlannedProgram(28);
                    return { segments: p.segments || [], waypoints: window.trajectoryManager.waypoints };
                })()"""
            )
            avoid_plan_segments = plan_data2["segments"]
            avoid_wps_snapshot = plan_data2["waypoints"]

        if t >= t_sim2_end and "sim2_end" not in done_events:
            done_events.add("sim2_end")
            await cdp.eval_js(
                """(() => {
                    const btn = document.getElementById('btn-play-sim');
                    if (btn) btn.innerText = '▶ Chạy Mô Phỏng';
                    document.querySelectorAll('.waypoint-card').forEach(el => el.classList.remove('active'));
                    window.app.toast('✅ Hoàn tất mô phỏng 5 điểm & né vật cản an toàn 100%!', 'success', 2500);
                    return true;
                })()"""
            )

        # 2. Continuous per-frame animation updates (simultaneous 6-joint motion, obstacle slide, camera & live cursor!)
        js_updates = []

        # Act 1 continuous multi-joint jogging (all 6 joints J1..J6 moving together!)
        for w_i, wp in enumerate(wps_cfg):
            if wp["t_jog0"] <= t <= wp["t_jog1"]:
                q_prev = [0, 0, 0, 0, 0, 0] if w_i == 0 else wps_cfg[w_i - 1]["q"]
                u_j = (t - wp["t_jog0"]) / max(0.05, (wp["t_jog1"] - wp["t_jog0"]))
                q_cur = lerp_joints(q_prev, wp["q"], u_j)
                js_updates.append(f"window.app.syncFromJoints({json.dumps(q_cur)});")

        # Act 2 continuous Simulation 1 playback (all 5 multi-joint waypoints)
        if (t_sim1_click + 0.04) <= t <= (t_sim1_end - 0.04) and initial_wps_snapshot:
            q_wp0 = initial_wps_snapshot[0]["joints"]
            t_ret = t_sim1_click + 0.52
            if t < t_ret:
                u_pre = (t - (t_sim1_click + 0.04)) / max(0.05, (t_ret - (t_sim1_click + 0.04)))
                q_cur = lerp_joints(wps_cfg[-1]["q"], q_wp0, u_pre)
                act_idx = 0
            else:
                u_sim = (t - t_ret) / max(0.1, ((t_sim1_end - 0.04) - t_ret))
                q_cur, act_idx = sample_planned_trajectory(initial_plan_segments, initial_wps_snapshot, u_sim)
            js_updates.append(
                f"""window.app.syncFromJoints({json.dumps(q_cur)});
                document.querySelectorAll('.waypoint-card').forEach((el, idx) => el.classList.toggle('active', idx === {act_idx}));
                const actEl1 = document.getElementById('wp-item-{act_idx}');
                if (actEl1) actEl1.scrollIntoView({{ block: 'nearest' }});"""
            )

        # Act 3 continuous obstacle slide-in & scaling
        for o_i, obs in enumerate(scen["obstacles"]):
            if o_i in obs_start_pos and obs["t_move0"] <= t <= obs["t_move1"] + 0.04:
                u_o = ease_in_out((t - obs["t_move0"]) / max(0.05, (obs["t_move1"] - obs["t_move0"])))
                p0 = obs_start_pos[o_i]
                p1 = obs["target_three_pos"]
                s1 = obs["target_three_scale"]
                px_o = p0[0] + (p1[0] - p0[0]) * u_o
                py_o = p0[1] + (p1[1] - p0[1]) * u_o
                pz_o = p0[2] + (p1[2] - p0[2]) * u_o
                sx_o = 1.0 + (s1[0] - 1.0) * u_o
                sy_o = 1.0 + (s1[1] - 1.0) * u_o
                sz_o = 1.0 + (s1[2] - 1.0) * u_o
                js_updates.append(
                    f"""(() => {{
                        const obj = window.stlManager.workcellObjects[{o_i}];
                        if (obj && obj.mesh) {{
                            obj.mesh.position.set({px_o:.2f}, {py_o:.2f}, {pz_o:.2f});
                            obj.mesh.scale.set({sx_o:.3f}, {sy_o:.3f}, {sz_o:.3f});
                            obj.mesh.updateMatrixWorld(true);
                        }}
                    }})();"""
                )

        # Act 4 continuous Simulation 2 playback (5 waypoints + RRT avoidance waypoints)
        if (t_sim2_click + 0.04) <= t <= (t_sim2_end - 0.04) and avoid_wps_snapshot:
            q_wp0 = avoid_wps_snapshot[0]["joints"]
            t_ret2 = t_sim2_click + 0.52
            if t < t_ret2:
                u_pre = (t - (t_sim2_click + 0.04)) / max(0.05, (t_ret2 - (t_sim2_click + 0.04)))
                q_cur = lerp_joints(wps_cfg[-1]["q"], q_wp0, u_pre)
                act_idx = 0
            else:
                u_sim2 = (t - t_ret2) / max(0.1, ((t_sim2_end - 0.04) - t_ret2))
                q_cur, act_idx = sample_planned_trajectory(avoid_plan_segments, avoid_wps_snapshot, u_sim2)
            js_updates.append(
                f"""window.app.syncFromJoints({json.dumps(q_cur)});
                document.querySelectorAll('.waypoint-card').forEach((el, idx) => el.classList.toggle('active', idx === {act_idx}));
                const actEl2 = document.getElementById('wp-item-{act_idx}');
                if (actEl2) actEl2.scrollIntoView({{ block: 'nearest' }});"""
            )

        # Camera + Live DOM Cursor update (camera MUST update BEFORE __updateLiveCursor so 3D->2D projection is exact!)
        az_base = 0.62
        az_sway = 0.13 * math.sin(2.0 * math.pi * (t / 25.0))
        if t >= 14.0:
            u_cam = ease_in_out(min(1.0, (t - 14.0) / 2.2))
            radius = 930.0 + 45.0 * u_cam
            cam_y = 525.0 + 80.0 * u_cam
        else:
            radius = 930.0
            cam_y = 525.0
        az = az_base + az_sway
        cam_x = 145.0 + radius * math.cos(az)
        cam_z = -35.0 + radius * math.sin(az)

        js_updates.append(
            f"""(() => {{
                const vp = window.app.viewport;
                if (vp && vp.camera && vp.controls) {{
                    vp.camera.position.set({cam_x:.2f}, {cam_y:.2f}, {cam_z:.2f});
                    vp.controls.target.set(150, 190, -35);
                    vp.controls.update();
                }}
                const tc = document.getElementById('toast-container');
                if (tc) {{
                    while (tc.children.length > 1) tc.removeChild(tc.firstElementChild);
                }}
                window.__updateLiveCursor({t:.4f});
            }})();"""
        )

        await cdp.eval_js("(() => {\n" + "\n".join(js_updates) + "\n})();")

        if preview_only and f_idx not in preview_frame_set:
            continue

        raw_img = await cdp.screenshot_pil()
        if raw_img.size != (W16, H16):
            raw_img = raw_img.resize((W16, H16), Image.Resampling.LANCZOS)

        frame_16x9 = draw_16x9_overlay(raw_img, t, scen["subtitles"])

        if preview_only:
            preview_captures.append((t, frame_16x9))
        else:
            proc_16x9.stdin.write(frame_16x9.tobytes())
            frame_9x16 = compose_9x16_tiktok_frame(raw_img, t, scen["tt_header"], scen["subtitles"])
            proc_9x16.stdin.write(frame_9x16.tobytes())
            if (f_idx + 1) % 150 == 0 or f_idx == TOTAL_FRAMES - 1:
                print(f"  [{key}] Frame {f_idx+1}/{TOTAL_FRAMES} ({(f_idx+1)/FPS:.1f}s) elapsed={time.time()-t_wall0:.1f}s", flush=True)

    if preview_only:
        os.makedirs(PREVIEW_DIR, exist_ok=True)
        cols = 4
        rows = math.ceil(len(preview_captures) / cols)
        tw, th = 640, 360
        grid16 = Image.new("RGB", (cols * tw, rows * th), (10, 14, 22))
        fnt_lbl = load_mono_font(20)
        for idx, (ts_val, im16) in enumerate(preview_captures):
            r, c = divmod(idx, cols)
            thumb = im16.resize((tw, th), Image.Resampling.LANCZOS)
            d_th = ImageDraw.Draw(thumb)
            d_th.rectangle([8, 8, 125, 36], fill=(0, 0, 0))
            d_th.text((14, 10), f"t={ts_val:.2f}s", fill=(56, 189, 248), font=fnt_lbl)
            grid16.paste(thumb, (c * tw, r * th))
        p16 = os.path.join(PREVIEW_DIR, f"{key}_clicks_preview.jpg")
        grid16.save(p16, quality=92)
        print(f"  [CLICK PREVIEW SAVED] {p16} ({len(preview_captures)} frames)", flush=True)
        return

    proc_16x9.stdin.close()
    proc_9x16.stdin.close()
    r16 = proc_16x9.wait()
    r9 = proc_9x16.wait()
    if r16 != 0 or r9 != 0:
        raise RuntimeError(f"FFmpeg exited with codes 16x9={r16}, 9x16={r9}")

    out16_p = os.path.join(OUT_DIR, scen["out_16x9"])
    out9_p = os.path.join(TIKTOK_DIR, scen["out_9x16"])
    print(
        f"  [DONE {key}] 16:9={os.path.getsize(out16_p)/(1024*1024):.2f}MB | "
        f"9:16={os.path.getsize(out9_p)/(1024*1024):.2f}MB in {time.time()-t_wall0:.1f}s",
        flush=True,
    )


async def async_main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--only", type=str, default="")
    args = parser.parse_args()

    backup_json = MODEL_JSON + ".bak_recording"
    shutil.copy2(MODEL_JSON, backup_json)
    proc = None
    cdp = None
    try:
        proc, cdp = await boot_lakrobo6_exe()
        for scen in SCENARIOS:
            if args.only and args.only.lower() not in scen["key"].lower():
                continue
            await record_scenario(cdp, scen, preview_only=args.preview)
    finally:
        if cdp:
            try:
                await cdp.close()
            except Exception:
                pass
        if proc:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                pass
        if os.path.exists(backup_json):
            shutil.move(backup_json, MODEL_JSON)
            print("[CLEANUP] Restored original lakrobo6_default model.json cleanly.", flush=True)


if __name__ == "__main__":
    asyncio.run(async_main())
