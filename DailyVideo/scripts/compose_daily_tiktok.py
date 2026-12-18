"""
Compose 4 TikTok-ready 9:16 vertical videos (1080x1920 @ 30fps, 22s-23s each)
from DailyVideo/ raw sources:
  - Loai 1 (bef1-1, bef1-2, aft1-1, aft1-2): Precision mechanical parts, gears, iris mechanism
      1. Loai1_V1_DungSaiCoKhi_23s.mp4       (23.0s)
      2. Loai1_V2_TuVanTrienKhaiDoAn_22s.mp4 (22.0s)
  - Loai 2 (bef2-1, bef2-2, aft2-1): Large flat panels, snap-fit enclosures & multi-printer farm speed
      3. Loai2_V1_VoMayKhoLonKhongVenh_23s.mp4 (23.0s)
      4. Loai2_V2_ChayTienDoFullBoDoAn_22s.mp4 (22.0s)

Usage:
  "C:\\Program Files\\FreeCAD 1.1\\bin\\python.exe" DailyVideo\\scripts\\compose_daily_tiktok.py [--preview]
"""
import os
import sys
import shutil
import glob
import time
import argparse
import subprocess
from PIL import Image, ImageDraw, ImageFont

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DAILY_DIR = os.path.dirname(SCRIPT_DIR)
OUT_DIR = os.path.join(DAILY_DIR, "output")
PREVIEW_DIR = os.path.join(OUT_DIR, "_preview")

WIDTH = 1080
HEIGHT = 1920
FPS = 30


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
    candidates = (
        [
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\calibrib.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\seguisb.ttf",
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
        ]
    )
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def load_mono_font(size):
    for p in [
        r"C:\Windows\Fonts\consolab.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
    ]:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


# Source crop presets on 720x1280 raw footage: (crop_w, crop_h, crop_x, crop_y)
# All keep exact 9:16 aspect ratio so scaling to 1080x1920 has zero distortion.
CROPS = {
    "bef1_printer": (558, 992, 68, 30),      # Zoom 1.29x onto Bambu Lab A1 & PEI plate, trimming floor tiles
    "bef1_tight":   (522, 928, 88, 52),      # Zoom 1.38x tighter onto toolhead & pink honeycomb infill
    "bef1_close":   (720, 1280, 0, 0),       # Full close-up frame of orange parts & Bambu toolhead
    "aft1_orange":  (684, 1216, 18, 20),     # Clean overhead framing of orange turret gear & housing
    "aft1_black":   (684, 1216, 18, 24),     # Clean overhead framing of black Z-block & Iris diaphragm
    "bef2_plate":   (486, 864, 104, 12),     # Zoom 1.48x onto Bambu Lab A1 printing large grey panel
    "bef2_tight":   (459, 816, 118, 24),     # Zoom 1.57x closer onto diagonal top-surface extrusion
    "bef2_farm_w":  (531, 944, 96, 8),       # Dual Bambu Lab A1 printers running in parallel (cuts empty floor)
    "bef2_farm_c":  (486, 864, 116, 18),     # Punch-in on both active printers in tandem
    "aft2_grey":    (594, 1056, 82, 220),    # Hides top background bag & frames grey panels + snap-fit cases
}


