# Bộ Video Demo LAKRobo6Studio.exe (25s · Có Voice Thuyết Minh)

Thư mục này chứa trọn bộ **2 kịch bản video 25.0 giây** quay trực tiếp trên ứng dụng `LAKRobo6Studio.exe` (`LAKRobo6-API\dist\LAKRobo6Studio\LAKRobo6Studio.exe`), kèm **voice thuyết minh tiếng Việt** và phụ đề đồng bộ theo từng bước thao tác.

---

## 1. Danh Sách File Video Xuất Ra (`output/`)

Mỗi kịch bản được xuất đồng thời ở **2 chuẩn khung hình** để tiện đăng đa nền tảng:

### A. Bản Full Desktop `16:9` (`1920×1080 @ 30fps`, `25.0s` — Đăng YouTube / Facebook / Thuyết trình Đồ án)
1. `output/LAKRobo6_Video1_MoPhong_NeVatCan_25s.mp4` — **Kịch bản 1 (Giọng Nam thuyết minh)**
2. `output/LAKRobo6_Video2_QuyDaoDaDiem_NeCumVatCan_25s.mp4` — **Kịch bản 2 (Giọng Nữ thuyết minh)**

### B. Bản Dọc TikTok / Reels / Shorts `9:16` (`1080×1920 @ 30fps`, `25.0s` — Tối ưu hiển thị điện thoại)
1. `output/TikTok_9x16/LAKRobo6_TikTok1_MoPhong_NeVatCan_25s.mp4`
2. `output/TikTok_9x16/LAKRobo6_TikTok2_QuyDaoDaDiem_NeCumVatCan_25s.mp4`

---

## 2. Cấu Trúc 4 Phân Cảnh & Lời Thuyết Minh Trong Mỗi Video (25.0s)

### Video 1 — Quỹ Đạo 5 Điểm Đa Khớp & Tự Động Né Hộp Cản + Trụ Cản (`25.0s`)
- **`0.0s – 6.45s` (Tạo 5 điểm quỹ đạo đa khớp):** *"Trong mục Mô phỏng trên LAKRobo6 Studio, mình điều khiển đồng thời các khớp và dạy năm điểm quỹ đạo."*
  - Mở tab `2. Điều Khiển & OLP` (chế độ `🖥 Mô Phỏng`), phối hợp đồng thời cả 6 khớp (`J1–J6`) dạy liên tiếp 5 điểm quỹ đạo (`#1 → #5`).
- **`6.5s – 11.35s` (Chạy mô phỏng ban đầu):** *"Bấm Chạy mô phỏng, cánh tay sáu bậc tự do di chuyển mượt mà qua các điểm đã dạy."*
  - Click chính xác vào nút `▶ Chạy Mô Phỏng`, cả 6 khớp quay đồng bộ qua 5 điểm khi không gian làm việc đang trống.
- **`11.4s – 18.4s` (Thêm vật cản & Sinh quỹ đạo né RRT-Connect):** *"Giờ thêm hộp cản và trụ cản chắn giữa đường đi, quét phát hiện va chạm, rồi bấm sinh quỹ đạo né vật cản tự động."*
  - Click `+ Hộp cản` và `+ Trụ cản`, bật `Vùng an toàn`, bấm `🔍 Quét va chạm` (cảnh báo đỏ trên 3D), sau đó bấm `🛡 Né vật cản` để sinh đường vòng màu vàng và xuất mã G-code.
- **`18.45s – 25.0s` (Mô phỏng cánh tay chạy né vật cản):** *"Chạy mô phỏng lại, robot tự động nhấc cao và lượn vòng qua mọi vật cản an toàn tuyệt đối."*
  - Click `▶ Chạy Mô Phỏng`, cánh tay 6 trục tự động phối hợp đa khớp nhấc vòng qua cả hộp cản và trụ cản đến đích.

---

### Video 2 — Chuỗi Quỹ Đạo 5 Điểm Đa Khớp & Lượn Né Cụm 3 Vật Cản Liên Tiếp (`25.0s`)
- **`0.0s – 6.45s` (Tạo chuỗi 5 điểm quỹ đạo đa khớp):** *"Thử thách lập trình ngoại tuyến trên LAKRobo6 Studio: phối hợp cả sáu khớp tạo chuỗi năm điểm quỹ đạo."*
- **`6.5s – 11.35s` (Chạy mô phỏng kiểm tra đường đi gốc):** *"Khi không gian còn trống, bấm Chạy mô phỏng để kiểm tra chuyển động gốc của cánh tay."*
- **`11.4s – 18.4s` (Đặt cụm 3 vật cản & Sinh đường né tự động):** *"Tiếp theo, đặt cụm ba vật cản khóa chặt hành lang, rồi bấm Né vật cản để thuật toán tự sinh đường vòng màu vàng."*
- **`18.45s – 25.0s` (Mô phỏng cánh tay lượn né cụm 3 vật cản):** *"Mô phỏng lại ngay trên giao diện 3D, cánh tay lượn mượt qua cả ba chướng ngại vật chính xác từng milimet."*

---

## 3. Gợi Ý Caption & Hashtag Đăng Kênh

> Tự tay phát triển phần mềm lập trình ngoại tuyến 3D **LAKRobo6 Studio** cho cánh tay robot 6 bậc tự do 🤖✨
> Dạy điểm quỹ đạo OLP trực quan → Chạy mô phỏng 3D → Thả thử hàng loạt vật cản chắn ngang đường đi và bấm 1 nút để thuật toán **RRT-Connect** tự động tính toán quỹ đạo vòng né an toàn trước khi nạp G-code xuống mạch STM32! ⚙️🔥
> Anh em làm đồ án Robotics, Cơ điện tử hay tự động hóa cần tư vấn thiết kế, in 3D cơ khí & giải thuật điều khiển cánh tay 6 trục thì kết nối cùng mình nhé!

`#robotics #canhtayrobot #6dof #lakrobo6 #codientu #doantotnghiep #laptrinhrobot #rrtconnect #thietke3d`
