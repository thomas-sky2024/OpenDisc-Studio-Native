# OpenDisc Studio M3 — Professional Disc Mastering & Export

Mã nguồn GPL-3.0 trên nền M2FG. Bộ ghi cũ giữ nguyên; M3 không gọi ổ đĩa vật lý và không tích hợp Open Burning Suite.

## Sử dụng
Project → Mastering & Export Studio… → Current Blu-ray project / Existing 2D BDMV disc root / Data source folder.
Chọn ISO image, Disc folder, Master package (ISO + folder); chọn dung lượng và đường dẫn. Add job, Run queue. Nếu không có job, Run queue thêm cấu hình hiện tại. Dự án được snapshot khi thêm job, file nguồn được đọc khi chạy. Mỗi job tạo thư mục master độc lập; khi lỗi, queue dừng và giữ job chưa hoàn thành. Review log trước khi chọn Allow reviewed warnings. Không ghi đè master cũ. Copy burning input path để chọn đúng ISO hoặc thư mục đĩa trong Open Burning Suite. Không đưa cả Reports vào đĩa. Tính năng ghi đĩa Legacy vẫn ở Burn.

## Hạng mục
- M3A: GUI + CLI manager; ba dạng đầu ra.
- M3B: HD 2D dùng engine mux hiện có, kiểm tra BDMV rồi tạo UDF 2.50. MVC chỉ ISO theo luồng gốc để không rebuild mất SSIF; không xuất folder/package MVC mới. Profile UHD, DVD-Video, CD-DA chưa có authoring mới.
- M3C: kiểm tra MPLS/CLPI/M2TS, chapter reference, simulator HDMV, CRC/checksum UDF anchor/LVD, revision, final size. Không chứng nhận BDA; không kiểm tra hết bitstream.
- M3D: SHA-256 + manifest + báo cáo/log + snapshot project (không chứa media gốc).
- M3E: staging cùng volume, ước lượng free space, dọn staging khi exception; khi force quit có thể sót .m3-staging-*; chỉ dọn thư mục thuộc job đã dừng, không xóa khi đang chạy. Không khôi phục tiến trình mux.
- M3F: hàng đợi tuần tự trong phiên GUI, không cache tự động, chưa incremental build. Verify master có sẵn trước khi dùng lại.
- M3G: data folder, native UDF 2.50, ISO9660/Joliet bằng hdiutil (macOS) hoặc xorriso (Linux nếu có). Native writer giới hạn Latin-1 và số entry/dir (một sector); dùng data folder nếu không tương thích. Không dùng UDF 2.50 cho CD/DVD data preset. Chưa kiểm thử lệnh hdiutil/xorriso thực tế. Các preset capacity chỉ là giá trị tham chiếu; kiểm tra phôi thật ở OBS.
- M3H: ISO/folder phù hợp định dạng tài liệu OBS: https://svengdk.github.io/OpenBurningSuite/burning . Có kiểm thử đọc UDF bằng libudfread độc lập khi có thư viện, so SHA-256 các file được liệt kê. Thiếu thư viện ghi NOT_RUN, không PASS. Chưa chạy OBS, GUI Mac, tsMuxeR hoặc ghi/phát đĩa thật. ISO9660/MVC full readback chưa thực hiện.
- M3I: final report phân biệt phạm vi kiểm tra và giới hạn. Không đánh dấu READY FOR BURNING một cách vô điều kiện.

## CLI (từ thư mục M3)
```
python tools/master_disc.py export --project /path/movie.bdproj --out ~/Downloads/Bluray-burn/Exports --label MOVIE --format package --capacity BD-50
python tools/master_disc.py export --data /path/data --out ~/Downloads/Bluray-burn/Exports --label DATA --format package --capacity BD-50
python tools/master_disc.py export --data /path/data --out ~/Downloads/Bluray-burn/Exports --label DATA --format iso --capacity CD-700 --data-filesystem iso9660
python tools/master_disc.py verify /path/MASTER
python tools/master_disc.py verify-mounted /path/MASTER /Volumes/DISC
```
--allow-warnings chỉ sau khi đã đọc log. verify-mounted dùng ảnh đĩa đã mount read-only bằng công cụ OS, không tự mount hoặc ghi đĩa. Có thể có file do OS tạo thêm; verify báo khác biệt. File Reports/disc-files.json chứa hash payload bên trong ISO, chỉ có ở nhánh 2D/data. SHA256SUMS.txt chứa hash payload công bố (ISO, file thư mục), không gồm báo cáo. Không phải chữ ký số. Folder mode chỉ tính dung lượng payload, chưa có overhead ISO.

## Kiểm thử
```
PYTHONPATH=. python tests/test_milestone3_mastering.py -v
python tools/test_m2_release.py
```
Tests M3 dùng file tạm, ảnh UDF thật, parser độc lập (nếu có), BDMV giả lập cấu trúc và bridge mux mocked. Không chứng minh phim phát được. PySide6 và tsMuxeR thiếu trong container nên chưa có test GUI/end-to-end thực tế. Hãy kiểm tra trên Mac, dùng một project ngắn và thử nhập ISO vào Open Burning Suite trước khi ghi BD-RE.