VIDEOS_SPEC = [
    {
        "id": "Loai1_V1_DungSaiCoKhi_23s",
        "out_name": "Loai1_V1_DungSaiCoKhi_23s.mp4",
        "clean_name": "Loai1_V1_DungSaiCoKhi_23s_Clean.mp4",
        "segments": [
            {
                "src": "aft1-1.mp4", "t0": 7.10, "t1": 8.95, "out_dur": 1.80,
                "crop": "aft1_orange", "zoom": (1.00, 1.04),
                "phase": "HOOK", "pill": "THỰC TẾ LẮP GHÉP · ĐỘ CHÍNH XÁC CAO",
                "badge": "IN 3D KỸ THUẬT · ĐỒ ÁN CƠ ĐIỆN TỬ",
                "title": "In Bánh Răng & Cụm Gá Chuẩn Dung Sai",
                "sub": "Lắp khớp ổ trục ngay lần đầu — không rơ lắc, không kẹt cơ cấu",
                "accent": (0, 224, 255, 255),
            },
            {
                "src": "bef1-2.mp4", "t0": 0.00, "t1": 1.50, "out_dur": 1.40,
                "crop": "bef1_close", "zoom": (1.00, 1.03),
                "phase": "BEF", "pill": "BEFORE · QUÁ TRÌNH IN 3D CẬN CẢNH",
                "badge": "IN 3D KỸ THUẬT · ĐỒ ÁN CƠ ĐIỆN TỬ",
                "title": "In Bánh Răng & Cụm Gá Chuẩn Dung Sai",
                "sub": "Lắp khớp ổ trục ngay lần đầu — không rơ lắc, không kẹt cơ cấu",
                "accent": (0, 224, 255, 255),
            },
            {
                "src": "bef1-2.mp4", "t0": 1.50, "t1": 6.65, "out_dur": 5.00,
                "crop": "bef1_close", "zoom": (1.03, 1.08),
                "phase": "BEF", "pill": "BEFORE · TỐI ƯU ĐƯỜNG CHẠY ĐẦU PHUN",
                "badge": "BƯỚC 1 · TƯ VẤN THÔNG SỐ KỸ THUẬT",
                "title": "Canh Hướng Đặt & Mật Độ Lõi Chịu Tải",
                "sub": "Tư vấn chọn nhựa, số lớp vách & vành brim chống vểnh chi tiết",
                "accent": (251, 146, 60, 255),
            },
            {
                "src": "bef1-1.mp4", "t0": 8.20, "t1": 13.55, "out_dur": 4.40,
                "crop": "bef1_printer", "zoom": (1.00, 1.06),
                "phase": "BEF", "pill": "BEFORE · ĐAN KẾT CẤU LÕI CHỊU LỰC",
                "badge": "BƯỚC 2 · GIA CÔNG TRÊN BAMBU LAB",
                "title": "Lõi Infill Đồng Nhất — Nhẹ Mà Cứng Vững",
                "sub": "Đảm bảo độ bền cơ học khi cụm cơ cấu chạy thử tải thực tế",
                "accent": (251, 146, 60, 255),
            },
            {
                "src": "aft1-1.mp4", "t0": 1.20, "t1": 7.05, "out_dur": 5.80,
                "crop": "aft1_orange", "zoom": (1.00, 1.05),
                "phase": "AFT", "pill": "AFTER · KIỂM TRA THÀNH PHẨM THỰC TẾ",
                "badge": "THÀNH PHẨM · ĐỘ CHÍNH XÁC CƠ KHÍ",
                "title": "Răng In Sắc Nét, Hốc Motor Vuông Vức",
                "sub": "Bù trừ co ngót nhựa ngay từ file CAD để bắt chuẩn ổ bi & servo",
                "accent": (52, 211, 153, 255),
                "flash_in": True,
            },
            {
                "src": "aft1-2.mp4", "t0": 1.50, "t1": 6.12, "out_dur": 4.60,
                "crop": "aft1_black", "zoom": (1.02, 1.07),
                "phase": "CTA", "pill": "NHẬN TƯ VẤN CAD · IN 3D · TRIỂN KHAI ĐỒ ÁN",
                "badge": "ĐỒNG HÀNH ĐỒ ÁN KỸ THUẬT & NCKH",
                "title": "Cần In Cơ Cấu Khó? Gửi File Mình Xem!",
                "sub": "Hỗ trợ rà soát bản vẽ 3D, tối ưu lắp ghép & in thực chiến",
                "accent": (0, 224, 255, 255),
            },
        ],
    },
    {
        "id": "Loai1_V2_TuVanTrienKhaiDoAn_22s",
        "out_name": "Loai1_V2_TuVanTrienKhaiDoAn_22s.mp4",
        "clean_name": "Loai1_V2_TuVanTrienKhaiDoAn_22s_Clean.mp4",
        "segments": [
            {
                "src": "aft1-2.mp4", "t0": 0.25, "t1": 2.10, "out_dur": 1.80,
                "crop": "aft1_black", "zoom": (1.00, 1.04),
                "phase": "HOOK", "pill": "CƠ CẤU CHÍNH XÁC · ĐỒ ÁN CƠ ĐIỆN TỬ",
                "badge": "TƯ VẤN & TRIỂN KHAI ĐỒ ÁN KỸ THUẬT",
                "title": "Từ Bản Vẽ 3D Ra Cơ Cấu Máy Chạy Thật",
                "sub": "Đừng chỉ in mô hình trưng bày — hãy tối ưu để lắp chạy mượt",
                "accent": (0, 224, 255, 255),
            },
            {
                "src": "aft1-2.mp4", "t0": 3.65, "t1": 5.55, "out_dur": 1.80,
                "crop": "aft1_black", "zoom": (1.04, 1.09),
                "phase": "HOOK", "pill": "CỤM LÁ KHẨU CƠ KHÍ & ĐẾ ĐÀN HỒI",
                "badge": "TƯ VẤN & TRIỂN KHAI ĐỒ ÁN KỸ THUẬT",
                "title": "Từ Bản Vẽ 3D Ra Cơ Cấu Máy Chạy Thật",
                "sub": "Đừng chỉ in mô hình trưng bày — hãy tối ưu để lắp chạy mượt",
                "accent": (0, 224, 255, 255),
            },
            {
                "src": "bef1-1.mp4", "t0": 0.40, "t1": 4.40, "out_dur": 2.40,
                "crop": "bef1_printer", "zoom": (1.00, 1.04),
                "phase": "BEF", "pill": "BEFORE · IN TỐC ĐỘ CAO CHUẨN KỸ THUẬT",
                "badge": "TƯ VẤN THIẾT KẾ CHO IN 3D (DFM)",
                "title": "Rà Soát File CAD Trước Khi Bấm Máy In",
                "sub": "Bắt lỗi vách mỏng, hụt lỗ bắt ốc & hướng thớ nhựa dễ gãy",
                "accent": (251, 146, 60, 255),
            },
            {
                "src": "bef1-1.mp4", "t0": 9.80, "t1": 13.55, "out_dur": 2.20,
                "crop": "bef1_tight", "zoom": (1.02, 1.06),
                "phase": "BEF", "pill": "BEFORE · KIỂM SOÁT LỚP IN & LÕI CHỊU TẢI",
                "badge": "TƯ VẤN THIẾT KẾ CHO IN 3D (DFM)",
                "title": "Rà Soát File CAD Trước Khi Bấm Máy In",
                "sub": "Bắt lỗi vách mỏng, hụt lỗ bắt ốc & hướng thớ nhựa dễ gãy",
                "accent": (251, 146, 60, 255),
            },
            {
                "src": "bef1-2.mp4", "t0": 0.15, "t1": 6.65, "out_dur": 4.60,
                "crop": "bef1_close", "zoom": (1.00, 1.07),
                "phase": "BEF", "pill": "BEFORE · GIA CÔNG ĐỒNG BỘ CẢ CỤM GÁ",
                "badge": "ĐỒNG BỘ DUNG SAI GIỮA CÁC TRỤC",
                "title": "Gom Cụm In Chuẩn Độ Đồng Tâm Lắp Ghép",
                "sub": "Bề mặt lớp in mịn đẹp, chân đế bám chắc không cong vênh",
                "accent": (251, 146, 60, 255),
            },
            {
                "src": "aft1-1.mp4", "t0": 0.25, "t1": 3.65, "out_dur": 3.20,
                "crop": "aft1_orange", "zoom": (1.00, 1.04),
                "phase": "AFT", "pill": "AFTER · THÀNH PHẨM SẠCH ĐẸP SẮC NÉT",
                "badge": "ĐỐI CHIẾU THÀNH PHẨM THỰC TẾ",
                "title": "Chi Tiết Chuẩn Xác — Lắp Không Cần Mài",
                "sub": "Tiết kiệm hàng chục giờ sửa lỗi cơ khí khi triển khai đồ án",
                "accent": (52, 211, 153, 255),
                "flash_in": True,
            },
            {
                "src": "aft1-1.mp4", "t0": 5.00, "t1": 7.00, "out_dur": 2.00,
                "crop": "aft1_orange", "zoom": (1.04, 1.06),
                "phase": "AFT", "pill": "AFTER · HỐC ĐỘNG CƠ & BẠC ĐẠN CHUẨN KHÍT",
                "badge": "ĐỐI CHIẾU THÀNH PHẨM THỰC TẾ",
                "title": "Chi Tiết Chuẩn Xác — Lắp Không Cần Mài",
                "sub": "Tiết kiệm hàng chục giờ sửa lỗi cơ khí khi triển khai đồ án",
                "accent": (52, 211, 153, 255),
            },
            {
                "src": "aft1-1.mp4", "t0": 7.05, "t1": 9.05, "out_dur": 2.00,
                "crop": "aft1_orange", "zoom": (1.02, 1.05),
                "phase": "CTA", "pill": "INBOX FILE 3D · TƯ VẤN & BÁO GIÁ NHANH",
                "badge": "NHẬN ĐỒ ÁN MÔN HỌC · TỐT NGHIỆP · R&D",
                "title": "Có Bản Vẽ Hoặc Ý Tưởng? Nhắn Mình Ngay!",
                "sub": "Tư vấn kết cấu 3D · In mẫu chính xác · Kịp tiến độ bảo vệ",
                "accent": (0, 224, 255, 255),
            },
            {
                "src": "aft1-2.mp4", "t0": 4.10, "t1": 6.15, "out_dur": 2.00,
                "crop": "aft1_black", "zoom": (1.03, 1.07),
                "phase": "CTA", "pill": "INBOX FILE 3D · TƯ VẤN & BÁO GIÁ NHANH",
                "badge": "NHẬN ĐỒ ÁN MÔN HỌC · TỐT NGHIỆP · R&D",
                "title": "Có Bản Vẽ Hoặc Ý Tưởng? Nhắn Mình Ngay!",
                "sub": "Tư vấn kết cấu 3D · In mẫu chính xác · Kịp tiến độ bảo vệ",
                "accent": (0, 224, 255, 255),
            },
        ],
    },
    {
        "id": "Loai2_V1_VoMayKhoLonKhongVenh_23s",
        "out_name": "Loai2_V1_VoMayKhoLonKhongVenh_23s.mp4",
        "clean_name": "Loai2_V1_VoMayKhoLonKhongVenh_23s_Clean.mp4",
        "segments": [
            {
                "src": "aft2-1.mp4", "t0": 0.55, "t1": 4.05, "out_dur": 3.50,
                "crop": "aft2_grey", "zoom": (1.00, 1.05),
                "phase": "HOOK", "pill": "THÀNH PHẨM VỎ MÁY & MẶT PANEL PHẲNG LÌ",
                "badge": "IN 3D KỸ THUẬT · KHUNG VỎ THIẾT BỊ",
                "title": "In Vỏ Máy & Panel Khổ Lớn Không Cong Vênh",
                "sub": "Giải quyết bài toán khó nhất khi hoàn thiện ngoại hình đồ án",
                "accent": (0, 224, 255, 255),
            },
            {
                "src": "bef2-1.mp4", "t0": 5.00, "t1": 140.00, "out_dur": 5.00,
                "crop": "bef2_plate", "zoom": (1.00, 1.06),
                "phase": "BEF", "pill": "BEFORE · QUÁ TRÌNH IN HYPERLAPSE 27×",
                "badge": "KIỂM SOÁT NHIỆT & ĐỘ BÁM BÀN PEI",
                "title": "Giữ Phẳng Tuyệt Đối Cả 4 Góc Tiết Diện Lớn",
                "sub": "Canh chuẩn tốc độ lớp đầu cho tấm chi tiết phủ gần kín bàn in",
                "accent": (251, 146, 60, 255),
            },
            {
                "src": "bef2-1.mp4", "t0": 165.00, "t1": 310.00, "out_dur": 5.30,
                "crop": "bef2_tight", "zoom": (1.00, 1.07),
                "phase": "BEF", "pill": "BEFORE · PHỦ MẶT TOP-SURFACE HYPERLAPSE 27×",
                "badge": "TINH CHỈNH BỀ MẶT NGOẠI QUAN",
                "title": "Mặt Phẳng Mịn Đều Như Vỏ Máy Công Nghiệp",
                "sub": "Nâng tầm thẩm mỹ mô hình — ghi điểm tối đa khi chấm đồ án",
                "accent": (251, 146, 60, 255),
            },
            {
                "src": "aft2-1.mp4", "t0": 4.20, "t1": 9.05, "out_dur": 4.80,
                "crop": "aft2_grey", "zoom": (1.01, 1.06),
                "phase": "AFT", "pill": "AFTER · HỆ NGÀM GÀI SNAP-FIT & TRỤ VÍT",
                "badge": "TƯ VẤN KẾT CẤU VỎ HỘP (ENCLOSURE)",
                "title": "Tích Hợp Sẵn Ngàm Khóa & Trụ Bắt Bo Mạch",
                "sub": "Tư vấn tách mảnh vỏ thông minh, dễ tháo lắp bảo trì linh kiện",
                "accent": (52, 211, 153, 255),
                "flash_in": True,
            },
            {
                "src": "aft2-1.mp4", "t0": 8.15, "t1": 10.22, "out_dur": 2.00,
                "crop": "aft2_grey", "zoom": (1.04, 1.07),
                "phase": "CTA", "pill": "TƯ VẤN CHIA VỎ CAD · IN 3D TRỌN BỘ ĐỒ ÁN",
                "badge": "HOÀN THIỆN SẢN PHẨM ĐỒ ÁN & PROTOTYPE",
                "title": "Cần Làm Vỏ Thiết Bị Đẹp Để Bảo Vệ?",
                "sub": "Gửi file 3D để được tư vấn chia vỏ, chọn nhựa & báo giá nhanh",
                "accent": (0, 224, 255, 255),
            },
            {
                "src": "aft2-1.mp4", "t0": 1.60, "t1": 4.00, "out_dur": 2.40,
                "crop": "aft2_grey", "zoom": (1.00, 1.04),
                "phase": "CTA", "pill": "TƯ VẤN CHIA VỎ CAD · IN 3D TRỌN BỘ ĐỒ ÁN",
                "badge": "HOÀN THIỆN SẢN PHẨM ĐỒ ÁN & PROTOTYPE",
                "title": "Cần Làm Vỏ Thiết Bị Đẹp Để Bảo Vệ?",
                "sub": "Gửi file 3D để được tư vấn chia vỏ, chọn nhựa & báo giá nhanh",
                "accent": (0, 224, 255, 255),
            },
        ],
    },
    {
        "id": "Loai2_V2_ChayTienDoFullBoDoAn_22s",
        "out_name": "Loai2_V2_ChayTienDoFullBoDoAn_22s.mp4",
        "clean_name": "Loai2_V2_ChayTienDoFullBoDoAn_22s_Clean.mp4",
        "segments": [
            {
                "src": "bef2-2.mp4", "t0": 10.00, "t1": 135.00, "out_dur": 4.20,
                "crop": "bef2_farm_w", "zoom": (1.00, 1.06),
                "phase": "HOOK", "pill": "DÀN MÁY IN 3D CHẠY SONG SONG · 30× SPEED",
                "badge": "CHẠY TIẾN ĐỘ ĐỒ ÁN · XƯỞNG IN 3D KỸ THUẬT",
                "title": "Sát Ngày Bảo Vệ Mà Bộ Vỏ Chưa In Xong?",
                "sub": "Hệ thống nhiều máy chạy đồng loạt — hoàn thiện full bộ cực nhanh",
                "accent": (0, 224, 255, 255),
            },
            {
                "src": "bef2-2.mp4", "t0": 170.00, "t1": 330.00, "out_dur": 4.20,
                "crop": "bef2_farm_c", "zoom": (1.00, 1.07),
                "phase": "BEF", "pill": "BEFORE · TĂNG TỐC SẢN XUẤT HYPERLAPSE 38×",
                "badge": "CHIA CỤM GIA CÔNG SONG SONG",
                "title": "Rút Ngắn Thời Gian Chờ Cho Đồ Án Lớn",
                "sub": "Không còn cảnh đợi in từng mảnh lẻ làm trễ tiến độ hàn mạch",
                "accent": (251, 146, 60, 255),
            },
            {
                "src": "bef2-1.mp4", "t0": 180.00, "t1": 312.00, "out_dur": 4.40,
                "crop": "bef2_plate", "zoom": (1.01, 1.07),
                "phase": "BEF", "pill": "BEFORE · HOÀN THIỆN MẶT HỘP HYPERLAPSE 30×",
                "badge": "KIỂM SOÁT CHẤT LƯỢNG TỪNG MẺ IN",
                "title": "Nhanh Nhưng Chuẩn Từng Khe Rãnh Kỹ Thuật",
                "sub": "Đảm bảo đồng màu, phẳng phiu và chuẩn dung sai giữa các nắp vỏ",
                "accent": (251, 146, 60, 255),
            },
            {
                "src": "aft2-1.mp4", "t0": 0.90, "t1": 3.70, "out_dur": 2.80,
                "crop": "aft2_grey", "zoom": (1.00, 1.04),
                "phase": "AFT", "pill": "AFTER · MẶT PANEL RÃNH TRƯỢT SẮC NÉT",
                "badge": "BÀN GIAO TRỌN BỘ KHUNG VỎ THỰC TẾ",
                "title": "Full Bộ Cứng Cáp — Nhận Về Sẵn Sàng Ráp Máy",
                "sub": "Khe trượt thẳng tắp, vấu gài chắc chắn, bề mặt sạch bavia",
                "accent": (52, 211, 153, 255),
                "flash_in": True,
            },
            {
                "src": "aft2-1.mp4", "t0": 4.50, "t1": 6.70, "out_dur": 2.20,
                "crop": "aft2_grey", "zoom": (1.03, 1.06),
                "phase": "AFT", "pill": "AFTER · NGÀM KHÓA & TRỤ ĐỊNH VỊ ĐỒNG BỘ",
                "badge": "BÀN GIAO TRỌN BỘ KHUNG VỎ THỰC TẾ",
                "title": "Full Bộ Cứng Cáp — Nhận Về Sẵn Sàng Ráp Máy",
                "sub": "Khe trượt thẳng tắp, vấu gài chắc chắn, bề mặt sạch bavia",
                "accent": (52, 211, 153, 255),
            },
            {
                "src": "aft2-1.mp4", "t0": 6.00, "t1": 10.22, "out_dur": 4.20,
                "crop": "aft2_grey", "zoom": (1.00, 1.05),
                "phase": "CTA", "pill": "GỬI FILE BÁO TIẾN ĐỘ NGAY · HỖ TRỢ GẤP ĐỒ ÁN",
                "badge": "ĐỒNG HÀNH ĐỒ ÁN MÔN HỌC · TỐT NGHIỆP · NCKH",
                "title": "Gửi File 3D Ngay — Tư Vấn & Báo Tiến Độ Liền!",
                "sub": "Đồng hành từ tối ưu thiết kế CAD đến bộ sản phẩm hoàn chỉnh",
                "accent": (0, 224, 255, 255),
            },
        ],
    },
]


