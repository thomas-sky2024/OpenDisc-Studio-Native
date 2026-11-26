# OpenDisc Studio — Milestone 1B

Bản vá dựa trên M1A (OpenBDAuth 1.36.0, GPL-3.0). Không đổi định dạng `.bdproj`, không đổi engine ghi đĩa. Chỉ chứa các file thay đổi và kiểm thử mới; giữ các tài nguyên và công cụ đi kèm M1A.

## Cài và chạy

Thoát M1A trước. Tải OpenDisc-Studio-M1B-patch.zip vào ~/Downloads. Tạo bản sao M1A, bỏ qua môi trường ảo (venv không nên di chuyển), rồi áp bản vá. Dùng Python đã cài sẵn của M1A:

```bash
cd ~/Downloads/Bluray-burn
mkdir OpenDisc-Studio-M1B
rsync -a --exclude='.venv/' --exclude='__pycache__/' OpenDisc-Studio-M1A/ OpenDisc-Studio-M1B/
unzip -o ~/Downloads/OpenDisc-Studio-M1B-patch.zip -d OpenDisc-Studio-M1B
cd OpenDisc-Studio-M1B
PYTHON="$HOME/Downloads/Bluray-burn/OpenDisc-Studio-M1A/.venv/bin/python"
PYTHONPATH=. "$PYTHON" tests/test_milestone1_safety.py -v
PYTHONPATH=. "$PYTHON" tests/test_milestone1b_recovery.py -v
PYTHONPATH=. "$PYTHON" tests/test_milestone1b_gui.py -v
OPENBDAUTH_FAKE_BURNER=1 "$PYTHON" main.py
```

Nếu thư mục M1B đã tồn tại, dùng thư mục mới hoặc sao lưu trước khi áp bản vá. Không xóa M1A vì M1B sử dụng Python của M1A.

## Chức năng

- Project menu → Autosave settings: mặc định 60 giây, cho phép 0 (tắt) đến 3600 giây; 0 dừng timer nhưng giữ bản snapshot đã có cho đến khi lưu/bỏ thay đổi.
- Project menu → Recover project: chọn một snapshot còn lại từ phiên trước. Hộp thoại cũng xuất hiện khi mở app nếu tìm thấy snapshot có thể phục hồi. Cancel giữ snapshot.
- Bản snapshot là JSON riêng chứa trạng thái DiscProject, không sao chép file video/audio, không thay thế bản `.bdproj` chính, không phục hồi lịch sử Undo/Redo, queue encoding hoặc tiến trình ghi đĩa.
- Khi khôi phục, dự án được đánh dấu chưa lưu và Save mở Save As với hậu tố `-recovered.bdproj`. Đường dẫn media được khôi phục theo dự án gốc.
- Một snapshot gần nhất cho mỗi phiên; không có lịch sử nhiều phiên bản theo thời gian. Mỗi phiên có khóa file hệ điều hành để không hiện snapshot đang được ứng dụng khác sử dụng.
- Khi lưu chính thành công, undo về trạng thái sạch, chuyển dự án sau xác nhận hoặc đóng bình thường có xác nhận bỏ thay đổi, snapshot phiên đó được dọn. Snapshot hỏng không tự xóa. File `.lock` rỗng có thể còn lại; không xóa khi ứng dụng đang chạy.
- macOS: thư mục dự kiến `~/Library/Application Support/OpenBDAuth/recovery-m1b/` (Qt GenericDataLocation quyết định đường dẫn thực tế). Bản vá vẫn dùng QSettings chung của ứng dụng gốc, với key mới `recovery/interval_seconds`.
- Autosave phụ thuộc timer Qt, có thể trễ khi GUI bị bận; thay đổi kể từ snapshot thành công cuối cùng có thể mất. Không đảm bảo phục hồi khi ổ đĩa hỏng hoặc mất điện trước khi hệ thống ghi bền vững.

## Thử phục hồi thủ công trên macOS

1. Mở M1B bằng giả lập burner, tạo dự án thử, đổi tên hoặc thêm menu. Không mở dự án đang làm thật.
2. Chọn Autosave settings = 5 giây. Đợi thông báo Recovery snapshot saved.
3. Force Quit đúng cửa sổ ứng dụng thử, không chọn Discard thông thường.
4. Mở lại M1B. Chọn bản snapshot, xác nhận nội dung và Save As tên mới.
5. Đổi interval về 60 giây. Kiểm tra file gốc (nếu có) không đổi. Không ghi đĩa thật.

## Kiểm thử

Linux: 16 kiểm thử M1B core và 13 kiểm thử M1A đều thành công. 5 kiểm thử GUI đã bổ sung nhưng chưa chạy vì môi trường thiếu PySide6. Chưa xác nhận macOS 27, Windows, hoặc ổ JVC vật lý. Mã Python được kiểm tra compileall. Các thay đổi UI chưa được xác minh trực tiếp.
