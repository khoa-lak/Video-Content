# Quy Trình Sản Xuất Video CAD 3D & Trailer Tự Động (`Video-Content`)

Tài liệu chuẩn hóa quy trình dựng loạt video CAD 3D & Trailer thực tế cho các dự án trong thư mục `Video-Content`.

---

## 0. Quy Tắc Tổ Chức Thư Mục Dự Án

- **Mỗi dự án là một thư mục riêng nằm trực tiếp trong `Video-Content/`**, ví dụ:
  ```text
  Video-Content/
  ├── WORKFLOW.md                  <- Tài liệu quy trình chung này
  ├── ScopeX-Video/                <- Dự án 1 (đã hoàn thành)
  │   ├── ScopeX-Grantry.FCStd
  │   ├── scripts/
  │   └── output/
  └── <Ten-Du-An-Moi>/             <- Dự án tiếp theo (tạo folder riêng tại đây)
      ├── <Model>.FCStd
      ├── <anh-va-video-thuc-te>
      ├── scripts/
      └── output/
  ```
- Khi bắt đầu dự án mới, tạo một thư mục riêng `Video-Content/<Ten-Du-An-Moi>/`, copy bộ `scripts/` từ dự án mẫu (như `ScopeX-Video/scripts/`) vào và tùy biến theo source của dự án mới.

---

## 1. Yêu Cầu Đầu Vào (Source)

1. **File CAD 3D:** Định dạng FreeCAD `.FCStd` (chia sẵn các cụm `App::Part` theo từng module lắp ráp).
2. **Tư liệu thực tế (cho Trailer, nếu có):**
   - Ảnh chụp quá trình chế tạo / lắp ráp.
   - Video quay thực tế (in 3D, gia công CNC, chạy thử...).
3. **Môi trường chạy:**
   - **FreeCAD 1.1+ Python:** `C:\Program Files\FreeCAD 1.1\bin\python.exe` (tích hợp sẵn `FreeCAD`, `FreeCADGui`, `Part`, `PySide6`, `PIL`).
   - **FFmpeg:** Cài qua `python -m pip install imageio-ffmpeg` (các script tự động tìm `ffmpeg` trong `PATH` hoặc `imageio_ffmpeg`).

---

## 2. Bộ Script Chuẩn Trong Mỗi Dự Án (`scripts/`)

- `extract_all_modules.py`: Trích xuất toàn bộ chi tiết từ `.FCStd` ra file `.brep` theo không gian thế giới (`world-space`), đồng thời phân tích trục đùn chính, biên dạng `OuterWire`/`InnerWires` và tọa độ lỗ khoan, lưu vào `all_manifest.json`.
- `cad_feature_engine.py`: Tạo chuỗi **9 bước dựng hình CAD** cho mỗi part (*Datum/Workplane → Sketch 2D → Đùn khối chính → Sketch phụ → Đùn gờ/bậc → Gân tăng cứng/Vát cạnh → Khoét hốc/rãnh → Khoan loạt lỗ → Kiểm tra lưới Wireframe → Hoàn thiện*).
- `episodes_config.py`: Cấu hình danh sách các tập (module lọc, part chính `showcase`, góc nhìn Isometric `ISO_EL = 35.2643897°`, `iso_az = 45.0°`, chuyển động kiểm tra trục `motion`).
- `render_episode.py`: Render từng tập 30 giây (900 frames @ 30fps, 1080×1920) trực tiếp qua pipe RGB24 vào FFmpeg. Hỗ trợ `--preview` để xuất nhanh vài ảnh kiểm tra trước khi render full.
- `render_all_10_episodes.py`: Chạy song song 4 luồng FreeCAD để render đồng loạt cả 10 tập.
- `render_trailer.py`: Render video Trailer 3D CAD 25 giây (Isometric toàn cảnh từ khung đế → toàn bộ các module → X-Ray 3 trục → Hero CTA).
- `compose_challenge_trailer.py`: Ghép Trailer 3D CAD + video thực tế + ảnh nguyên mẫu thực tế (hiệu ứng Ken Burns) thành **Challenge Trailer 20–30 giây**.

---

## 3. Quy Trình Thực Hiện Cho Dự Án Mới (4 Bước)

### Bước 1: Tạo thư mục dự án & trích xuất dữ liệu CAD
1. Tạo thư mục `Video-Content/<Ten-Du-An-Moi>/` và đặt file `.FCStd` cùng tư liệu ảnh/video vào đó.
2. Cập nhật `ALL_MODULES` và tên root part trong `scripts/extract_all_modules.py`, rồi chạy:
   ```powershell
   & "C:\Program Files\FreeCAD 1.1\bin\python.exe" "scripts\extract_all_modules.py"
   ```

### Bước 2: Cấu hình kịch bản & nguyên tắc dựng hình
Chỉnh sửa `scripts/episodes_config.py` theo các tiêu chuẩn:
- **Góc nhìn Isometric từ phía trước:** Camera `Orthographic`, góc nâng `ISO_EL = 35.264°`, góc phương vị `iso_az = 45.0°` (nhìn từ mặt trước vào).
- **Khung hình toàn cảnh:** Không zoom cận cảnh vào từng part riêng lẻ khi dựng; giữ khung camera toàn cảnh để thấy rõ vị trí tương quan trên tổng thể máy.
- **Dựng tại chỗ & lắp nối tiếp (`In-place Draw & Mount`):**
  - Mỗi part được dựng qua 9 bước CAD tua nhanh **ngay tại vị trí lắp ghép thực tế** (`build_off = (0, 0, 0)`) trên cụm các part đã hoàn thiện trước đó.
  - Xong part chính → các chi tiết phụ/ốc vít đi kèm tự động lắp vào xung quanh → chuyển ngay sang part tiếp theo.
- **Giấu công nghệ:** Tên hiển thị trên HUD chỉ dùng tên chức năng ngắn gọn, bỏ qua thông số kích thước cụ thể (`mm`, số răng, độ phóng đại...).

### Bước 3: Kiểm tra Preview & Render hàng loạt
1. Render thử ảnh preview của 1 tập để kiểm tra góc nhìn và bố cục:
   ```powershell
   & "C:\Program Files\FreeCAD 1.1\bin\python.exe" "scripts\render_episode.py" --ep 2 --preview
   ```
2. Sau khi duyệt preview, chạy render song song cả 10 tập:
   ```powershell
   & "C:\Program Files\FreeCAD 1.1\bin\python.exe" -u "scripts\render_all_10_episodes.py"
   ```

### Bước 4: Dựng Trailer (20–30s)
1. Chạy `render_trailer.py` để tạo nền video 3D CAD Isometric tốc độ cao.
2. Nếu có **video quay thực tế + ảnh chụp nguyên mẫu**, cập nhật danh sách file và thông điệp HUD (theo chủ đề thử thách, không mô tả bước kỹ thuật) trong `scripts/compose_challenge_trailer.py` rồi chạy để xuất video Trailer hoàn chỉnh.

---

## 4. Checklist Yêu Cầu Khi Giao Dự Án Mới
1. Tên thư mục dự án mới trong `Video-Content/` + file `.FCStd` + ảnh/video thực tế (nếu có).
2. Thời lượng & số tập (mặc định: **30s/tập, 10 tập**, dọc **1080×1920 @ 30fps**).
3. Mặt nào của file `.FCStd` là **mặt trước** để đặt góc `iso_az` nhìn từ trước tới.
4. Thông điệp chính của **Trailer** (ví dụ: *"Thử thách chế tạo ... trong 1 tháng"*).
