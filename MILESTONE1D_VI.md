# Milestone 1D — Media Compatibility & Preflight

Bản vá trên M1B, dựa trên OpenBDAuth 1.36.0, GPL-3.0. Bỏ qua M1C theo yêu cầu. Không thay đổi phiên bản hiển thị upstream.

## Thay đổi
- `core/media_preflight.py`: quét metadata hiện tại của các file nguồn bằng FFprobe (timeout 20 giây mỗi lần chạy, probesize/analyzeduration hữu hạn), dùng bộ phân tích SRT hiện có, PIL verify hình ảnh. Cache kết quả FFprobe trong một lần quét, không ghi/chuyển mã file.
- `gui/studio/export_dialog.py`: kiểm tra trong worker trước khi gọi export_disc/tsMuxeR. Lỗi chặn export, cảnh báo và thông tin ghi vào Export Log. Không lặp việc quét khi chỉnh sửa dự án. Thư mục đích có thể được tạo trước khi quét.
- `core/translations.py`: thông báo Anh/Đức, giữ nguyên M1B.
- `tools/check_media.py`: kiểm tra media độc lập (không xuất ISO). Exit 0: không lỗi media, 1: lỗi media, 2: lỗi đọc/chạy. Không thay thế kiểm tra sơ đồ điều hướng.
- `tests/test_milestone1d_media.py`: 24 ca, gồm ca tạo H.264/AC-3 thực bằng FFmpeg.
- `tests/test_export_dialog.py`: điều chỉnh ca export giả lập để stub gate mới và thêm ca đảm bảo lỗi gate chặn mux.

## Cài trên Mac (sau khi cài M1A và M1B)
Thoát M1B, lưu ZIP bản vá vào Downloads. Tạo bản sao mới, không ghi đè M1B.

```bash
bash <<'SETUP'
set -e
cd "$HOME/Downloads/Bluray-burn"
test -d OpenDisc-Studio-M1B
test -x OpenDisc-Studio-M1A/.venv/bin/python
mkdir OpenDisc-Studio-M1D
rsync -a --exclude='.venv/' --exclude='__pycache__/' OpenDisc-Studio-M1B/ OpenDisc-Studio-M1D/
unzip -o "$HOME/Downloads/OpenDisc-Studio-M1D-patch.zip" -d OpenDisc-Studio-M1D
cd OpenDisc-Studio-M1D
PYTHON="../OpenDisc-Studio-M1A/.venv/bin/python"
PYTHONPATH=. "$PYTHON" tests/test_milestone1d_media.py -v
OPENBDAUTH_FAKE_BURNER=1 "$PYTHON" main.py
SETUP
```

Kiểm tra một dự án đã lưu từ thư mục M1D:

```bash
../OpenDisc-Studio-M1A/.venv/bin/python tools/check_media.py "/đường dẫn/dự án.bdproj" --lang en
```

Kiểm thử Qt bổ sung trên Mac, khi không mở ứng dụng thử nghiệm:

```bash
PYTHONPATH=. ../OpenDisc-Studio-M1A/.venv/bin/python -m unittest tests.test_export_dialog -v
```

## Phạm vi và giới hạn
- Kiểm tra hiện tại dựa trên metadata, không giải mã toàn bộ phim, không chứng nhận BD-ROM, không kiểm tra bitstream/GOP đầy đủ hoặc sync AV/subtitle. Không sửa FPS của dự án, không encode/remux tự động, không kiểm tra UHD/BD-J. MVC vẫn dựa trên bộ kiểm tra 3D gốc, chỉ kiểm tra tồn tại/kích thước file phụ thuộc ở M1D.
- Một số codec hợp lệ trong tiêu chuẩn BD không được exporter hiện tại hỗ trợ (MetaBuilder khai báo AVC), vì vậy M1D chặn nguồn khác AVC; định dạng audio theo khai báo hiện hành. Dữ liệu không đọc được hoặc ffprobe hết thời gian chặn export; nếu metadata hạn chế hoặc có nhiều stream, cần kiểm tra thủ công. Các cảnh báo về FPS/level/pixel format/sample rate không chặn export; có thể cần Prepare hoặc kiểm thử trên đầu phát thực tế.
- Chỉ áp dụng gate tự động trong đường export giao diện, không sửa API export_disc dùng trực tiếp. CLI chỉ đọc media. Không có thao tác ghi/xóa đĩa.
- 66 ca tự động không giao diện chạy thành công (24 M1D + 13 M1A + 16 M1B + 13 video compliance); Qt, macOS 27 và JVC CU-BD5 chưa được kiểm thử trong môi trường thực thi. Dùng bản M1B để quay lại nếu cần; các bản dùng chung QSettings và môi trường Python M1A.
