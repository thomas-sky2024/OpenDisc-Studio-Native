# Thiết kế menu bằng node

Bản mã nguồn 0.4.0 phát triển có hai không gian làm việc trong cùng Designer: **Connections** để nối logic và **Layout** để sửa hình thức. Cả hai chỉnh cùng một tài liệu; không có hai bản menu riêng cần đồng bộ thủ công. Chưa tạo bộ cài mới.

## Mở và nối các trang

1. Mở project, chọn **Script Menu → New Visual…**, chọn bố cục/phong cách rồi xem cấu trúc và chế độ phát.
2. Bước cuối mở **Connections**. Mỗi trang là một node; mỗi nút của trang có một hàng và chấm đầu ra bên phải. Các trang và nội dung có chấm đầu vào bên trái.
3. Kéo chấm đầu ra của một nút sang node đích để thay hành động của nút đó. Có thể nối đến trang, phim, chapter, audio hoặc phụ đề. Bật **Show unused chapters & tracks** để hiện cả các track/chapter chưa có nút dẫn đến.
4. Click hàng nút để chỉnh nhãn, font, màu và đích trong cột phải. Click đầu node để chọn trang. Nhấp đúp node trang hoặc **Design Page Layout** để chuyển sang bố cục của trang đó.
5. Kéo đầu node để sắp xếp sơ đồ; dùng thanh zoom và thanh cuộn để đến các vùng khác. **Auto Arrange** bỏ vị trí sắp xếp thủ công. Undo/Redo áp dụng cho nối dây và di chuyển node; vị trí node được lưu khi tạo thư mục nguồn.
6. **Add Page** tạo trang mới cùng liên kết từ trang đang chọn và nút Back. Khi đang chọn nút, **Create Linked Page…** nối nút đó sang trang con mới. Muốn xóa trang, đổi/xóa các nút đang trỏ đến nó trước rồi dùng **Delete Page**.

| Đường nối | Ý nghĩa | Cách chỉnh |
|---|---|---|
| Xanh, liền | Hành động khi kích hoạt nút | Kéo đầu ra đến đích khác hoặc sửa On activate |
| Xanh lá, đứt | Khi phim kết thúc | Disc Playback…: chế độ và thứ tự phim |
| Xám, chấm | Chapter/track thuộc phim | Sửa dữ liệu trong Project |

Nút bắt đầu chuỗi được đánh dấu **Order** và đi theo thứ tự phim; không nối lại đầu ra này tùy ý. Hãy chỉnh **Disc Playback…**. Một chính sách kết thúc phim áp dụng cho toàn đĩa; chưa có hai chế độ Play All/Play Single độc lập khi phát.

Đường nối xanh thể hiện thao tác bấm OK/kích hoạt nút. Hướng Up/Down/Left/Right của remote vẫn được compiler tính theo vị trí nút khi Build + Test; chưa có công cụ nối từng hướng remote bằng node.

## Chọn đối tượng, đổi tên và định dạng

Trong **Layout**, click nút hoặc chữ để chọn đúng khung của nó. Cũng có thể chọn trong danh sách **Layers** bên trái. Click nền trống để bỏ chọn. Bảng bên phải hiện nội dung, font, màu và thuộc tính của phần tử đã chọn; thuộc tính trang nằm phía dưới.

**Page name** đổi tên hiển thị trong danh sách và trên node. Tiêu đề mặc định trên màn hình được đổi cùng tên. Nếu đã sửa tiêu đề riêng, đổi tên trang sẽ giữ tiêu đề riêng đó. **Heading on screen** cho phép sửa trực tiếp phần tiêu đề. Đổi tên không thay ID hoặc làm đứt liên kết.

Có hai font được đóng gói kèm nguồn: **Noto Sans** và **Liberation Sans**. Mỗi phần tử có cỡ chữ, Bold và Italic; đổi phong cách màu vẫn giữ các thiết lập font. Chưa nhập font ngoài qua Designer.

Chọn **Normal / Selected / Activated** để chỉnh màu chữ, nền, viền và độ trong của nút theo trạng thái. Chữ tĩnh dùng trạng thái Normal. Màu nền trang, gradient và ảnh nền chỉnh ở phần Page. Preview native là bản nháp; kiểm tra lại ảnh HDMV sau Build + Test.

## Lưu và kiểm tra

**Create Source…** luôn ghi thư mục mới gồm JSON thiết kế, HTML/CSS/YAML, ảnh và font/license cần thiết. **Edit Visual…** mở lại thư mục nguồn chưa chỉnh code. Sau khi sửa code, tiếp tục bằng Code hoặc tạo nguồn Visual mới; không tự chuyển HTML tùy ý về node/layout.

Kéo dây chỉ nhận đích có thật. Audio/phụ đề phải đúng film context của trang; thao tác sai bị từ chối và giữ liên kết cũ. Những chỉnh sửa tạm thời có thể khiến một trang chưa đến được hoặc chưa có đường về Main. Create Source kiểm tra toàn bộ cấu trúc và từ chối lưu khi còn lỗi; cần sửa dây, thêm Back hoặc xóa trang thừa.

Vị trí node chỉ phục vụ sơ đồ và không thay vị trí nút trên đĩa. Build + Test dùng compiler HDMV hiện có, rồi kiểm tra mô phỏng và readback. Chưa có BD-J runtime, video nền hoặc phát đĩa đồng bộ trong Designer. Chưa xác nhận phát trên đầu Green House. Các kiểm tra tự động dùng cửa sổ off-screen và xử lý sự kiện AppKit, chưa thay cho nghiệm thu thao tác trực tiếp của người dùng.
