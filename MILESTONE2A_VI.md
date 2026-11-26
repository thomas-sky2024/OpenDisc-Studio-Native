# M2A — Menu Object Manager

Tích lũy M1A, M1B, M1D, M1D+, M1E; bỏ qua M1C theo yêu cầu. GPL-3.0.

Trong Disc workspace, chọn một node menu. Inspector có mục Menu objects / layers:
- Xem media nền và nguồn kế thừa từ Main Menu, mở thuộc tính nền bằng nút Menu & background properties.
- Danh sách các nút theo thứ tự lưu trong project; hiển thị loại, đích và dấu ★ cho nút focus ban đầu, ⚠ nếu đích tham chiếu không tồn tại. Không phải kiểm tra đầy đủ tính tiếp cận/điều hướng.
- Hover để xem hình học X/Y/W/H. Chọn một hoặc nhiều hàng để chỉnh sửa bằng Inspector hiện có.
- Tìm theo tên, loại, đích, ID. Tìm kiếm không làm thay đổi dự án hay lựa chọn; nếu có lựa chọn bị ẩn, Inspector vẫn chỉnh toàn bộ lựa chọn. Dùng Select shown hoặc Menu & background properties để thay lựa chọn trước khi chỉnh. Duplicate bị khóa khi lựa chọn bị ẩn.
- Duplicate selection dùng controller sẵn có, hỗ trợ Undo/Redo. Thu gọn panel bằng tiêu đề.

Không thêm z-order, layer đồ họa tùy ý, visibility/lock xuất đĩa hay chức năng PSD. Không sửa engine HDMV, schema dự án, quy trình mux hoặc encode. Không thay tên/phiên bản upstream trong giao diện.

Kiểm thử trên Mac, từ thư mục M2A:
```
PYTHON="$HOME/Downloads/Bluray-burn/OpenDisc-Studio-M1A/.venv/bin/python"
PYTHONPATH=. "$PYTHON" tests/test_milestone2a_objects.py -v
PYTHONPATH=. "$PYTHON" tests/test_milestone2a_gui.py -v
OPENBDAUTH_FAKE_BURNER=1 "$PYTHON" main.py
```

GUI Qt chưa chạy ở môi trường Linux thiếu PySide6. Không có thử nghiệm ghi đĩa vật lý hay chứng nhận Blu-ray. Dùng thư mục riêng, giữ M1A/M1E để rollback.
