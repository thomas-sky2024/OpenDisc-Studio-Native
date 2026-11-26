# M2FG — Multi-title playlist & HDMV Pop-up pilot

Bản tích lũy dựa trên M2. Giữ nguyên media chính. M1C vẫn bỏ qua.

## Sử dụng
- Disc > Main Menu > Inspector > Menu objects / layers > Professional tools > Multi-title playlist.
- Import từng video thành Film Node trước, chọn thứ tự bằng số phân cách dấu phẩy. Chọn một chính sách kết thúc cho toàn bộ nhóm: Play All/from selected, Single then return hoặc Repeat. Mỗi trang 6 title. Không tự nối file hoặc encode. Không ghi đè end link tùy chỉnh. Một playlist tự sinh mỗi dự án; xóa menu đã tạo và reset end links trước khi tạo lại. Không hỗ trợ Play All và Play Single đồng thời trong cùng nhóm.
- Professional tools > Experimental HDMV popup > bottom hoặc side. Mặc định off. Áp dụng mọi title 2D trong dự án. Tạo IGS out-of-mux, MPLS, M2TS, CLPI và BACKUP; đọc lại kiểm tra. Yêu cầu playlist đơn, AVC 1080p23.976/24, STC 0, không extension, không multi-angle, secondary streams hay IG có sẵn. Nếu không phù hợp, dừng export. Không thay đổi main A/V. Không phải chứng nhận BDA hay bảo đảm đầu phát.
- Simulator có phím Pop-up Menu. D-pad, OK, Close, Songs, Chapters, Audio, Subtitles; nút Top Menu có sẵn trên remote. Simulator dùng ảnh tĩnh, không mô phỏng thời gian phát thật.
- Multi-PlayItem mới là research builder, `tools/build_sequence_mpls.py --output /path/new.mpls /path/BDMV/PLAYLIST/00001.mpls /path/BDMV/PLAYLIST/00002.mpls`. Chỉ playlist cùng disc, STN khớp byte; không sửa BDMV, không tự nối index, không cam kết seamless.

## Kiểm thử
- `PYTHONPATH=. python tests/test_milestone2fg.py -v`
- `PYTHONPATH=. python tests/test_milestone2fg_gui.py -v` (cần PySide6).
- `python tools/test_m2_release.py --gui` (nhóm hồi quy).
- Kiểm thử ISO dùng placeholder bytes, chỉ xác nhận UDF/BDMV; không phải ISO phát được. Cần tsMuxeR trên Mac để xuất phim thật. Chưa kiểm thử thiết bị vật lý.
- Nên dùng dự án ngắn 2 title, AVC 1080p24, 2 audio và PGS, bật popup rồi xuất BDMV/ISO; mở bằng đầu phát hỗ trợ menu HDMV. Dùng phôi BD-RE DL không có dữ liệu quan trọng, kiểm tra ổ và dung lượng trước ghi. Chỉ ghi/xóa sau khi xác nhận thủ công. Test cả mở/đóng, song selection, audio, subtitle, chapter, end link, Top Menu và verify.

## Giới hạn
M2F++ chưa tích hợp vào authoring hoặc seamless. M2G3 chỉ 2 bố cục tự sinh, không có canvas editor riêng. M2G7 chưa kiểm thử ISO phát thật, BD-RE DL hoặc đầu phát. GUI chưa chạy trong môi trường build thiếu PySide6. Tính năng experimental mặc định tắt. Không đưa vào workflow production cho đến khi kiểm thử thực tế.
