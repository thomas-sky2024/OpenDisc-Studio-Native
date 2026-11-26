# OpenDisc Studio M5 — macOS & Apple Silicon, M5A–M5G

Cơ sở: OpenDisc-Studio-M4-full-source.zip (upstream OpenBDAuth 1.36.0, GPL-3.0).
Không thay đổi mux, authoring, chuẩn ISO, Audio CD, encoding hoặc ghi đĩa vật lý.

| Mục | Thực hiện |
|---|---|
| M5A | Runtime diagnostics: Python, kiến trúc tiến trình, đường dẫn công cụ và Mach-O slices trên macOS. Benchmark waveform 60 s (Linux x86_64). |
| M5B | Phát hiện tool Homebrew khi PATH thiếu; ưu tiên đường dẫn theo kiến trúc tiến trình, giữ bundled tool và PATH ưu tiên trước. Chưa benchmark ARM64, Metal hay VideoToolbox. |
| M5C | QThread cho Inspect Media độc lập và lớp kiểm tra profile khi import qua GUI; giữ xử lý nền export của M3/M4. Chưa di chuyển probe VideoTools cũ hay tất cả I/O ra background; hộp thoại chờ không có nút cancel. |
| M5D | LRU cache waveform RAM tối đa 16 mục; khóa bằng định danh/mtime/ctime/kích thước file và vùng preview. Kiểm tra nguồn thay đổi trong lúc đọc. Không dùng cache để quyết định export; chưa có incremental build BDMV/ISO. |
| M5E | Graphite/Blue, Classic/Amber; font hệ thống, checkbox có dấu, menu/list/log/tooltip, tiêu đề mastering và nút chính, alternating rows, logo theo devicePixelRatio, kích thước cửa sổ theo màn hình. Một số đồ họa cũ còn màu riêng; chưa đo trên Retina thật. |
| M5F | Menu bar macOS File/Mastering/Edit/View, Settings role và shortcut chuẩn, title file path, giữ chức năng Finder từ M3/M4. |
| M5G | QSettings cho giao diện (restart), default output folder, preview cache on/off/clear, runtime report. Cài đặt vẫn dùng namespace OpenBDAuth/Studio chung với các bản cũ. |

## Chạy trên Mac
Giải nén dưới ~/Downloads/Bluray-burn/OpenDisc-Studio-M5. Giữ môi trường Python M1A và sao chép tools/macos từ M4. Dùng đường dẫn tuyệt đối đến Python.

```sh
cd ~/Downloads/Bluray-burn/OpenDisc-Studio-M5
PYTHON="$HOME/Downloads/Bluray-burn/OpenDisc-Studio-M1A/.venv/bin/python"
"$PYTHON" tools/runtime_diagnostics.py
PYTHONPATH=. "$PYTHON" tests/test_milestone5_runtime.py -v
PYTHONPATH=. "$PYTHON" tests/test_milestone5_gui.py -v
OPENBDAUTH_FAKE_BURNER=1 "$PYTHON" main.py
```

Mở Project → Settings… hoặc menu Settings macOS (Command+, nếu được Qt ánh xạ). Sau khi thay appearance, đóng và mở lại. Mastering studio và Audio CD studio lấy thư mục output mặc định mới. Không cần tải hoặc tích hợp Open Burning Suite.

## Kiểm thử và giới hạn
329 test trong release suite (18 mới, 311 hồi quy); 8 test tìm external tools chạy riêng đều OK. Kiểm tra cú pháp Python. 4 test GUI mới được viết nhưng chưa chạy do thiếu PySide6. Môi trường Linux x86_64, thiếu tsMuxeR, chưa chạy GUI macOS/Retina, chưa ghi đĩa. Benchmark waveform synthetic 60 s, 600 bins: đọc 0.15845 s, cache 0.00071/0.00072 s; không phải benchmark Mac. Không thay đổi tiêu chuẩn đĩa hoặc cam kết tốc độ authoring. M5H/I .app/.dmg chưa triển khai.