HUD_H = 445


def build_top_scrim():
    """Precompute a smooth dark gradient scrim at top (y=0..445) so top HUD pops cleanly."""
    scrim = Image.new("RGBA", (WIDTH, HUD_H), (0, 0, 0, 0))
    px = scrim.load()
    for y in range(HUD_H):
        t = y / float(HUD_H)
        alpha = int(218 * ((1.0 - t) ** 1.55))
        for x in range(WIDTH):
            px[x, y] = (8, 12, 22, alpha)
    return scrim


TOP_SCRIM = build_top_scrim()
FONT_BADGE = load_mono_font(22)
FONT_PILL = load_font(22, bold=True)


def fit_font(draw, text, base_size, min_size, max_w, bold=False):
    sz = base_size
    while sz > min_size:
        fnt = load_font(sz, bold=bold)
        tb = draw.textbbox((0, 0), text, font=fnt)
        if (tb[2] - tb[0]) <= max_w:
            return fnt
        sz -= 2
    return load_font(min_size, bold=bold)


def render_hud_card(badge_text, title_text, sub_text, pill_text, phase, accent_rgba, progress_val):
    """Render static+progress HUD RGBA layer onto a transparent 1080x1920 canvas."""
    overlay = TOP_SCRIM.copy()
    draw = ImageDraw.Draw(overlay)

    card_x0, card_y0, card_x1, card_y1 = 48, 136, WIDTH - 48, 340
    draw.rounded_rectangle(
        [card_x0, card_y0, card_x1, card_y1],
        radius=22,
        fill=(12, 19, 33, 232),
        outline=(accent_rgba[0], accent_rgba[1], accent_rgba[2], 155),
        width=2,
    )
    draw.rounded_rectangle(
        [card_x0, card_y0 + 18, card_x0 + 9, card_y1 - 18],
        radius=4,
        fill=accent_rgba,
    )

    max_text_w = (card_x1 - card_x0) - 58
    f_title = fit_font(draw, title_text, 41, 27, max_text_w, bold=True)
    f_sub = fit_font(draw, sub_text, 26, 18, max_text_w, bold=False)

    draw.text((card_x0 + 30, card_y0 + 18), badge_text, font=FONT_BADGE, fill=accent_rgba)
    draw.text((card_x0 + 30, card_y0 + 54), title_text, font=f_title, fill=(248, 250, 255, 255))
    draw.text((card_x0 + 30, card_y0 + 118), sub_text, font=f_sub, fill=(182, 199, 224, 255))

    # Progress bar inside card bottom
    px0, px1 = card_x0 + 30, card_x1 - 30
    py0, py1 = card_y1 - 16, card_y1 - 9
    draw.rounded_rectangle([px0, py0, px1, py1], radius=3, fill=(32, 46, 70, 210))
    pw = int((px1 - px0) * max(0.03, min(1.0, progress_val)))
    draw.rounded_rectangle([px0, py0, px0 + pw, py1], radius=3, fill=accent_rgba)

    # Phase status pill tucked directly below card (y=354..400), leaving y=405..1920 100% open!
    pill_y0, pill_y1 = 354, 400
    tb_p = draw.textbbox((0, 0), pill_text, font=FONT_PILL)
    pill_w = (tb_p[2] - tb_p[0]) + 54
    pill_x0 = card_x0
    pill_x1 = min(WIDTH - 48, pill_x0 + pill_w)

    if phase == "BEF":
        dot_col = (251, 146, 60, 255)
    elif phase == "AFT":
        dot_col = (52, 211, 153, 255)
    else:
        dot_col = (0, 224, 255, 255)

    draw.rounded_rectangle(
        [pill_x0, pill_y0, pill_x1, pill_y1],
        radius=23,
        fill=(12, 19, 33, 222),
        outline=(dot_col[0], dot_col[1], dot_col[2], 165),
        width=2,
    )
    draw.ellipse([pill_x0 + 16, pill_y0 + 16, pill_x0 + 28, pill_y0 + 28], fill=dot_col)
    draw.text((pill_x0 + 38, pill_y0 + 8), pill_text, font=FONT_PILL, fill=(240, 246, 255, 255))

    return overlay


