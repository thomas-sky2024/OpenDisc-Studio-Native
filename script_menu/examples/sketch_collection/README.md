# Menu theo phác thảo

Bộ sinh menu HTML/CSS/YAML theo ảnh phác thảo của người dùng, canvas 1920 × 1080.

- Trang Titles có thanh bên Titles / Settings / Play All và lưới sáu phim, tự phân trang.
- Mỗi phim có trang Chapters riêng, sáu chapter mỗi trang, giữ tên và ID đã có trong project.
- Settings mở ngay Audio & Subtitles của phim đầu tiên. Nút **Choose Film** cho phép đổi phim. Settings trong trang chapter mở đúng phim đang xem. Audio và phụ đề phân trang khi nhiều track. Có lựa chọn tắt phụ đề.
- Chọn audio hoặc phụ đề ở menu chính sẽ bắt đầu phát phim với lựa chọn đó theo hành vi hiện tại của OpenDisc. Lựa chọn còn lại giữ hành vi mặc định của engine. Trang này không mô phỏng trạng thái On/Off hoặc ngôn ngữ đang phát.
- Play All dùng chính sách `end_mode: chain`, nối các title theo thứ tự trong dữ liệu inspect và về menu sau title cuối. Play Film và chapter cũng tuân theo chính sách kết thúc chung này.
- Các ô Preview hiện là artwork đánh số. Để dùng khung hình thật, thêm ảnh PNG/JPEG vào thư mục source và sửa phần tử `.still` / `.preview-frame` trong HTML. Giữ nguyên kích thước nút.

## Dùng với project thật

Chạy từ thư mục repository OpenDisc-Studio-Native. Mỗi lần sinh hoặc build dùng một thư mục đầu ra mới.

```sh
.venv/bin/python tools/script_menu.py inspect /path/Concert.bdproj > /path/title-data.json
.venv/bin/python script_menu/examples/sketch_collection/generate.py /path/title-data.json /path/MyMenuSource
.venv/bin/python tools/script_menu.py validate /path/MyMenuSource
.venv/bin/python tools/script_menu.py build /path/MyMenuSource /path/Concert.bdproj /path/MyMenuBuild --simulate
```

Có thể mở `MyMenuSource` bằng **Script Menu → Open Source…** trong Native, rồi chọn **Build + Test…** với project gốc. Sau khi đổi title/chapter/track, sinh lại source từ dữ liệu inspect mới hoặc cập nhật các liên kết theo ID.

File `disc.yaml` được ghi theo cú pháp JSON, là cú pháp hợp lệ của YAML. Mọi trang dùng ID thật lấy từ `inspect`, không suy đoán từ tên hoặc thứ tự chapter.

Bố cục đĩa dùng HTML/CSS tĩnh, các nút có ba trạng thái normal / selected / activated và điều hướng remote do compiler tính từ vị trí. Tên phim, chapter và track dài được cắt gọn trong nút. Bộ sinh kiểm tra giới hạn 60 trang của compiler trước khi ghi đầu ra.

## Xem và chọn thử phụ đề trong trình duyệt

```sh
.venv/bin/python script_menu/examples/sketch_collection/preview.py /path/MyMenuSource /path/BrowserPreview
```

Mở `BrowserPreview/main.html`, bấm **Settings**. Cột **Subtitles** có các track của phim và **Off**. Các nút radio cho phép chọn thử ngôn ngữ, mỗi nhóm chỉ có một lựa chọn. Preview mặc định chọn audio đầu tiên và phụ đề Off, trạng thái áp dụng trong trang preview hiện tại. Bản HTML source cho đĩa vẫn dùng các action audio/subtitle của OpenDisc. Chọn **Choose Film** để đổi title.

Các bản demo dùng tên và ID có tiền tố `demo-` cùng đường dẫn media mẫu để kiểm tra phần mềm. Thay bằng dữ liệu inspect của project thật trước khi mastering. Kiểm tra mô phỏng không thay thế kiểm tra đĩa trên đầu phát vật lý.

## Kiểm tra bản phác thảo ngày 27/11/2026

Đã render đủ 15 trang mẫu, kiểm tra các trạng thái nút bằng compiler OpenDisc, schema, phân trang và liên kết chuyển trang trong trình duyệt. Các ví dụ một title và sáu title đều tới được các title trong mô phỏng, báo 0 lỗi / 0 cảnh báo nhưng chạm giới hạn 10.000 trạng thái. Chưa xác nhận kiểm tra toàn bộ đường đi HDMV. Vì vậy chưa có compiled project được phát hành cho mẫu này và cần kiểm tra tiếp trước khi mastering.
