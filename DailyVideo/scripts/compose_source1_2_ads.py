"""
Compose 4 TikTok/Reels 9:16 vertical ad videos (1080x1920 @ 30fps, 22s-23.5s each)
from DailyVideo/Source1 and DailyVideo/Source2:
  - Source 1 (2 videos):
      1. Source1_V1_VoHopChuL_BoGoc_23s.mp4        (23.2s)
      2. Source1_V2_GiaCongVoMay_SnapFit_22s.mp4   (22.2s)
  - Source 2 (2 videos):
      3. Source2_V1_VoOpCoKhi_TruBatVit_23s.mp4    (23.0s)
      4. Source2_V2_InTronBo_VoHopNapPhang_22s.mp4 (22.4s)

Clean & Direct Style (no motion effects, no synthesized sound effects):
  - Clean straight cuts on core-value clips (all dead/blurry/cluttered footage removed)
  - Static 9:16 framing scaled cleanly via Lanczos to 1080x1920 (no zoom/pan/speed-ramp/whip/flash/reticles)
  - Clean static Top HUD Card + Status Pill
  - Natural original 3D-printer workshop ambient audio (no synthetic whoosh/impact SFX)

Usage:
  python DailyVideo\scripts\compose_source1_2_ads.py [--preview] [--only SUBSTR]
"""
import os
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
HUD_H = 435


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


CLIPS = {
    # Source 1 (Large L-shaped curved industrial enclosure with snap-fit tabs)
    "s1_08": r"Source1\2aoborkb984tpjdccgnnkcv4mk9cjkspqcj1iwkm8.mp4",
    "s1_09": r"Source1\2aoborkb99zkx5fcnvuxwp9w1ogdgjbuwnbzs58c9.mp4",
    "s1_10": r"Source1\2aoborkb9cx3h2xnixyp88jxbk3ygllz3mmjbxs010.mp4",
    "s1_11": r"Source1\2aoborkb9fh70lhfxzb0krvhuf6xepgdgxzrsw5y11.mp4",
    "s1_12": r"Source1\2aoborkb9gw5mp7r6y3oxhltycprdxax1vhhpgrw12.mp4",
    "s1_13": r"Source1\2aoborkb9looxqd8eujbj5irtzwhdpnvnculk71613.mp4",
    "s1_14": r"Source1\2aoborkb9n4wlqr3aiq5nt0royhj1dvtwrr0hh5k14.mp4",
    # Source 2 (Curved U-channel mechanical housing w/ screw bosses + large flat cover plate)
    "s2_15": r"Source2\2aoborkb9oyxzdgbtw6ac020597rdmb5fglyx0uq15.mp4",
    "s2_16": r"Source2\2aoborkb9qjbskxsful8dkwwrxct16krz9apdzbq16.mp4",
    "s2_17": r"Source2\2aoborkb9y18iujjvkodjkptpi9fjcvdlkzvhzc017.mp4",
    "s2_18": r"Source2\2aoborkb9azap1boktih4j1ltqaccx6x42you0wq18.mp4",
    "s2_19": r"Source2\2aoborkb9c0it2dldzdeizx65yur3yg3xdmzcaky19.mp4",
    "s2_20": r"Source2\2aoborkb9fctz8ex3osz59urszhxynswltdydyse20.mp4",
    "s2_21": r"Source2\2aoborkb9hhqmouq23qovkts3anvusmqziiwfo6y21.mp4",
    "s2_22": r"Source2\2aoborkb9iqz6s1hbwujwobtm9o4kauscyvpvoe822.mp4",
}

# Verified 9:16 crop regions on 720x1280 raw footage: (cw, ch, cx, cy)
CROPS = {
    "s1_08_bed":    (576, 1024, 96, 90),
    "s1_09_infill": (576, 1024, 96, 80),
    "s1_10_snap":   (684, 1216, 18, 32),
    "s1_11_wall":   (648, 1152, 36, 40),
    "s1_12_done":   (648, 1152, 24, 48),
    "s1_13_peel":   (594, 1056, 90, 40),
    "s1_14_hand":   (648, 1152, 48, 28),

    "s2_15_init":   (594, 1056, 63, 96),
    "s2_16_dual":   (594, 1056, 63, 100),
    "s2_17_grid":   (648, 1152, 36, 64),
    "s2_18_boss":   (666, 1184, 27, 48),
    "s2_19_bed":    (648, 1152, 36, 64),
    "s2_20_peel":   (576, 1024, 84, 20),
    "s2_21_curve":  (540, 960, 18, 152),
    "s2_22_plate":  (630, 1120, 45, 28),
}


