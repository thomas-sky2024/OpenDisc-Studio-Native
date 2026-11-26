# OpenDisc Studio M4 – Audio CD Mastering

Tích lũy M3, giữ nguyên GPL-3.0. Không gọi ổ quang, không tự chuyển mã media. Menu Project → Audio CD Mastering Studio… là dự án độc lập với Blu-ray (.cdproj). Có thể lưu và mở lại, thêm nhiều WAV, chỉnh thứ tự, metadata, duplicate range để dùng album WAV liên tục, trim bằng offset mẫu, preview waveform stereo. Autosave M1B vẫn dành cho .bdproj; chưa áp dụng cho .cdproj.

## Chuẩn đầu vào và bố cục
- WAV RIFF PCM signed 16 bit, 44100 Hz, stereo, little endian; PCM extensible hợp lệ cũng được chấp nhận. Không nhận trực tiếp FLAC/AAC/AIFF/ALAC/DSD; chuẩn bị bên ngoài từ bản master tốt nhất. Không có encoder trong M4.
- 75 sectors/s; 588 sample frames stereo/sector, 2352 bytes/sector. Track từ 1–99, profile bảo thủ yêu cầu tối thiểu 4 giây PCM thật sau INDEX 01; 74/80 phút danh nghĩa (không overburn).
- Zero gaps mặc định. Silence gap (sectors): 150 = 2 giây, được ghi dưới dạng PCM 0 trước INDEX 01, có INDEX 00. Source INDEX 00: dùng chính mẫu PCM đầu của range, không thêm silence. Không dùng đồng thời cả hai. Track 1 có INDEX 01 = 0; lead-in và pregap đầu do recorder quản lý; không HTOA.
- Chỉ thêm zero samples cuối track nếu checkbox Pad final sector được bật và người dùng xác nhận cảnh báo; không cắt mẫu ngầm. Với album liên tục, dùng các range kề nhau và sector aligned, không chèn padding ở điểm nối. Có thể duplicate range để chia một WAV dài thành nhiều track; điền start/end exclusive bằng số sample frames (44,100/s).
- Waveform đọc toàn bộ range để tìm min/max L/R theo các bin; không edit gain, không phát audio hoặc kéo marker trực tiếp. Báo min/max và số mẫu full-scale trong manifest; đó là dấu hiệu có thể clipping, không khẳng định clipping.
- TITLE/PERFORMER, ISRC, CATALOG (13 chữ số) ghi vào CUE; không tạo CDTEXTFILE packs nhị phân, không kiểm chứng subchannel/lead-in. UTF-8 có cảnh báo tương thích. Kiểm tra cú pháp ISRC, không tra registry.

## Output
- BIN/CUE: Album.bin (CUE BINARY little endian) + Album-bin.cue.
- WAV/CUE: Album.wav + Album-wav.cue; direct WAV/CUE burning chưa xác nhận.
- Both: cả hai bộ, cùng PCM. Master directory duy nhất, staged cùng output, không ghi đè master trước. Reports/project.cdproj (tham chiếu nguồn), manifest.json, mastering-report.txt, burn-instructions.txt, SHA256SUMS.txt. Không ghi cả master folder lên CD.
- Đọc lại payload, đối chiếu từng đoạn PCM, zero gap/pad và offsets CUE; SHA256 file và PCM. Không phải chứng nhận Red Book toàn diện.

## Open Burning Suite
Dùng Write / Burn Disc và chọn Album-bin.cue, để Album.bin cùng thư mục. DAO/SAO, không thêm gap, kiểm tra track order, thời lượng, INDEX 00/01, metadata, và audio verification. Kiểm tra cách burner diễn giải little endian và lead-in/pregap. Chưa chạy OBS trực tiếp, không đảm bảo ghi CD-Text/ISRC vật lý, chưa xác nhận với CU-BD5/macOS 27. Tài liệu: https://svengdk.github.io/OpenBurningSuite/burning và https://svengdk.github.io/OpenBurningSuite/verification.

## CLI
Tại thư mục chứa main.py:
```
python tools/audio_cd_master.py inspect /path/Track.wav
python tools/audio_cd_master.py validate /path/Album.cdproj
python tools/audio_cd_master.py export /path/Album.cdproj /path/Exports --format both
python tools/audio_cd_master.py verify /path/AudioCD_Master_...
python tools/create_audio_cd_demo.py /path/new-demo-directory
PYTHONPATH=. python tests/test_milestone4_audio_cd.py -v
PYTHONPATH=. python tests/test_milestone4_gui.py -v
python tools/test_m4_release.py
```
Dùng --accept-warnings cho CLI export nếu đã xem cảnh báo. Test GUI cần PySide6. Không test ổ quang thật. M4 giữ nguyên bộ ghi Legacy và các giới hạn M3/M2FG.
