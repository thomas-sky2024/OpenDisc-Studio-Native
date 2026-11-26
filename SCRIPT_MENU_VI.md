# OpenDisc Studio S — Scriptable Disc Authoring (HDMV pilot)

Nền: OpenDisc Studio V, GPL-3.0. Bản V không sửa. Không chuyển Swift, không MCP. Không ghi đĩa hay encode lại A/V chính. HTML là nguồn thiết kế offline, không chạy trên đầu phát.

## Cài đặt
Dùng Python venv hiện có (M1A) hoặc venv riêng có requirements.txt. Cài thêm `python -m pip install -r script_menu/requirements.txt` và `python -m playwright install chromium`. Nếu đã có Chromium, có thể đặt biến `OPENDISC_CHROMIUM` là đường dẫn executable. Trình render phụ thuộc phiên bản Chromium và font có trên hệ thống; để reproducible nên cố định phiên bản/browser/fonts. Chỉ chạy template tin cậy; sandbox Jinja/CSP/route blocking không phải sandbox hệ điều hành chống input thù địch. Không nhúng JavaScript. Không tự tải tài nguyên bên ngoài.

## Dùng GUI
Disc → Main Menu → Inspector → Menu objects/layers → Professional tools → Script Menu Studio…
New template hoặc Open source folder (có disc.yaml). Sửa HTML/CSS/YAML, Save source, Build + test. Chọn thư mục đầu ra mới nằm ngoài folder nguồn. GUI chạy build qua tiến trình riêng, xem ảnh preview sau build; không phải live editing theo từng phím. Mở compiled.bdproj như dự án mới, giữ nguyên folder PNG đi kèm; dùng M3 để xuất ISO/BDMV rồi đưa sang Open Burning Suite. Không thay đổi project gốc. Code là nguồn chính, chỉnh GUI không tự sinh lại HTML. Nếu chỉnh media/title cần build lại. GUI chưa chạy trực tiếp do thiếu Qt.

## Dùng CLI
```
python tools/script_menu.py init /path/MenuSource --template concert --popup
python tools/script_menu.py inspect /path/project.bdproj
python tools/script_menu.py validate /path/MenuSource
python tools/script_menu.py build /path/MenuSource /path/project.bdproj /path/NewBuild --simulate
python tools/script_menu.py verify /path/NewBuild
python tools/script_menu.py test /path/NewBuild/compiled.bdproj
```
Có 3 template concert/cinema/minimal; `--popup` bật template nhiều trang (Songs, Chapters, Audio, Subtitles, Resume). Mặc định popup tắt, tránh ép mọi project vào profile thử nghiệm. CLI inspect trả metadata stable IDs, không yêu cầu agent sửa project binary. `AGENTS.md` là đặc tả thao tác cho agent. Schema tại `script_menu/schema.json`.

## Output
`compiled.bdproj`, `menu-model.json` (IR JSON với stable IDs), `menus/`, `popups/`, `report.json`, `asset-checksums.json`, `simulation.txt` nếu chạy simulation. PNG gồm background, Normal/Selected/Activated cho mỗi button, preview đầy đủ từng trạng thái CSS, và `hdmv-preview.png` được đọc từ stream IGS thật trong BDMV mô phỏng. Không phải ISO phim thật. Chọn các ảnh đã render để đối chiếu vì palette HDMV giới hạn 254 màu hữu dụng trong compiler hiện tại; nền chính mã hóa riêng thành video menu bằng pipeline có sẵn. Các file report/checksum không ghi vào disc structure.

## Hạng mục
S1 spec HTML/CSS/YAML + JSON Schema; S2 Chromium + DOM; S3 Jinja + metadata/phân trang; S4 tách PNG 3 trạng thái/kiểm tra tái hợp; S5 action khai báo và điều hướng D-pad; S6 tích hợp HDMV; S7 popup HDMV đa trang (pilot 2D AVC 1080p23.976/24, một PlayItem); S8 BD-J chưa thực hiện (không có runtime, Xlet, BDJO đã kiểm chứng); S9 editor + preview sau build (không phải live WYSIWYG); S10 simulator và report trạng thái, chưa step debugger đầy đủ; S11 CLI init/inspect/validate/build/test/verify; S12 MCP bỏ; S13 AGENTS.md; S14 3 starter template; S15 mô phỏng HDMV, chưa dual engine, chưa player thật.

## Giới hạn
Không arbitrary JS, không CSS animation/transition, không SVG trực tiếp, không video HTML; nền static, có thể dùng PNG từ PSD/SVG. Popup không có lớp décor độc lập ngoài hình nút; ngoài nút phải trong suốt. Chỉ hỗ trợ một chính sách kết thúc chung `keep|chain|single|repeat`, không biến/if runtime. Jinja if là build-time. Main menu được dựng lại trong bản sao, không đồng bộ hai chiều. Popup cần build lại nếu media thay đổi; ánh xạ stable IDs khi export. Existing first-play trailer chain bị chặn để không vô tình thay đổi. D-pad tự động hoặc explicit. Thời lượng/bitstream, menu vật lý, disc BDA cần kiểm tra riêng.

## Kiểm thử thực tế môi trường phát hành
13 kiểm thử S (bao gồm Chromium thực và parse stream IGS/MPLS, popup mở/đóng và chọn audio) thành công; 347 kiểm thử hồi quy V/M1–M5 thành công. Thử thêm full popup cho 1 film/2 chapter/2 audio/1 subtitle: 5 popup pages, 841 trạng thái, 0 lỗi/warnings, không truncate. Chưa chạy PySide6, tsMuxeR, libbluray playback, Open Burning Suite, đầu phát thật. Không chứng nhận BDA. Renderer Chromium trên Linux; GUI/macOS cần kiểm thử tại máy người dùng. Bộ kiểm thử sử dụng film placeholder và không đụng thiết bị vật lý.