VIDEOS_SPEC = [
    # =========================================================================
    # SOURCE 1 - VIDEO 1 (23.2s): Large L-Shaped Curved Industrial Enclosure
    # =========================================================================
    {
        "id": "Source1_V1_VoHopChuL_BoGoc_23s",
        "out_name": "Source1_V1_VoHopChuL_BoGoc_23s.mp4",
        "clean_name": "Source1_V1_VoHopChuL_BoGoc_23s_Clean.mp4",
        "segments": [
            {
                "clip": "s1_14", "t0": 1.15, "t1": 3.45, "out_dur": 2.20,
                "crop": "s1_14_hand",
                "phase": "HOOK", "pill": "THÀNH PHẨM VỎ HỘP CHỮ L · ÁNH XÁM KIM LOẠI",
                "badge": "DỊCH VỤ IN 3D KỸ THUẬT · VỎ HỘP & CƠ KHÍ",
                "title": "In Vỏ Hộp Chữ L Khổ Lớn Không Cong Vênh",
                "sub": "Góc bo liền khối, vách phẳng căng & tích hợp sẵn ngàm lắp ghép",
                "accent": (0, 224, 255, 255),
            },
            {
                "clip": "s1_13", "t0": 0.75, "t1": 2.55, "out_dur": 1.60,
                "crop": "s1_13_peel",
                "phase": "HOOK", "pill": "BÓC TẤM TỪ PEI · ĐÁY PHẲNG LÌ NHƯ KHUÔN ĐÚC",
                "badge": "DỊCH VỤ IN 3D KỸ THUẬT · VỎ HỘP & CƠ KHÍ",
                "title": "In Vỏ Hộp Chữ L Khổ Lớn Không Cong Vênh",
                "sub": "Góc bo liền khối, vách phẳng căng & tích hợp sẵn ngàm lắp ghép",
                "accent": (0, 224, 255, 255),
            },
            {
                "clip": "s1_08", "t0": 1.00, "t1": 14.80, "out_dur": 3.60,
                "crop": "s1_08_bed",
                "phase": "BEF", "pill": "QUÁ TRÌNH IN · TRẢI LỚP ĐÁY BÁM KÍN BÀN PEI",
                "badge": "BƯỚC 1 · KIỂM SOÁT CHỐNG CO RÚT NHIỆT",
                "title": "Giữ Phẳng Tuyệt Đối Tiết Diện Phủ Kín Bàn",
                "sub": "Canh chuẩn nhiệt bàn & lớp đầu để 4 góc vỏ hộp không vểnh mép",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s1_09", "t0": 0.35, "t1": 8.85, "out_dur": 3.40,
                "crop": "s1_09_infill",
                "phase": "BEF", "pill": "QUÁ TRÌNH IN · ĐAN KẾT CẤU LÕI CHỊU LỰC",
                "badge": "BƯỚC 2 · TỐI ƯU ĐỘ CỨNG VỮNG CƠ HỌC",
                "title": "Vách Hộp Mỏng Nhẹ Nhưng Chịu Tải Cực Tốt",
                "sub": "Đan lõi đều tăm tắp giúp vỏ máy chống móp & chịu rung động",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s1_10", "t0": 3.30, "t1": 12.15, "out_dur": 3.60,
                "crop": "s1_10_snap",
                "phase": "BEF", "pill": "CẬN CẢNH · ĐÙN VẤU GÀI SNAP-FIT NGUYÊN KHỐI",
                "badge": "BƯỚC 3 · LÀ MỊN MẶT PHẲNG & NGÀM KHÓA",
                "title": "Bề Mặt Top-Surface Mịn Đều Không Lộ Vân",
                "sub": "Đúc liền hàng ngàm gài quanh viền để sập khít với nắp vỏ đối ứng",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s1_11", "t0": 0.50, "t1": 13.60, "out_dur": 3.60,
                "crop": "s1_11_wall",
                "phase": "BEF", "pill": "QUÁ TRÌNH IN · NUÔI VÁCH ĐỨNG & GÓC BO CONG",
                "badge": "BƯỚC 4 · GIA CÔNG VÁCH CAO KHÔNG RUNG SỌC",
                "title": "Vách Đứng Thẳng Tắp · Đường Bo Mượt Liền Mạch",
                "sub": "Đảm bảo chuẩn vuông góc 90° cho các cụm vỏ thiết bị công nghiệp",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s1_12", "t0": 0.20, "t1": 3.95, "out_dur": 2.50,
                "crop": "s1_12_done",
                "phase": "AFT", "pill": "THÀNH PHẨM · KIỂM TRA CHI TIẾT VỪA HOÀN THIỆN",
                "badge": "THÀNH PHẨM THỰC TẾ · CHUẨN NGOẠI QUAN",
                "title": "Sắc Nét Từng Ngàm Gài — Lắp Ráp Ăn Ngay",
                "sub": "Nâng tầm thẩm mỹ cho máy móc, thiết bị điện tử & sản phẩm R&D",
                "accent": (52, 211, 153, 255),
            },
            {
                "clip": "s1_14", "t0": 3.45, "t1": 5.65, "out_dur": 2.70,
                "crop": "s1_14_hand",
                "phase": "CTA", "pill": "NHẬN IN 3D VỎ HỘP · ĐỒ GÁ · CHI TIẾT MÁY",
                "badge": "GỬI FILE STEP / STL · BÁO GIÁ & TIẾN ĐỘ NHANH",
                "title": "Cần Gia Công Vỏ Thiết Bị? Nhắn Mình Ngay!",
                "sub": "Tư vấn chia vỏ, tối ưu ngàm lắp ghép & in 3D chất lượng cao",
                "accent": (0, 224, 255, 255),
            },
        ],
    },

    # =========================================================================
    # SOURCE 1 - VIDEO 2 (22.2s): Snap-Fit Enclosure & Custom Equipment Housing
    # =========================================================================
    {
        "id": "Source1_V2_GiaCongVoMay_SnapFit_22s",
        "out_name": "Source1_V2_GiaCongVoMay_SnapFit_22s.mp4",
        "clean_name": "Source1_V2_GiaCongVoMay_SnapFit_22s_Clean.mp4",
        "segments": [
            {
                "clip": "s1_12", "t0": 0.15, "t1": 4.25, "out_dur": 2.30,
                "crop": "s1_12_done",
                "phase": "HOOK", "pill": "VỎ MÁY IN 3D · ĐẸP NHƯ VỎ NHỰA CÔNG NGHIỆP",
                "badge": "GIA CÔNG VỎ HỘP ĐIỆN TỬ & CƠ KHÍ THEO YÊU CẦU",
                "title": "Làm Vỏ Máy Đơn Chiếc Không Tốn Tiền Khuôn",
                "sub": "Giải pháp tối ưu cho nguyên mẫu Prototype, tủ điều khiển & đồ gá",
                "accent": (0, 224, 255, 255),
            },
            {
                "clip": "s1_14", "t0": 0.65, "t1": 2.65, "out_dur": 2.00,
                "crop": "s1_14_hand",
                "phase": "HOOK", "pill": "KẾT CẤU NGUYÊN KHỐI · CỨNG VỮNG TRÊN TAY",
                "badge": "GIA CÔNG VỎ HỘP ĐIỆN TỬ & CƠ KHÍ THEO YÊU CẦU",
                "title": "Làm Vỏ Máy Đơn Chiếc Không Tốn Tiền Khuôn",
                "sub": "Giải pháp tối ưu cho nguyên mẫu Prototype, tủ điều khiển & đồ gá",
                "accent": (0, 224, 255, 255),
            },
            {
                "clip": "s1_10", "t0": 3.15, "t1": 12.10, "out_dur": 3.50,
                "crop": "s1_10_snap",
                "phase": "BEF", "pill": "ĐÙN CHÍNH XÁC HỆ NGÀM GÀI & RÃNH ĐỊNH VỊ",
                "badge": "TỐI ƯU KẾT CẤU LẮP GHÉP (SNAP-FIT & LUGS)",
                "title": "Tích Hợp Ngàm Khóa Ngay Trên Thành Vỏ",
                "sub": "Giảm tối đa ốc vít lộ ra ngoài — tháo lắp bảo trì mạch cực gọn",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s1_08", "t0": 3.00, "t1": 16.30, "out_dur": 2.10,
                "crop": "s1_08_bed",
                "phase": "BEF", "pill": "BAMBU LAB TỐC ĐỘ CAO · KHỔ BÀN LỚN",
                "badge": "ĐỒNG BỘ VẬT LIỆU & ĐỘ DÀY VÁCH CHỊU TẢI",
                "title": "Chạy Mượt Các Mảnh Vỏ Tiết Diện Rộng",
                "sub": "Kiểm soát độ co ngót nhựa để các mảnh vỏ ghép khít không hở sáng",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s1_09", "t0": 1.20, "t1": 8.90, "out_dur": 2.10,
                "crop": "s1_09_infill",
                "phase": "BEF", "pill": "LÕI CHỊU LỰC ĐỒNG ĐỀU · CHỐNG BIẾN DẠNG",
                "badge": "ĐỒNG BỘ VẬT LIỆU & ĐỘ DÀY VÁCH CHỊU TẢI",
                "title": "Chạy Mượt Các Mảnh Vỏ Tiết Diện Rộng",
                "sub": "Kiểm soát độ co ngót nhựa để các mảnh vỏ ghép khít không hở sáng",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s1_11", "t0": 1.60, "t1": 13.85, "out_dur": 3.90,
                "crop": "s1_11_wall",
                "phase": "BEF", "pill": "HOÀN THIỆN VÁCH ĐỨNG & GÓC LƯỢN THẨM MỸ",
                "badge": "BỀ MẶT XÁM BẠC SẠCH ĐẸP · KHÔNG BAVIA",
                "title": "Đường Lớp Mịn Khít — Sẵn Sàng Lắp Lên Máy",
                "sub": "Không tốn công chà nhám thủ công, tiết kiệm thời gian ra mẫu",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s1_13", "t0": 0.35, "t1": 2.95, "out_dur": 2.50,
                "crop": "s1_13_peel",
                "phase": "AFT", "pill": "THÀNH PHẨM · TÁCH KHỎI BÀN TỪ NHẸ NHÀNG",
                "badge": "BÀN GIAO THÀNH PHẨM CHUẨN KÍCH THƯỚC CAD",
                "title": "Chuẩn Dung Sai — Bắt Khớp Mọi Cụm Khung",
                "sub": "Nhận gia công từ 1 chi tiết lẻ đến trọn bộ vỏ máy hoàn chỉnh",
                "accent": (52, 211, 153, 255),
            },
            {
                "clip": "s1_14", "t0": 2.00, "t1": 5.65, "out_dur": 3.80,
                "crop": "s1_14_hand",
                "phase": "CTA", "pill": "INBOX BẢN VẼ 3D · TƯ VẤN VẬT LIỆU & BÁO GIÁ",
                "badge": "XƯỞNG IN 3D CƠ KHÍ · VỎ THIẾT BỊ · R&D",
                "title": "Có File 3D Hoặc Mẫu Cần In? Gửi Mình Xem!",
                "sub": "Hỗ trợ rà soát kết cấu chịu lực & giao hàng nhanh toàn quốc",
                "accent": (0, 224, 255, 255),
            },
        ],
    },

    # =========================================================================
    # SOURCE 2 - VIDEO 1 (23.0s): Mechanical Curved Housing & Precision Screw Bosses
    # =========================================================================
    {
        "id": "Source2_V1_VoOpCoKhi_TruBatVit_23s",
        "out_name": "Source2_V1_VoOpCoKhi_TruBatVit_23s.mp4",
        "clean_name": "Source2_V1_VoOpCoKhi_TruBatVit_23s_Clean.mp4",
        "segments": [
            {
                "clip": "s2_21", "t0": 0.90, "t1": 3.55, "out_dur": 2.60,
                "crop": "s2_21_curve",
                "phase": "HOOK", "pill": "VỎ ỐP CƠ KHÍ BO CONG & HỆ TRỤ BẮT VÍT",
                "badge": "IN 3D CHI TIẾT CƠ KHÍ · VỎ HỘP KỸ THUẬT",
                "title": "In Trụ Bắt Ốc & Vách Máng Cong Cực Sắc Nét",
                "sub": "Trụ vít cứng chắc không tét lớp — vặn ốc ăn ngay lần đầu",
                "accent": (0, 224, 255, 255),
            },
            {
                "clip": "s2_16", "t0": 0.15, "t1": 2.75, "out_dur": 1.50,
                "crop": "s2_16_dual",
                "phase": "BEF", "pill": "ĐỊNH VỊ LỚP ĐẦU & VÀNH BRIM CHỐNG NHẤC GÓC",
                "badge": "BƯỚC 1 · THIẾT LẬP THÔNG SỐ GIA CÔNG CƠ KHÍ",
                "title": "Bám Chắc Bàn PEI Ngay Từ Đường Nhựa Đầu",
                "sub": "Giữ ổn định biên dạng cong dài trong suốt quá trình đùn tốc độ cao",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s2_16", "t0": 6.55, "t1": 8.25, "out_dur": 1.30,
                "crop": "s2_16_dual",
                "phase": "BEF", "pill": "BỐ TRÍ KHOA HỌC CẢ CỤM CHI TIẾT TRÊN BÀN",
                "badge": "BƯỚC 1 · THIẾT LẬP THÔNG SỐ GIA CÔNG CƠ KHÍ",
                "title": "Bám Chắc Bàn PEI Ngay Từ Đường Nhựa Đầu",
                "sub": "Giữ ổn định biên dạng cong dài trong suốt quá trình đùn tốc độ cao",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s2_17", "t0": 0.10, "t1": 2.35, "out_dur": 1.60,
                "crop": "s2_17_grid",
                "phase": "BEF", "pill": "CHỪA LỖ VÍT ĐỊNH VỊ XUYÊN SUỐT TỪ LỚP ĐÁY",
                "badge": "BƯỚC 2 · ĐAN LƯỚI LÕI & TĂNG CỨNG CHÂN VÍT",
                "title": "Lỗ Bắt Bu-Lông Tròn Đều · Thành Vách Dày Dặn",
                "sub": "Tăng số vòng perimeter quanh lỗ ốc để siết lực không biến dạng",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s2_17", "t0": 8.00, "t1": 10.85, "out_dur": 2.00,
                "crop": "s2_17_grid",
                "phase": "BEF", "pill": "LƯỚI INFILL VUÔNG VỨC · CHỐNG VÕNG MẶT LỚN",
                "badge": "BƯỚC 2 · ĐAN LƯỚI LÕI & TĂNG CỨNG CHÂN VÍT",
                "title": "Lỗ Bắt Bu-Lông Tròn Đều · Thành Vách Dày Dặn",
                "sub": "Tăng số vòng perimeter quanh lỗ ốc để siết lực không biến dạng",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s2_18", "t0": 0.20, "t1": 8.45, "out_dur": 5.00,
                "crop": "s2_18_boss",
                "phase": "BEF", "pill": "CẬN CẢNH · ĐÙN TRỤ VÍT & THÀNH MÁNG CONG",
                "badge": "BƯỚC 3 · KIỂM SOÁT RETRACTION SẠCH TƠ NHỰA",
                "title": "Trụ Đứng Nhỏ Vẫn Sắc Cạnh, Không Kéo Tơ",
                "sub": "Lòng vỏ máng láng mịn, sẵn sàng gá bo mạch & cụm cơ cấu chuyển động",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s2_19", "t0": 0.05, "t1": 1.65, "out_dur": 1.50,
                "crop": "s2_19_bed",
                "phase": "AFT", "pill": "THÀNH PHẨM · CẬN CẢNH HỆ TRỤ VÍT TRÊN BÀN IN",
                "badge": "THÀNH PHẨM RA LÒ · ĐỘ HOÀN THIỆN CAO",
                "title": "Chuẩn Từng Hốc Gá — Sạch Đẹp Không Cần Gọt",
                "sub": "Bóc khỏi tấm từ PEI nhẹ nhàng, giữ nguyên độ phẳng chuẩn xác",
                "accent": (52, 211, 153, 255),
            },
            {
                "clip": "s2_20", "t0": 5.75, "t1": 6.85, "out_dur": 1.10,
                "crop": "s2_20_peel",
                "phase": "AFT", "pill": "TÁCH CHI TIẾT KHỎI ĐẾ TỪ TRONG 1 CHẠM",
                "badge": "THÀNH PHẨM RA LÒ · ĐỘ HOÀN THIỆN CAO",
                "title": "Chuẩn Từng Hốc Gá — Sạch Đẹp Không Cần Gọt",
                "sub": "Bóc khỏi tấm từ PEI nhẹ nhàng, giữ nguyên độ phẳng chuẩn xác",
                "accent": (52, 211, 153, 255),
            },
            {
                "clip": "s2_22", "t0": 0.40, "t1": 3.20, "out_dur": 2.80,
                "crop": "s2_22_plate",
                "phase": "AFT", "pill": "MẶT NẮP PHẲNG LÌ · ĐỒNG MÀU XÁM KIM LOẠI",
                "badge": "ĐỒNG BỘ CẢ NẮP ĐẬY LẪN THÂN VỎ CƠ KHÍ",
                "title": "Phẳng Căng 4 Góc — Khớp Lỗ Ốc Tuyệt Đối",
                "sub": "Đáp ứng tiêu chuẩn khắt khe cho vỏ máy, jig gá & thiết bị tự động",
                "accent": (52, 211, 153, 255),
            },
            {
                "clip": "s2_21", "t0": 3.55, "t1": 5.75, "out_dur": 2.20,
                "crop": "s2_21_curve",
                "phase": "CTA", "pill": "NHẬN GIA CÔNG IN 3D CƠ KHÍ & VỎ THIẾT BỊ",
                "badge": "TƯ VẤN KỸ THUẬT · BÁO GIÁ NHANH TRONG NGÀY",
                "title": "Gửi File CAD / STEP Để Mình In Mẫu Ngay!",
                "sub": "Hỗ trợ tối ưu dung sai trụ vít, chọn nhựa chịu lực & giao tận nơi",
                "accent": (0, 224, 255, 255),
            },
            {
                "clip": "s2_19", "t0": 3.05, "t1": 4.55, "out_dur": 1.40,
                "crop": "s2_19_bed",
                "phase": "CTA", "pill": "NHẬN GIA CÔNG IN 3D CƠ KHÍ & VỎ THIẾT BỊ",
                "badge": "TƯ VẤN KỸ THUẬT · BÁO GIÁ NHANH TRONG NGÀY",
                "title": "Gửi File CAD / STEP Để Mình In Mẫu Ngay!",
                "sub": "Hỗ trợ tối ưu dung sai trụ vít, chọn nhựa chịu lực & giao tận nơi",
                "accent": (0, 224, 255, 255),
            },
        ],
    },

    # =========================================================================
    # SOURCE 2 - VIDEO 2 (22.4s): Batch Printing Full Enclosure Kit & 4-Printer Farm
    # =========================================================================
    {
        "id": "Source2_V2_InTronBo_VoHopNapPhang_22s",
        "out_name": "Source2_V2_InTronBo_VoHopNapPhang_22s.mp4",
        "clean_name": "Source2_V2_InTronBo_VoHopNapPhang_22s_Clean.mp4",
        "segments": [
            {
                "clip": "s2_22", "t0": 1.55, "t1": 4.55, "out_dur": 2.50,
                "crop": "s2_22_plate",
                "phase": "HOOK", "pill": "DÀN 4 MÁY BAMBU LAB · CHẠY FULL BỘ VỎ MÁY",
                "badge": "XƯỞNG IN 3D CÔNG NGHIỆP · CHẠY LẺ & LÔ NHỎ",
                "title": "In Trọn Bộ Thân Vỏ & Mặt Nắp Lấy Nhanh",
                "sub": "Đồng bộ màu sắc, phẳng mịn sắc nét cho dự án cơ điện tử & IoT",
                "accent": (0, 224, 255, 255),
            },
            {
                "clip": "s2_19", "t0": 2.95, "t1": 4.65, "out_dur": 1.80,
                "crop": "s2_19_bed",
                "phase": "HOOK", "pill": "GOM CỤM NẮP PHẲNG + VỎ CONG TRÊN 1 MẺ IN",
                "badge": "XƯỞNG IN 3D CÔNG NGHIỆP · CHẠY LẺ & LÔ NHỎ",
                "title": "In Trọn Bộ Thân Vỏ & Mặt Nắp Lấy Nhanh",
                "sub": "Đồng bộ màu sắc, phẳng mịn sắc nét cho dự án cơ điện tử & IoT",
                "accent": (0, 224, 255, 255),
            },
            {
                "clip": "s2_15", "t0": 0.40, "t1": 6.60, "out_dur": 1.50,
                "crop": "s2_15_init",
                "phase": "BEF", "pill": "QUÁ TRÌNH IN · TRẢI NỀN CHUẨN KÍCH THƯỚC",
                "badge": "TỐI ƯU BỐ CỤC BÀN IN & TIẾT KIỆM CHI PHÍ",
                "title": "Gom Nhiều Chi Tiết — Đồng Nhất Độ Co Ngót",
                "sub": "Giúp nắp đậy và thân hộp khớp chuẩn từng tâm lỗ vít lắp ráp",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s2_17", "t0": 7.90, "t1": 11.10, "out_dur": 1.90,
                "crop": "s2_17_grid",
                "phase": "BEF", "pill": "KẾT CẤU LƯỚI PHẲNG · CHỐNG CONG NẮP LỚN",
                "badge": "TỐI ƯU BỐ CỤC BÀN IN & TIẾT KIỆM CHI PHÍ",
                "title": "Gom Nhiều Chi Tiết — Đồng Nhất Độ Co Ngót",
                "sub": "Giúp nắp đậy và thân hộp khớp chuẩn từng tâm lỗ vít lắp ráp",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s2_18", "t0": 1.40, "t1": 8.45, "out_dur": 3.10,
                "crop": "s2_18_boss",
                "phase": "BEF", "pill": "GIA CÔNG VỎ HỘP & HỆ TRỤ ĐỊNH VỊ",
                "badge": "ĐỘ CHÍNH XÁC LẶP LẠI CAO TRÊN DÀN MÁY",
                "title": "Chạy Tốc Độ Cao Mà Vách In Vẫn Mịn Đều",
                "sub": "Đảm bảo tiến độ gấp cho khách làm máy, đồ án & sản phẩm thương mại",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s2_18", "t0": 10.35, "t1": 13.35, "out_dur": 1.50,
                "crop": "s2_18_boss",
                "phase": "BEF", "pill": "GÓC NGHIÊNG · ĐƯỜNG BO THÀNH HỘP SẮC NÉT",
                "badge": "ĐỘ CHÍNH XÁC LẶP LẠI CAO TRÊN DÀN MÁY",
                "title": "Chạy Tốc Độ Cao Mà Vách In Vẫn Mịn Đều",
                "sub": "Đảm bảo tiến độ gấp cho khách làm máy, đồ án & sản phẩm thương mại",
                "accent": (251, 146, 60, 255),
            },
            {
                "clip": "s2_20", "t0": 0.95, "t1": 2.15, "out_dur": 1.10,
                "crop": "s2_20_peel",
                "phase": "AFT", "pill": "THÀNH PHẨM · UỐN NHẸ TẤM TỪ BÓC TRỌN BỘ VỎ",
                "badge": "RA LÒ CẶP ĐÔI THÂN VỎ & TẤM NẮP PHẲNG",
                "title": "Bóc Liên Tiếp 2 Mảnh — Sạch Bavia, Chuẩn Khít",
                "sub": "Nhận hàng về chỉ việc đặt mạch, bắt ốc là hoàn thiện thiết bị",
                "accent": (52, 211, 153, 255),
            },
            {
                "clip": "s2_20", "t0": 5.75, "t1": 6.80, "out_dur": 1.00,
                "crop": "s2_20_peel",
                "phase": "AFT", "pill": "MẢNH 1 · THÂN VỎ MÁNG CONG CƠ KHÍ",
                "badge": "RA LÒ CẶP ĐÔI THÂN VỎ & TẤM NẮP PHẲNG",
                "title": "Bóc Liên Tiếp 2 Mảnh — Sạch Bavia, Chuẩn Khít",
                "sub": "Nhận hàng về chỉ việc đặt mạch, bắt ốc là hoàn thiện thiết bị",
                "accent": (52, 211, 153, 255),
            },
            {
                "clip": "s2_20", "t0": 8.15, "t1": 9.55, "out_dur": 1.10,
                "crop": "s2_20_peel",
                "phase": "AFT", "pill": "MẢNH 2 · TẤM MẶT NẮP PHẲNG LỚN",
                "badge": "RA LÒ CẶP ĐÔI THÂN VỎ & TẤM NẮP PHẲNG",
                "title": "Bóc Liên Tiếp 2 Mảnh — Sạch Bavia, Chuẩn Khít",
                "sub": "Nhận hàng về chỉ việc đặt mạch, bắt ốc là hoàn thiện thiết bị",
                "accent": (52, 211, 153, 255),
            },
            {
                "clip": "s2_21", "t0": 0.45, "t1": 3.75, "out_dur": 3.20,
                "crop": "s2_21_curve",
                "phase": "AFT", "pill": "KIỂM TRA CHI TIẾT · TRỤ BẮT VÍT & TAI GÀI",
                "badge": "CHẤT LƯỢNG ĐỒNG ĐỀU TỪ MẪU LẺ ĐẾN LÔ NHỎ",
                "title": "Độ Bền Cơ Học Cao · Ngoại Hình Chuyên Nghiệp",
                "sub": "Đa dạng vật liệu kỹ thuật phù hợp môi trường làm việc thực tế",
                "accent": (52, 211, 153, 255),
            },
            {
                "clip": "s2_22", "t0": 0.15, "t1": 1.65, "out_dur": 1.50,
                "crop": "s2_22_plate",
                "phase": "CTA", "pill": "GỬI FILE BÁO GIÁ LIỀN · DÀN MÁY SẴN SÀNG CHẠY",
                "badge": "ĐỐI TÁC IN 3D CƠ KHÍ · VỎ HỘP · ĐỒ ÁN & R&D",
                "title": "Cần In Bộ Vỏ Hay Chi Tiết Máy? Inbox Ngay!",
                "sub": "Tư vấn tối ưu file 3D miễn phí — chạy nhanh kịp mọi deadline",
                "accent": (0, 224, 255, 255),
            },
            {
                "clip": "s2_21", "t0": 3.80, "t1": 5.75, "out_dur": 2.20,
                "crop": "s2_21_curve",
                "phase": "CTA", "pill": "GỬI FILE BÁO GIÁ LIỀN · DÀN MÁY SẴN SÀNG CHẠY",
                "badge": "ĐỐI TÁC IN 3D CƠ KHÍ · VỎ HỘP · ĐỒ ÁN & R&D",
                "title": "Cần In Bộ Vỏ Hay Chi Tiết Máy? Inbox Ngay!",
                "sub": "Tư vấn tối ưu file 3D miễn phí — chạy nhanh kịp mọi deadline",
                "accent": (0, 224, 255, 255),
            },
        ],
    },
]


