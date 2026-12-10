# Sandbox 06 – Lớp overlay 2D (số liệu + biểu đồ)

Khớp VO từng chữ (mốc thời gian lấy từ `timing.json`, cùng bản VO đã đóng gói trong 13 file .blend).
Frame 1 overlay = frame 1 của S06_01 = giây 0 của VO. Tổng 14118 frame @ 24 fps, 2560×1440, nền trong suốt.

## Render
1. Cần Python 3.10+ (Windows). Nếu muốn ra luôn 1 file .mov thì cài ffmpeg và để trong PATH.
2. Double-click `render_overlay.bat`. Nó sẽ:
   - cài Pillow + numpy;
   - vẽ 14118 PNG vào `frames\S06_overlay_00001.png …` (tối đa 60 tiến trình, tránh giới hạn 61 handle của Windows);
   - nếu có ffmpeg: ghép thành `S06_overlay_2560x1440_24fps_ProRes4444.mov` (có alpha).
   Phần vẽ chạy trên CPU (Pillow, không có GPU) – trên máy 36 nhân dự kiến vài phút.

Lệnh lẻ:
- `python render_overlay.py --frames 9300-9420 --no-mov` → chỉ render 1 đoạn
- `python render_overlay.py --still 300 9342 10572` → xuất vài ảnh tĩnh để xem trước
- `python render_overlay.py --workers 30` → giới hạn số tiến trình

## Ghép trong DaVinci Resolve
- Media Pool: import file .mov (hoặc thư mục `frames`, Resolve tự nhận thành 1 chuỗi ảnh; bỏ qua `_blank.png`).
- Đặt lên track V2, ngay trên 13 cảnh 3D, bắt đầu đúng frame đầu tiên của S06_01 (frame 1 của VO).
- Composite Mode: Normal. Alpha giữ nguyên (với PNG: Clip Attributes → Alpha mode = Straight).
- Nếu bạn cắt/dịch chuyển đoạn 3D nào trong timeline, hãy cắt overlay cùng chỗ để giữ khớp.

## Chỉnh sửa
- `overlay_config.json`: `github_url` (đang là giả định `github.com/lotrungkien/sandbox06-invented-money` – sửa thành repo thật).
- `ovl_timeline.py`: toàn bộ 68 phần tử – mỗi dòng gắn với một câu VO (`T(số câu, "chữ")`). Đổi số/chữ ở đây.
- `ovl_parts.py`: kiểu biểu đồ; `ovl_draw.py`: màu, font, icon.
- Font: Anton + Fira Sans (SIL OFL, kèm license trong `fonts/`).
