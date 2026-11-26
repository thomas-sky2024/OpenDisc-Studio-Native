# OpenDisc Studio M2 — bản tích lũy M2A–M2I (chưa hoàn tất M2G)

Dựa trên M2A / OpenBDAuth 1.36.0, GPL-3.0. Giữ lại M1A, M1B, M1D, M1D+, M1E. M1C bỏ qua. Không đổi tên/version hiển thị upstream. Không tự encode video/audio chính.

## Chức năng thực sự triển khai
- M2B: Grid 24px (Viewer, Design), Snap cùng cơ chế guides cũ, Fit/Center selected in title safe (giữ khoảng cách tương đối; từ chối cụm quá lớn).
- M2C: kiểu classic/text/underline, hai font có sẵn trong upstream, kích thước chữ 0–96 px, căn trái/giữa/phải. Preview và export cùng renderer. Các dự án sử dụng trường style mới có thể không mở được bằng bản cũ; giữ bản sao trước khi lưu.
- M2D: bốn preset Cinema Gold, Minimal White, Concert Amber, Cool Blue; giữ bố cục, cột trái hoặc lưới ba cột. Không tạo ảnh nền tự động; thay đổi cả menu. Không có thư viện template file bên ngoài.
- M2E: nhập danh sách timestamp TAB tên bài, sinh chapter/menu nhiều trang, giữ ID nếu timestamp trùng danh sách chapter cũ; từ chối ghi đè danh sách khác, hoặc tạo trùng menu đã có. Không tự sinh thumbnail, chưa xác nhận timestamp nằm trong thời lượng phim thực.
- M2F: Motion background report và xem frame tại timestamp bằng FFmpeg (không thay đổi nguồn, không render file video); slider theo duration cấu hình, không phải timeline chỉnh sửa; kiểm tra preflight và renderer để không âm thầm thay video không hỗ trợ bằng ảnh tĩnh. Cần raw AVC chuẩn BD.
- M2G: **CHƯA TRIỂN KHAI.** ICS hiện hardcode stream_model=1, ui_model=0 (normal menu). Cần nghiên cứu cấu trúc IG popup/subpath/playlist và command semantics, simulator và đầu phát. Không thêm một nút giả hay tuyên bố xuất popup được.
- M2H: nhập PSD composite/ SVG tĩnh giới hạn thành PNG 1920x1080 (không đè file), giữ tỷ lệ, nền đen. Không ánh xạ layer PSD thành nút. SVG không script, external reference, inline CSS, use, v.v.; nếu bị từ chối, xuất PNG từ trình thiết kế bên ngoài.
- M2I: báo cáo đích, mặc định, D-pad bốn hướng, reachability, vùng an toàn, overlap; simulator upstream được giữ nguyên. Không chứng nhận chuẩn BDA hay khả năng tương thích đầu phát.

## Mở chức năng
Disc → chọn menu trong Node Editor → Inspector → Menu objects / layers → Professional tools… . Grid 24px trên toolbar Design. Các thao tác chỉnh sửa project đi qua undo controller; file PNG được tạo ngoài project nên Undo không xóa file PNG. Giao diện bổ sung dùng tiếng Anh.

## Kiểm thử
`PYTHONPATH=. python tests/test_milestone2_studio.py -v`
`PYTHONPATH=. python tests/test_milestone2_studio_gui.py -v`
Các test GUI cần PySide6 và chưa chạy được trong môi trường build. Không ghi đĩa vật lý. Xem MILESTONE2_TEST_RESULTS.txt.