def build_top_scrim():
    scrim = Image.new("RGBA", (WIDTH, HUD_H), (0, 0, 0, 0))
    px = scrim.load()
    for y in range(HUD_H):
        t = y / float(HUD_H)
        alpha = int(216 * ((1.0 - t) ** 1.55))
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


def render_static_hud_base(seg):
    """Render clean static Top HUD card + status pill (no slide/sheen/pulse motion effects)."""
    overlay = TOP_SCRIM.copy()
    draw = ImageDraw.Draw(overlay)
    accent = seg["accent"]

    card_x0, card_y0, card_x1, card_y1 = 48, 134, WIDTH - 48, 338
    draw.rounded_rectangle(
        [card_x0, card_y0, card_x1, card_y1],
        radius=22,
        fill=(12, 19, 33, 232),
        outline=(accent[0], accent[1], accent[2], 155),
        width=2,
    )
    draw.rounded_rectangle(
        [card_x0, card_y0 + 18, card_x0 + 9, card_y1 - 18],
        radius=4,
        fill=accent,
    )

    max_text_w = (card_x1 - card_x0) - 58
    f_title = fit_font(draw, seg["title"], 41, 27, max_text_w, bold=True)
    f_sub = fit_font(draw, seg["sub"], 26, 18, max_text_w, bold=False)

    draw.text((card_x0 + 30, card_y0 + 18), seg["badge"], font=FONT_BADGE, fill=accent)
    draw.text((card_x0 + 30, card_y0 + 54), seg["title"], font=f_title, fill=(248, 250, 255, 255))
    draw.text((card_x0 + 30, card_y0 + 118), seg["sub"], font=f_sub, fill=(182, 199, 224, 255))

    # Empty progress track inside bottom of card
    px0, px1 = card_x0 + 30, card_x1 - 30
    py0, py1 = card_y1 - 16, card_y1 - 9
    draw.rounded_rectangle([px0, py0, px1, py1], radius=3, fill=(32, 46, 70, 210))

    # Static status pill directly below card
    pill_y0, pill_y1 = 352, 398
    tb_p = draw.textbbox((0, 0), seg["pill"], font=FONT_PILL)
    pill_w = (tb_p[2] - tb_p[0]) + 54
    pill_x0 = card_x0
    pill_x1 = min(WIDTH - 48, pill_x0 + pill_w)

    phase = seg["phase"]
    if phase == "BEF":
        dot_col = (251, 146, 60, 255)
    elif phase == "AFT":
        dot_col = (52, 211, 153, 255)
    else:
        dot_col = (0, 224, 255, 255)

    draw.rounded_rectangle(
        [pill_x0, pill_y0, pill_x1, pill_y1],
        radius=23,
        fill=(12, 19, 33, 224),
        outline=(dot_col[0], dot_col[1], dot_col[2], 165),
        width=2,
    )
    draw.ellipse([pill_x0 + 16, pill_y0 + 17, pill_x0 + 28, pill_y0 + 29], fill=dot_col)
    draw.text((pill_x0 + 38, pill_y0 + 8), seg["pill"], font=FONT_PILL, fill=(240, 246, 255, 255))

    return overlay


