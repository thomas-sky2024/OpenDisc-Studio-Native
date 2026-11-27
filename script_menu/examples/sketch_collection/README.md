# Menu theo phác thảo

Bộ sinh HTML/CSS/YAML 1920 × 1080 cho OpenDisc. Mỗi title có một video, các chapter và những track audio/phụ đề thuộc title đó.

## Phân cấp

- **Main** có bốn mục Chọn phim, Play All, Settings chung, Thông tin thêm.
- **Chọn phim** hiển thị sáu phim mỗi trang. Chọn một phim để mở trang riêng của phim đó.
- **Trang phim** hiển thị chapter của phim đang chọn, phân trang sáu chapter. Nút Cài đặt phim mở đúng tập assets của phim này.
- **Cài đặt phim** hiển thị các track audio và phụ đề có trong dữ liệu input. Track phụ đề có thêm lựa chọn Off. Phim không có phụ đề sẽ hiện thông báo và không tạo lựa chọn phụ đề giả.
- **Settings chung** hiển thị chế độ phát và thứ tự áp dụng cho toàn bộ phim. Cấu hình được đặt khi sinh/build menu, xem mục bên dưới.
- **Thông tin thêm** chứa thông tin nguồn của bộ sưu tập. Từ đây mở trang Faluninfo TV với ảnh webpage toàn màn hình. Nút quay lại trở về Thông tin thêm.

## Dùng với project thật

Chạy từ repository OpenDisc-Studio-Native. Dùng thư mục mới cho mỗi lần sinh và build.

```sh
.venv/bin/python tools/script_menu.py inspect /path/Concert.bdproj > /path/title-data.json
.venv/bin/python script_menu/examples/sketch_collection/generate.py /path/title-data.json /path/MyMenuSource --end-mode chain --provider-image /path/webpage.png
.venv/bin/python tools/script_menu.py validate /path/MyMenuSource
.venv/bin/python tools/script_menu.py build /path/MyMenuSource /path/Concert.bdproj /path/MyMenuBuild --simulate
```

Mở `MyMenuSource` bằng **Script Menu → Open Source…** trong Native. Sau khi đổi title/chapter/track, sinh lại source từ dữ liệu inspect mới. Các nút dùng ID thật từ inspect.

`--end-mode chain` phát liên tục, `single` phát một phim rồi về menu, `repeat` lặp cả bộ. Một chính sách áp dụng cho các title, kể cả khi phát từ chapter. Theo chính sách, nút phát trên Main lần lượt có nhãn Play All, Phát phim đầu tiên hoặc Lặp toàn bộ. Engine hiện dùng một chính sách kết thúc chung khi authoring.

Thứ tự mặc định theo danh sách inspect. Có thể truyền `--order film_id_2 film_id_1 ...`, liệt kê mỗi ID đúng một lần. Thứ tự này được dùng cho danh sách phim, Play All và trang Settings chung. Đặt chế độ và thứ tự bằng các tùy chọn này rồi sinh lại menu để phần hiển thị và `disc.yaml` thống nhất.

Settings chung trên đĩa hiện hiển thị cấu hình đã build. Chỉnh chế độ hoặc sắp xếp thứ tự trực tiếp bằng remote cần thêm hỗ trợ trong engine. Các nút audio/phụ đề trong Cài đặt phim dùng action OpenDisc để bắt đầu title tương ứng với lựa chọn đó.

## Preview trình duyệt

```sh
.venv/bin/python script_menu/examples/sketch_collection/preview.py /path/MyMenuSource /path/BrowserPreview
```

Mở `BrowserPreview/main.html`. Đi theo **Chọn phim → Film → Cài đặt phim** để chọn thử audio hoặc phụ đề. Preview mặc định audio đầu tiên và phụ đề Off. Radio chỉ áp dụng trong trang preview hiện tại. Settings chung chỉ chứa cấu hình phát/thứ tự, tách khỏi audio/phụ đề.

## Trang nguồn

Ảnh PNG webpage được sao chép vào `assets/provider-webpage.png`. CSS dùng `object-fit: cover` và `object-position: center top` để phủ kín 1920 × 1080, giữ phần đầu webpage và cắt phần dưới. Có lớp tối ở cuối ảnh để đọc tên **Faluninfo TV** và URL `https://tv.faluninfo.net/`. URL trên trang đĩa hiển thị bằng chữ.

Ảnh do người dùng cung cấp, giữ quyền của chủ sở hữu nội dung. Ảnh không được đưa vào Git. Khi tái tạo menu, truyền lại đường dẫn ảnh gốc.

## Nội dung mẫu và kiểm tra

Các ô phim đánh số là placeholder. Để dùng khung hình thật, thêm PNG/JPEG vào source và sửa `.still` / `.preview-frame`, giữ nguyên kích thước nút. Tên phim và ID demo cần thay bằng dữ liệu project thật trước khi mastering.

Đã kiểm tra render ba trạng thái nút, các liên kết trình duyệt và cấu trúc phân trang. Mô phỏng HDMV bản trước chạm giới hạn 10.000 trạng thái với 0 lỗi / 0 cảnh báo, chưa kiểm tra hết đường đi. Phân cấp mới cần kiểm tra mô phỏng đầy đủ và phát đĩa vật lý trước khi coi là hoàn thiện authoring.