def extract_segment_frames(src_path, t0, t1, n_frames, crop_key, zoom_pair):
    """Decode exact n_frames from [t0, t1] with crop, color polish, and smooth zoom."""
    cw, ch, cx, cy = CROPS[crop_key]
    src_dur = max(0.1, t1 - t0)
    # Oversample slightly in fps filter so we always get >= n_frames smoothly
    target_fps = (n_frames + 2) / src_dur
    # Decode slightly higher res when zooming so dynamic zoom stays razor sharp
    z0, z1 = zoom_pair
    max_z = max(z0, z1)
    dec_w = int(round(WIDTH * max_z / 2.0)) * 2
    dec_h = int(round(HEIGHT * max_z / 2.0)) * 2

    vf = (
        f"fps={target_fps:.6f},"
        f"crop={cw}:{ch}:{cx}:{cy},"
        f"scale={dec_w}:{dec_h}:flags=lanczos,"
        f"eq=contrast=1.05:saturation=1.08:brightness=0.01,"
        f"unsharp=3:3:0.42:3:3:0.0"
    )
    cmd = [
        FFMPEG_EXE,
        "-ss", f"{t0:.3f}",
        "-t", f"{src_dur:.3f}",
        "-i", src_path,
        "-vf", vf,
        "-frames:v", str(n_frames),
        "-f", "rawvideo",
        "-pix_fmt", "rgb24",
        "-",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    raw = proc.stdout.read()
    proc.wait()

    frame_bytes = dec_w * dec_h * 3
    got = len(raw) // frame_bytes
    if got == 0:
        raise RuntimeError(f"No frames decoded from {src_path} [{t0}..{t1}]")

    raw_imgs = [
        Image.frombytes("RGB", (dec_w, dec_h), raw[i * frame_bytes : (i + 1) * frame_bytes])
        for i in range(got)
    ]
    while len(raw_imgs) < n_frames:
        raw_imgs.append(raw_imgs[-1])
    raw_imgs = raw_imgs[:n_frames]

    out = []
    for idx, im in enumerate(raw_imgs):
        t = idx / float(max(1, n_frames - 1))
        z = z0 + (z1 - z0) * t
        if abs(z - max_z) < 1e-4 and dec_w == WIDTH and dec_h == HEIGHT:
            out.append(im)
        else:
            win_w = dec_w / z
            win_h = dec_h / z
            # Note: im is already scaled by max_z relative to 1080x1920; adjust so z=1.0 uses full frame and z=max_z crops 1080x1920!
            win_w = WIDTH * (max_z / z)
            win_h = HEIGHT * (max_z / z)
            x0 = (dec_w - win_w) * 0.5
            y0 = (dec_h - win_h) * 0.5
            cropped = im.crop((x0, y0, x0 + win_w, y0 + win_h))
            if cropped.size != (WIDTH, HEIGHT):
                cropped = cropped.resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)
            out.append(cropped)
    return out