def apply_hud_to_frame(raw_rgb, hud_rgba):
    out = raw_rgb.copy()
    top_rgba = out.crop((0, 0, WIDTH, HUD_H)).convert("RGBA")
    comp_top = Image.alpha_composite(top_rgba, hud_rgba).convert("RGB")
    out.paste(comp_top, (0, 0))
    return out


def extract_segment_frames_static(src_path, t0, t1, n_frames, crop_key):
    """
    Decode exact n_frames uniformly across [t0, t1] with static 9:16 crop
    and native FFmpeg Lanczos scaling to 1080x1920 (no zoom/pan/speed-ramp warp).
    """
    cw, ch, cx, cy = CROPS[crop_key]
    src_dur = max(0.12, t1 - t0)
    target_fps = (n_frames + 2) / src_dur

    vf = (
        f"fps={target_fps:.6f},"
        f"crop={cw}:{ch}:{cx}:{cy},"
        f"scale={WIDTH}:{HEIGHT}:flags=lanczos,"
        f"eq=contrast=1.05:saturation=1.08:brightness=0.01,"
        f"unsharp=3:3:0.40:3:3:0.0"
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

    frame_bytes = WIDTH * HEIGHT * 3
    got = len(raw) // frame_bytes
    if got == 0:
        raise RuntimeError(f"No frames decoded from {src_path} [{t0}..{t1}]")

    imgs = [
        Image.frombytes("RGB", (WIDTH, HEIGHT), raw[i * frame_bytes : (i + 1) * frame_bytes])
        for i in range(got)
    ]
    while len(imgs) < n_frames:
        imgs.append(imgs[-1])
    return imgs[:n_frames]


def build_natural_audio_track(segments, out_wav):
    """Concatenate ONLY natural original workshop ambient audio slices (zero synthesized sound effects)."""
    inputs = []
    filter_parts = []
    for idx, seg in enumerate(segments):
        src_path = os.path.join(DAILY_DIR, CLIPS[seg["clip"]])
        dur = seg["out_dur"]
        inputs.extend(["-ss", f"{seg['t0']:.3f}", "-t", f"{dur:.3f}", "-i", src_path])
        vol = "1.10" if seg["phase"] in ("HOOK", "AFT", "CTA") else "0.85"
        fade_out_st = max(0.0, dur - 0.05)
        filter_parts.append(
            f"[{idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,"
            f"highpass=f=85,volume={vol},"
            f"afade=t=in:st=0:d=0.04,afade=t=out:st={fade_out_st:.3f}:d=0.04,"
            f"apad=whole_dur={dur:.4f},atrim=0:{dur:.4f},asetpts=PTS-STARTPTS[a{idx}]"
        )

    total_dur = sum(s["out_dur"] for s in segments)
    concat_in = "".join(f"[a{i}]" for i in range(len(segments)))
    end_fade_st = max(0.0, total_dur - 0.40)
    filter_complex = (
        ";".join(filter_parts)
        + f";{concat_in}concat=n={len(segments)}:v=0:a=1,"
        + f"alimiter=limit=0.84,afade=t=out:st={end_fade_st:.3f}:d=0.40[aout]"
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


def render_video(spec, preview_only=False):
    t_start = time.time()
    vid_id = spec["id"]
    segments = spec["segments"]
    print(f"\n=== Processing {vid_id} ===", flush=True)

    card_x0, card_x1, card_y1 = 48, WIDTH - 48, 338
    px0, px1 = card_x0 + 30, card_x1 - 30
    py0, py1 = card_y1 - 16, card_y1 - 9

    if preview_only:
        os.makedirs(PREVIEW_DIR, exist_ok=True)
        seg_previews = []
        total_n = sum(int(round(s["out_dur"] * FPS)) for s in segments)
        for seg in segments:
            src_path = os.path.join(DAILY_DIR, CLIPS[seg["clip"]])
            n_fr = int(round(seg["out_dur"] * FPS))
            fr = extract_segment_frames_static(src_path, seg["t0"], seg["t1"], 3, seg["crop"])
            seg_previews.append((seg, fr[1], n_fr))

        cols = len(seg_previews)
        tw, th = 324, 576
        sheet = Image.new("RGB", (cols * tw, th), (10, 14, 22))
        acc_fr = 0
        for idx, (seg, sample_fr, n_fr) in enumerate(seg_previews):
            prog = (acc_fr + n_fr * 0.5) / float(total_n)
            acc_fr += n_fr
            hud = render_static_hud_base(seg)
            dr = ImageDraw.Draw(hud)
            pw = int((px1 - px0) * max(0.03, min(1.0, prog)))
            dr.rounded_rectangle([px0, py0, px0 + pw, py1], radius=3, fill=seg["accent"])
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
    build_natural_audio_track(segments, wav_path)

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
    written_frames = 0

    for s_idx, seg in enumerate(segments):
        src_path = os.path.join(DAILY_DIR, CLIPS[seg["clip"]])
        n_fr = int(round(seg["out_dur"] * FPS))
        print(
            f"  Seg {s_idx+1:02d}/{len(segments):02d}: {seg['clip']} [{seg['t0']:.2f}s..{seg['t1']:.2f}s] -> {seg['out_dur']:.2f}s ({n_fr} fr)",
            flush=True,
        )
        fr_list = extract_segment_frames_static(src_path, seg["t0"], seg["t1"], n_fr, seg["crop"])
        hud_base = render_static_hud_base(seg)

        for raw_fr in fr_list:
            proc_clean.stdin.write(raw_fr.tobytes())
            hud_frame = hud_base.copy()
            dr = ImageDraw.Draw(hud_frame)
            prog = (written_frames + 1) / float(total_frames)
            pw = int((px1 - px0) * max(0.03, min(1.0, prog)))
            dr.rounded_rectangle([px0, py0, px0 + pw, py1], radius=3, fill=seg["accent"])
            comp = apply_hud_to_frame(raw_fr, hud_frame)
            proc.stdin.write(comp.tobytes())
            written_frames += 1

        del fr_list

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
    print(
        f"  [DONE] {out_mp4} ({written_frames / FPS:.1f}s, {sz_mb:.2f} MB) "
        f"+ Clean ({sz_cl:.2f} MB) in {time.time() - t_start:.1f}s",
        flush=True,
    )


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
