# Thiết kế menu trong OpenDisc Native 0.4.0

Bản mã nguồn phát triển có hai cách thiết kế menu trong **Script Menu**. Chưa tạo bộ cài mới theo yêu cầu của người dùng.

## Tạo trực quan

1. Mở project có các phim và đính kèm audio, phụ đề, chapters vào đúng phim.
2. Chọn **Script Menu → New Visual…**. Chọn bố cục và phong cách độc lập.
3. Nhấn **Next**, xem các trang được tạo từ dữ liệu project. Chọn thứ tự phim và chế độ kết thúc phim cho toàn đĩa.
4. Nhấn **Next** để mở sơ đồ **Connections**. Kéo đầu ra của nút sang node đích để nối logic; nhấp đúp trang hoặc chọn **Layout** để thiết kế. Xem [hướng dẫn node](NODE_MENU_DESIGNER.md). Trong Layout, chọn trang ở cột trái; kéo **Button** hoặc **Text** vào canvas, hoặc dùng **Add Button / Add Text**. Kéo phần tử theo lưới 8 px. Sửa vị trí, kích thước, cỡ chữ và nội dung trong bảng thuộc tính.
5. Chọn **Normal / Selected / Activated** để sửa màu chữ, màu nền, viền, độ trong và bo góc của nút. Tắt **Guides** khi muốn xem hình ảnh không có đường hướng dẫn. Nền trang có màu đơn, gradient tĩnh hoặc ảnh PNG/JPEG/WebP với độ trong.
6. Chọn đích của nút từ danh sách trang/phim/chapter/track thực tế. **Design Destination** chuyển sang trang đích đã có. **Create Linked Page** tạo trang con cùng nút quay lại. **Undo / Redo** khôi phục các chỉnh sửa; một lần kéo liên tục là một thao tác Undo.
7. **Export Source…** tạo thư mục nguồn mới, rồi **Build + Test…** vào một thư mục kết quả mới. Kiểm tra báo cáo, mô phỏng và ảnh **HDMV** đọc lại trước khi xuất ISO/BDMV.

| Bố cục | Cách tổ chức |
|---|---|
| Cinema | Tiêu đề lớn, các nút theo chiều dọc |
| Cards | Thẻ hai cột |
| Minimal | Các hàng rộng, ít trang trí |
| Sidebar | Điều hướng bên trái, nội dung bên phải |
| Gallery | Thẻ ba cột |

| Phong cách | Màu sắc |
|---|---|
| macOS Light | Nền sáng, chữ tối, focus xanh |
| macOS Dark | Nền tối, chữ sáng, focus xanh |
| Soft Frost | Nền gradient xanh, thẻ sáng có độ trong |
| Warm | Màu kem, focus xanh trầm |
| Cinema | Xanh đen, focus vàng |

Có 25 kết hợp bố cục/phong cách. Đổi **Style** giữ vị trí, nội dung và liên kết; đổi bố cục tạo lại cấu trúc mẫu, có thể Undo. Soft Frost dùng đồ họa tĩnh: không có hiệu ứng kính/blur trực tiếp của macOS trên đầu Blu-ray. Font hiện có Noto Sans và Liberation Sans; có thể chỉnh cỡ chữ, đậm và nghiêng.

## Phân cấp trang và dữ liệu

**Main** có Chọn phim, nút bắt đầu phát chuỗi, Cài đặt đĩa và Thông tin thêm. Danh sách phim dẫn đến trang riêng của từng phim. Mỗi phim có một video, nhiều chapters, nhiều track audio và phụ đề. Chỉ tạo trang chapters/audio/phụ đề khi phim có dữ liệu tương ứng; danh sách dài tự chia trang, sáu mục mỗi trang.

Audio/phụ đề thuộc từng phim, không nằm trong Settings chung. Trang Cài đặt đĩa hiện là trang thông tin hướng dẫn; chế độ và thứ tự được chọn trong Designer trước khi build. Engine có một chính sách kết thúc chung: tiếp phim kế tiếp, về Main, hoặc lặp chuỗi. Chưa có hai hành động Play All và Play Single độc lập cùng lúc, cũng chưa đổi chính sách này khi đang phát. Nút chuỗi luôn dẫn đến phim đầu tiên trong thứ tự; nếu tự dịch tên nút thì cần kiểm tra lại nhãn khi đổi chế độ.

## Thiết kế bằng code hoặc AI

**New Code…** tiếp tục dùng HTML/CSS/YAML. **AI Authoring Guide** mở quy tắc có sẵn trong repository. Thư mục Visual cũng có `AI_AUTHORING.md` và `target-catalog.json` với ID đích thực tế. AI phải tuân theo [hợp đồng Script Menu](../script_menu/AGENTS.md), không tự suy đoán ID.

`visual-design.json` lưu bản thiết kế trực quan, còn HTML/CSS/YAML là nguồn cho compiler. **Edit Visual…** chỉ mở lại thư mục Visual chưa sửa code. Nếu code hoặc tài nguyên đã thay đổi, kiểm tra checksum chặn việc mở lại để tránh ghi đè thay đổi. Có thể tiếp tục bằng Code hoặc tạo nguồn Visual mới; chưa nhập ngược HTML tùy ý thành bố cục trực quan.

## Kiểm tra và giới hạn

Canvas gốc 1920×1080; nút nằm trong vùng an toàn, không chồng nhau, 1–24 nút mỗi trang. Mọi trang phải đến được từ Main và có đường quay lại. Lưu nguồn từ chối đích không tồn tại, track sai phim và bố cục không hợp lệ. Nguồn cũ, video/audio gốc và thư mục kết quả cũ không bị ghi đè.

Preview SwiftUI là bản nháp. Kết quả raster/HDMV sau Build + Test có giá trị đối chiếu; palette HDMV có thể làm màu khác nhẹ. Chưa có video nền, kéo tay nắm thay đổi kích thước, trình dựng Pop-up trực quan hoặc phát đĩa đồng bộ trong Designer. Chỉnh width/height qua thuộc tính. Designer tự lưu bản nháp trên máy; dùng Save Design/⌘S hoặc Save & Close để lưu ngay. Export Source tạo nguồn mới cho Build. Khi mở lại, chọn Resume Draft nếu có bản nháp mới hơn; xem [hướng dẫn lưu và khôi phục](NODE_MENU_DESIGNER.md).

HDMV được hỗ trợ trong phạm vi kiểm tra phần mềm đã ghi nhận. **BD-J/Xlet/BDJO chưa được triển khai và bị từ chối rõ ràng.** Chưa xác nhận thao tác kéo thả bằng chuột/trackpad trên cửa sổ thật hay phát trên đầu Green House. [Bằng chứng kiểm tra](verification/visual-designer/README.md) phân biệt các kết quả tự động và phần chưa kiểm thử.

Bản cập nhật node sửa vùng nhận click theo đúng khung phần tử, thêm danh sách Layers và đồng bộ tên trang với tiêu đề mặc định. Các tiêu đề tùy chỉnh riêng được giữ khi đổi tên trang. Xem [thiết kế bằng node](NODE_MENU_DESIGNER.md) để phân biệt dây kích hoạt, kết thúc phim và quan hệ sở hữu.
