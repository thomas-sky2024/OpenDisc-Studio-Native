# Milestone 1E — Drive capabilities & burn log

Bản vá áp dụng lên M1DPlus, giữ GPL-3.0 và các module trước. Không thay đổi chuẩn authoring hoặc tự encode media.

- macOS: đọc firmware từ drutil list -xml, giữ nguyên danh sách CD/DVD/BD-Write do drutil info công bố. Không suy đoán DL/XL từ -R/-RE. Không rõ = ?. Dung lượng BD được tính từ số block backend báo cáo, không suy ra chính xác số lớp. Màn hình ISO > BD-50 không còn báo quá lớn một cách tuyệt đối.
- Ghép ổ với hdiutil burn -list theo tên duy nhất và đường dẫn IOService duy nhất. Nếu không xác định được, chặn ghi. Đọc lại ổ, phôi, dung lượng, trạng thái xóa và tốc độ ngay trước khi gọi hdiutil burn. Hai phôi có cùng trạng thái có thể không phân biệt được; không thay phôi hoặc rút ổ khi ghi. Nếu tên hệ thống báo khác nhau, có thể chặn cả ổ hợp lệ; gửi Copy diagnostics để cải thiện.
- Không dùng tốc độ cũ nếu phôi mới không công bố hỗ trợ. Auto dùng danh sách tốc độ, hoặc giao backend chọn nếu không có danh sách (hdiutil dùng max hiện có).
- Burn log: UTC timestamp, backend, snapshot thông tin ổ/phôi, yêu cầu verify/erase, kết quả và giai đoạn; nút Save log lưu nội dung log hiện có (tối đa 5000 dòng). Log có đường dẫn file cá nhân, xem trước khi chia sẻ.
- SHA-256: CLI đọc file ảnh thông thường; không đọc thiết bị thô, không tự tạo ảnh đọc lại. Verify sau ghi vẫn là cơ chế gốc của backend. Hash trùng chỉ xác nhận hai file giống nhau, không tự chứng minh đĩa vật lý đã ghi đúng.
- Chưa thêm CD-DA/DVD/Data burning, BDXL thực nghiệm, đọc Media ID, quick/full format độc lập, raw readback macOS, hay nâng cấp UHD authoring. Không chặn ISO lớn chỉ vì >50GB trong preflight; không đảm bảo backend/hardware/ISO authoring hỗ trợ XL.

## Cài đặt
Giải nén bản vá vào bản sao M1DPlus. Dùng Python .venv từ M1A. Chạy tại thư mục dự án:

    PYTHONPATH=. ../OpenDisc-Studio-M1A/.venv/bin/python tests/test_milestone1e_burn.py -v
    OPENBDAUTH_FAKE_BURNER=1 ../OpenDisc-Studio-M1A/.venv/bin/python main.py

Đọc phần cứng thật, không ghi/xóa:

    PYTHONPATH=. ../OpenDisc-Studio-M1A/.venv/bin/python tools/disc_diagnostics.py --drives

Hash ISO hoặc đối chiếu file ảnh đã đọc lại:

    PYTHONPATH=. ../OpenDisc-Studio-M1A/.venv/bin/python tools/disc_diagnostics.py --iso /path/source.iso --compare /path/readback.iso

Exit code 0: thành công/trùng; 1: lỗi; 2: không trùng (hoặc lỗi tham số). Kiểm thử trong Linux không có PySide6; xem báo cáo. Không chạy lệnh ghi/xóa ổ thật.