def build_audio_track(segments, out_wav):
    """Build a natural, click-free workshop ASMR audio track matching the video timeline."""
    inputs = []
    filter_parts = []
    for idx, seg in enumerate(segments):
        src_path = os.path.join(DAILY_DIR, seg["src"])
        dur = seg["out_dur"]
        # Use real-time 1.0x ambient slice from t0 so hyperlapse clips sound natural, not squeaky
        inputs.extend(["-ss", f"{seg['t0']:.3f}", "-t", f"{dur:.3f}", "-i", src_path])
        vol = "1.35" if seg["src"].startswith("aft") else "0.85"
        fade_out_st = max(0.0, dur - 0.06)
        filter_parts.append(
            f"[{idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,"
            f"highpass=f=85,volume={vol},"
            f"afade=t=in:st=0:d=0.05,afade=t=out:st={fade_out_st:.3f}:d=0.05,"
            f"apad=whole_dur={dur:.4f},atrim=0:{dur:.4f},asetpts=PTS-STARTPTS[a{idx}]"
        )

    total_dur = sum(s["out_dur"] for s in segments)
    concat_in = "".join(f"[a{i}]" for i in range(len(segments)))
    end_fade_st = max(0.0, total_dur - 0.45)
    filter_complex = (
        ";".join(filter_parts)
        + f";{concat_in}concat=n={len(segments)}:v=0:a=1,"
        + f"alimiter=limit=0.82,afade=t=out:st={end_fade_st:.3f}:d=0.45[aout]"
    )
    cmd = [
        FFMPEG_EXE, "-y",
        *inputs,
        "-filter_complex", filter_complex,
        "-map", "[aout]",
        "-c:a", "pcm_s16le",
        out_wav,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"Audio mix failed: {res.stderr[-500:]}")


