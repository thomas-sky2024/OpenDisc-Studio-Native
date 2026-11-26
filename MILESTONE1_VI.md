# OpenDisc Studio – Milestone 1A (bản thử nghiệm mã nguồn)

Ngày sửa: 25/11/2026. Dựa trên OpenBDAuth 1.36.0, commit ZIP gốc `8eb7eadca2e0da02c6e64485e497b71655a4957e`. Giữ nguyên tên ứng dụng, phiên bản upstream, giấy phép GPL-3.0 và thông báo bản quyền. Đây không phải bản phát hành chính thức của OpenBDAuth.

## Thay đổi

- `core/atomic_json.py`: ghi JSON vào tệp tạm cùng thư mục đích, flush/fsync trước khi thay thế nguyên tử bằng os.replace. Dọn tệp tạm khi lỗi thông thường. Giữ mode POSIX của file cũ khi thay thế; không đảm bảo giữ tất cả metadata, ACL hoặc extended attributes. Không phải autosave, không bảo đảm chống mất điện hoặc lỗi ổ lưu trữ; thay thế nguyên tử còn phụ thuộc filesystem.
- `core/disc_model.py`, `core/project_state.py`: cả hai đường lưu dự án dùng helper trên, giữ schema hiện tại và cách xử lý đường dẫn media.
- `gui/burn/page.py`: Verify mặc định bật với cấu hình mới. Giữ lựa chọn đã lưu từ trước; người dùng vẫn có thể tắt. Không sửa lệnh ghi đĩa hoặc default cấp backend.
- `modules/burn/fake.py`: thêm khả năng mô phỏng BD-RE 50 GB trong test (không thay đổi backend thật).
- `tests/test_burn.py`: cập nhật kỳ vọng Verify và thêm kiểm thử tắt Verify (chưa chạy vì thiếu Qt).
- `tests/test_milestone1_safety.py`: 13 kiểm thử không cần Qt, gồm lỗi lưu, Unicode, symlink, quyền file, giới hạn BD-25/50 và XML giả lập macOS.

## Kết quả kiểm thử

41 pass, 2 skip trong 43 ca chạy được (13 mới + 4 legacy + 26 upstream chọn lọc, trong đó 2 ca chỉ chạy Windows). Kiểm tra cú pháp thành công. Xem `MILESTONE1_TEST_RESULTS.txt`. Không chạy toàn bộ test GUI vì môi trường Linux thiếu PySide6 và không cài được từ nguồn package khả dụng. Không kiểm thử phần cứng, không ghi/xóa đĩa, chưa build .app/.dmg. Không khẳng định BD-RE DL hoạt động trên CU-BD5; XML test là dữ liệu giả lập, không phải capture phần cứng.

## Thử trên macOS (không sửa ứng dụng đã cài)

Giải nén vào thư mục riêng, mở Terminal ở thư mục có main.py. Dùng Python 3.12 nếu đã cài, hoặc Python 3 tương thích yêu cầu upstream. Lệnh cài đặt cần Internet:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python tools/fetch_tools.py
PYTHONPATH=. python tests/test_milestone1_safety.py -v
OPENBDAUTH_FAKE_BURNER=1 python main.py
```

Chế độ fake không ghi ổ thật. Lưu dự án thử thành file .bdproj mới, mở lại, kiểm tra các đường dẫn media. Kiểm tra checkbox Verify (nếu ứng dụng cũ đã lưu tùy chọn tắt thì vẫn tắt). Không dùng file dự án quan trọng để thử nghiệm; app thử nghiệm vẫn dùng QSettings của OpenBDAuth, có thể đọc/ghi tùy chọn chung của app đã cài. Đừng chạy song song khi thử. Chạy toàn bộ tests sau khi cài phụ thuộc: `QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -t .`.

## Công việc tiếp theo

1. Autosave định kỳ và Crash Recovery: snapshot độc lập, hỗ trợ dự án chưa có tên, không ghi đè bản chính, khôi phục có xác nhận; test mất điện giả lập, mở nhiều cửa sổ, discard và save-as.
2. Kiểm tra GUI thật trên macOS 27 và CU-BD5: đọc thông tin firmware, media, dung lượng sector, tốc độ, Verify; dùng đĩa BD-RE trống/đĩa thử sau khi có xác nhận.
3. Preflight video/audio, lịch sử ghi và báo cáo chẩn đoán, i18n tiếng Việt, giao diện menu. Chưa triển khai các mục này.
