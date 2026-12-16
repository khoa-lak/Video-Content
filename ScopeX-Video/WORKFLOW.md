# Quy Trình Sản Xuất Video CAD 3D & Trailer Tự Động (ScopeX Pipeline)

Tài liệu này ghi lại toàn bộ quy trình, cấu trúc script và thông số chuẩn để tái sử dụng cho các dự án cơ khí / sản phẩm 3D tiếp theo. Khi có dự án mới, chỉ cần cung cấp **file CAD `.FCStd`** + **ảnh/video thực tế (nếu có)** + **yêu cầu kịch bản**.

---

## 1. Yêu Cầu Đầu Vào (Source)

1. **File CAD 3D:** Định dạng FreeCAD `.FCStd` (chia sẵn các cụm `App::Part` theo từng module lắp ráp).
2. **Tư liệu thực tế (cho Trailer):**
   - Ảnh chụp quá trình lắp ráp (đặt tại thư mục gốc dự án).
   - Video quay thực tế (ví dụ: in 3D, gia công CNC, chạy thử máy).
3. **Môi trường chạy:**
   - **FreeCAD 1.1+ Python:** `C:\Program Files\FreeCAD 1.1\bin\python.exe` (tích hợp sẵn `FreeCAD`, `FreeCADGui`, `Part`, `PySide6`, `PIL`).
   - **FFmpeg:** Cài qua `python -m pip install imageio-ffmpeg` (các script tự động tìm `ffmpeg` trong `PATH` hoặc `imageio_ffmpeg`).

---

## 2. Cấu Trúc Thư Mục & Script

- `ScopeX-Grantry.FCStd` — File CAD gốc chứa toàn bộ các module.
- `output/ScopeX_10_Episodes/` — Thư mục chứa toàn bộ video MP4 đầu ra (1080×1920, 30fps, H.264).
- `scripts/`
  - [`extract_all_modules.py`](scripts/extract_all_modules.py): Trích xuất toàn bộ chi tiết từ `.FCStd` ra file `.brep` theo không gian thế giới (`world-space`), đồng thời phân tích trục đùn chính, biên dạng `OuterWire`/`InnerWires` và tọa độ lỗ khoan, lưu vào `all_manifest.json`.
  - [`cad_feature_engine.py`](scripts/cad_feature_engine.py): Tạo chuỗi **9 bước dựng hình CAD** cho mỗi part (*Datum/Workplane → Sketch 2D → Đùn khối chính → Sketch phụ → Đùn gờ/bậc → Gân tăng cứng/Vát cạnh → Khoét hốc/rãnh → Khoan loạt lỗ → Kiểm tra lưới Wireframe → Hoàn thiện*).
  - [`episodes_config.py`](scripts/episodes_config.py): Cấu hình danh sách 10 tập (module lọc, part chính `showcase`, góc nhìn Isometric `ISO_EL = 35.2643897°`, `iso_az = 45.0°`, chuyển động kiểm tra trục `motion`).
  - [`render_episode.py`](scripts/render_episode.py): Render từng tập 30 giây (900 frames @ 30fps) trực tiếp qua pipe RGB24 vào FFmpeg (không xuất file PNG rác). Hỗ trợ `--preview` để xuất nhanh vài ảnh kiểm tra bố cục trước khi render full.
  - [`render_all_10_episodes.py`](scripts/render_all_10_episodes.py): Chạy song song 4 luồng FreeCAD để render đồng loạt cả 10 tập.
  - [`render_trailer.py`](scripts/render_trailer.py): Render video Trailer 3D CAD 25 giây (Isometric toàn cảnh từ khung đế → 9 module → X-Ray 3 trục → Hero CTA).
  - [`compose_challenge_trailer.py`](scripts/compose_challenge_trailer.py): Ghép Trailer 3D CAD + video thực tế (in 3D) + ảnh nguyên mẫu thực tế (hiệu ứng Ken Burns) thành **Challenge Trailer 26 giây**.

---

## 3. Quy Trình Thực Hiện Cho Dự Án Mới (4 Bước)

### Bước 1: Trích xuất dữ liệu CAD từ `.FCStd`
1. Cập nhật danh sách `ALL_MODULES` và tên root part trong `scripts/extract_all_modules.py`.
2. Chạy lệnh trích xuất:
   ```powershell
   & "C:\Program Files\FreeCAD 1.1\bin\python.exe" "scripts\extract_all_modules.py"
   ```

### Bước 2: Cấu hình kịch bản 10 tập & nguyên tắc dựng hình
Chỉnh sửa `scripts/episodes_config.py` theo các quy tắc chuẩn đã tối ưu:
- **Góc nhìn Isometric từ phía trước:** Dùng camera `Orthographic`, góc nâng `ISO_EL = 35.264°`, góc phương vị `iso_az = 45.0°` (nhìn từ mặt trước `+Y` vào).
- **Khung hình toàn cảnh:** Không zoom cận cảnh vào từng part riêng lẻ khi dựng; giữ khung camera toàn cảnh để thấy rõ vị trí tương quan trên tổng thể máy.
- **Dựng tại chỗ & lắp nối tiếp (`In-place Draw & Mount`):**
  - Mỗi part được dựng qua 9 bước CAD tua nhanh **ngay tại vị trí lắp ghép thực tế** (`build_off = (0, 0, 0)`) trên cụm các part đã hoàn thiện trước đó.
  - Xong part chính → các chi tiết phụ/ốc vít đi kèm tự động lắp vào xung quanh → chuyển ngay sang part tiếp theo.
- **Giấu công nghệ:** Tên hiển thị trên HUD chỉ dùng tên chức năng ngắn gọn, bỏ qua thông số kích thước cụ thể (`mm`, số răng, độ phóng đại...).

### Bước 3: Kiểm tra Preview & Render hàng loạt 10 tập (30s/tập)
1. Render thử ảnh preview của 1 tập để kiểm tra góc nhìn và bố cục:
   ```powershell
   & "C:\Program Files\FreeCAD 1.1\bin\python.exe" "scripts\render_episode.py" --ep 2 --preview
   ```
2. Sau khi duyệt preview, chạy render song song cả 10 tập:
   ```powershell
   & "C:\Program Files\FreeCAD 1.1\bin\python.exe" -u "scripts\render_all_10_episodes.py"
   ```

### Bước 4: Dựng Trailer (20–30s)
1. Chạy `render_trailer.py` để tạo nền video 3D CAD Isometric tốc độ cao:
   ```powershell
   & "C:\Program Files\FreeCAD 1.1\bin\python.exe" -u "scripts\render_trailer.py"
   ```
2. Nếu có thêm **video quay thực tế + ảnh chụp nguyên mẫu**, cập nhật danh sách file và thông điệp HUD (theo chủ đề thử thách, không mô tả bước kỹ thuật) trong `scripts/compose_challenge_trailer.py` rồi chạy:
   ```powershell
   & "C:\Program Files\FreeCAD 1.1\bin\python.exe" -u "scripts\compose_challenge_trailer.py"
   ```

---

## 4. Checklist Yêu Cầu Khi Bắt Đầu Dự Án Mới
Khi giao source mới, chỉ cần xác nhận 4 điểm sau:
1. Thời lượng mỗi tập (mặc định: **30s**, 10 tập, dọc **1080×1920 @ 30fps**).
2. Mặt nào của file `.FCStd` là **mặt trước** để đặt góc `iso_az` nhìn từ trước tới.
3. Có cần **giấu thông số kỹ thuật** trên tiêu đề hay không.
4. Thông điệp chính của **Trailer** (ví dụ: *"Thử thách chế tạo ... trong 1 tháng"*).