def apply_hud_to_frame(raw_rgb, hud_rgba):
    """Composite 1080x445 top HUD strip onto a 1080x1920 RGB frame (4.3x faster & 4.3x less RAM)."""
    out = raw_rgb.copy()
    top_rgba = out.crop((0, 0, WIDTH, HUD_H)).convert("RGBA")
    comp_top = Image.alpha_composite(top_rgba, hud_rgba).convert("RGB")
    out.paste(comp_top, (0, 0))
    return out


def render_video(spec, preview_only=False):
    t_start = time.time()
    vid_id = spec["id"]
    segments = spec["segments"]
    print(f"\n=== Processing {vid_id} ===", flush=True)

    if preview_only:
        os.makedirs(PREVIEW_DIR, exist_ok=True)
        seg_previews = []
        total_n = sum(int(round(s["out_dur"] * FPS)) for s in segments)
        for seg in segments:
            src_path = os.path.join(DAILY_DIR, seg["src"])
            n_fr = int(round(seg["out_dur"] * FPS))
            fr = extract_segment_frames(src_path, seg["t0"], seg["t1"], 3, seg["crop"], seg["zoom"])
            seg_previews.append((seg, fr[1], n_fr))

        cols = len(seg_previews)
        tw, th = 360, 640
        sheet = Image.new("RGB", (cols * tw, th), (10, 14, 22))
        acc_fr = 0
        for idx, (seg, sample_fr, n_fr) in enumerate(seg_previews):
            prog = (acc_fr + n_fr * 0.5) / float(total_n)
            acc_fr += n_fr
            hud = render_hud_card(
                seg["badge"], seg["title"], seg["sub"], seg["pill"],
                seg["phase"], seg["accent"], prog,
            )
            comp = apply_hud_to_frame(sample_fr, hud)
            sheet.paste(comp.resize((tw, th), Image.Resampling.LANCZOS), (idx * tw, 0))
        p_path = os.path.join(PREVIEW_DIR, f"{vid_id}_preview.jpg")
        sheet.save(p_path, quality=90)
        print(f"  [PREVIEW SAVED] {p_path}", flush=True)
        return

    os.makedirs(OUT_DIR, exist_ok=True)
    clean_dir = os.path.join(OUT_DIR, "Clean_NoText")
    os.makedirs(clean_dir, exist_ok=True)
    wav_path = os.path.join(OUT_DIR, f"_{vid_id}_temp.wav")
    build_audio_track(segments, wav_path)

    out_mp4 = os.path.join(OUT_DIR, spec["out_name"])
    clean_mp4 = os.path.join(clean_dir, spec["clean_name"])

    def spawn_encoder(target_mp4):
        return subprocess.Popen(
            [
                FFMPEG_EXE, "-y",
                "-loglevel", "error",
                "-f", "rawvideo",
                "-pix_fmt", "rgb24",
                "-s", f"{WIDTH}x{HEIGHT}",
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

    proc = spawn_encoder(out_mp4)
    proc_clean = spawn_encoder(clean_mp4)

    total_frames = sum(int(round(s["out_dur"] * FPS)) for s in segments)
    card_x0, card_x1, card_y1 = 48, WIDTH - 48, 340
    px0, px1 = card_x0 + 30, card_x1 - 30
    py0, py1 = card_y1 - 16, card_y1 - 9
    flash_img = Image.new("RGB", (WIDTH, HEIGHT), (210, 250, 245))

    written_frames = 0

    def emit_frame(raw_fr, seg, hud_base):
        nonlocal written_frames
        proc_clean.stdin.write(raw_fr.tobytes())
        hud_frame = hud_base.copy()
        dr = ImageDraw.Draw(hud_frame)
        prog = (written_frames + 1) / float(total_frames)
        pw = int((px1 - px0) * max(0.03, min(1.0, prog)))
        dr.rounded_rectangle([px0, py0, px0 + pw, py1], radius=3, fill=seg["accent"])
        comp = apply_hud_to_frame(raw_fr, hud_frame)
        proc.stdin.write(comp.tobytes())
        written_frames += 1

    # Stream segment-by-segment holding at most a 2-frame tail so peak RAM stays < 300 MB!
    prev_tail = []  # list of (frame, seg, hud_base)
    for s_idx, seg in enumerate(segments):
        src_path = os.path.join(DAILY_DIR, seg["src"])
        n_fr = int(round(seg["out_dur"] * FPS))
        print(f"  Seg {s_idx+1}/{len(segments)}: {seg['src']} [{seg['t0']}s..{seg['t1']}s] -> {seg['out_dur']}s ({n_fr} fr)", flush=True)
        fr_list = extract_segment_frames(src_path, seg["t0"], seg["t1"], n_fr, seg["crop"], seg["zoom"])
        hud_base = render_hud_card(
            seg["badge"], seg["title"], seg["sub"], seg["pill"],
            seg["phase"], seg["accent"], 0.03,
        )

        if prev_tail:
            if seg.get("flash_in"):
                if len(prev_tail) >= 2:
                    prev_tail[-2] = (Image.blend(prev_tail[-2][0], flash_img, 0.14), prev_tail[-2][1], prev_tail[-2][2])
                prev_tail[-1] = (Image.blend(prev_tail[-1][0], flash_img, 0.30), prev_tail[-1][1], prev_tail[-1][2])
                if len(fr_list) >= 1:
                    fr_list[0] = Image.blend(fr_list[0], flash_img, 0.42)
                if len(fr_list) >= 2:
                    fr_list[1] = Image.blend(fr_list[1], flash_img, 0.24)
                if len(fr_list) >= 3:
                    fr_list[2] = Image.blend(fr_list[2], flash_img, 0.10)
            else:
                p_last = prev_tail[-1][0]
                c_first = fr_list[0]
                prev_tail[-1] = (Image.blend(p_last, c_first, 0.33), prev_tail[-1][1], prev_tail[-1][2])
                fr_list[0] = Image.blend(p_last, c_first, 0.67)

            for t_fr, t_seg, t_hud in prev_tail:
                emit_frame(t_fr, t_seg, t_hud)
            prev_tail = []

        if s_idx < len(segments) - 1 and len(fr_list) > 2:
            for fr in fr_list[:-2]:
                emit_frame(fr, seg, hud_base)
            prev_tail = [(fr_list[-2], seg, hud_base), (fr_list[-1], seg, hud_base)]
        else:
            for fr in fr_list:
                emit_frame(fr, seg, hud_base)
        del fr_list

    for t_fr, t_seg, t_hud in prev_tail:
        emit_frame(t_fr, t_seg, t_hud)

    proc.stdin.close()
    proc_clean.stdin.close()
    ret = proc.wait()
    ret_clean = proc_clean.wait()
    if os.path.exists(wav_path):
        os.remove(wav_path)
    if ret != 0:
        raise RuntimeError(f"FFmpeg encode failed for {vid_id} (code {ret})")
    if ret_clean != 0:
        raise RuntimeError(f"FFmpeg clean encode failed for {vid_id} (code {ret_clean})")

    sz_mb = os.path.getsize(out_mp4) / (1024 * 1024)
    sz_cl = os.path.getsize(clean_mp4) / (1024 * 1024)
    print(f"  [DONE] {out_mp4} ({written_frames / FPS:.1f}s, {sz_mb:.2f} MB) + Clean ({sz_cl:.2f} MB) in {time.time() - t_start:.1f}s", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true", help="Render quick preview strips only")
    parser.add_argument("--only", type=str, default="", help="Substring filter on video ID")
    args = parser.parse_args()

    for spec in VIDEOS_SPEC:
        if args.only and args.only.lower() not in spec["id"].lower():
            continue
        render_video(spec, preview_only=args.preview)


if __name__ == "__main__":
    main()
