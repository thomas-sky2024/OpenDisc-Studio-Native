# OpenDisc Studio V — Visual Menu Studio (trên nền M5)

Giữ Python/PySide6, GPL-3.0, không tự encode video/audio chính; không đổi engine ghi đĩa. M5 giữ riêng.

| V | Nội dung thực hiện | Giới hạn |
|---|---|---|
| V1 | JSON version 1: menu, button, trạng thái, liên kết, hình nền, popup | Chỉ subset M5; không phải mô hình layer đầy đủ. Cần ID title/menu tương thích dự án đang mở; không đóng gói tài nguyên media. |
| V2 | Smart Menu Wizard: chọn, kéo sắp title, 4 preset, menu phân trang, chính sách phát | Một chính sách phát cho nhóm; chỉ tạo thêm chapter/language cho 1 title; không cập nhật động. Không ghi đè end link tùy chỉnh. Giữ nút cũ, có thể có nút trùng chức năng. |
| V3 | Chỉnh màu/opacity normal/selected/activated; render tự động của M5 | Style chung mỗi trang; không có ảnh riêng cho mỗi trạng thái/nút. |
| V4 | PPTX 16:9: nhập hình học và chữ nút đánh dấu; PSD/SVG nền phẳng kế thừa | Không nhập đầy đủ layer, font, animation, art. |
| V5 | Reset D-pad tự động và sửa reachability khi cần | Thay liên kết remote tùy chỉnh nếu xác nhận. |
| V6 | Pop-up Wizard, bottom/side/floating, chọn sections, preview đồ họa nút | Global config, không có canvas kéo thả popup; preview nền giả lập. M2FG experimental: 2D AVC 1080p23.976/24 một PlayItem. |
| V7 | Dùng HDMV compiler M5 và thêm cấu hình popup vào IGS/MPLS thực tế | Chưa hoàn thiện toàn bộ HDMV, chưa hardware validation. |
| V8 | Nhận diện yêu cầu BD-J và từ chối xuất nếu chọn BD-J | CHƯA có Java Xlet, JAR, BDJO hay runtime GRIN. Không tự fallback. |
| V9 | Storyboard preview, linear keyframe X/Y/opacity, scrub | Preview riêng, không lưu animation vào dự án, không xuất lên đĩa. |
| V10 | Báo cáo HDMV design, CLI binary simulator, kiểm thử popup | Chưa dual-engine validation, chưa phát phim thực. |

## Sử dụng
Disc → chọn Main Menu → Inspector → Menu objects / layers → Professional tools…
- Smart Menu Wizard…: chọn title, thứ tự, preset, mode, popup. Wizard sẽ bố trí lại toàn bộ nút trang đang chọn. Undo một lần để hủy. Nên Save As trước.
- Pop-up Menu Wizard…: chọn bố cục và section, Preview generated pages…; Close/Resume luôn có. Chỉ xuất section nếu title có nội dung tương ứng. Bật popup chỉ khi đã chuẩn bị nguồn tương thích.
- Button state colors…: chọn màu, opacity cho cả trang.
- Export/Import universal menu JSON…: xuất/nhập bố cục và hành động, không phải bản master. Import thay toàn bộ menu và kiểm tra liên kết, không thay film. Dùng với dự án cùng ID. File JSON chứa đường dẫn nguồn nền, không di chuyển nguồn tự động. Các tính năng chưa hỗ trợ bị từ chối.
- Import PPTX button layout…: PowerPoint 16:9, dùng Selection Pane đổi tên hộp chữ không xoay/không group thành BTN:title:1 (title số 1 theo thứ tự project), BTN:slide:2 (slide số 2), BTN:back (menu cha). Một slide = một menu mới; các slide phải có đường đi từ slide 1. Chỉ vị trí/kích thước/chữ được nhập. Xuất artwork nền PNG riêng, tránh in sẵn chữ button nếu không muốn trùng chữ. Keynote có thể không giữ tên đối tượng khi export PPTX; mở PowerPoint kiểm tra lại. Không chạy macro hoặc tải tài nguyên bên ngoài.
- Auto navigation / repair…: reset D-pad rồi kiểm tra reachability.
- Animation storyboard (preview only)…: nhập từng dòng seconds,X,Y,opacity, kéo slider. Không ảnh hưởng xuất đĩa.
- Engine compatibility report…: báo cáo thiết kế HDMV, không phải chứng nhận tiêu chuẩn. CLI: `python tools/visual_menu_check.py project.bdproj --simulate` (BDMV mô phỏng không có film thật; kiểm tra popup thủ công trong Simulator riêng).

## Kiểm thử
18 ca mới, 329 ca hồi quy M5 đạt trên Linux, không có Qt/PySide6. Thử parser với PPTX được tạo bằng python-pptx thành công; không yêu cầu thư viện python-pptx khi chạy app. Chưa chạy GUI, chưa mux phim thật, chưa BD-J, chưa ghi đĩa hoặc kiểm tra đầu phát. Không tải/tích hợp thư viện của repo bên ngoài. Tài liệu nghiên cứu: https://github.com/kajisho5/bdmvkit ; https://github.com/cheeseb1234/auto-bluray-tui ; https://github.com/enteractive-dev/hdcookbook .
