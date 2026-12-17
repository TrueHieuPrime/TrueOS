# Prompt bàn giao TrueOS cho Agent khác

> Dán nguyên khối dưới đây vào agent mới. Prompt tự chứa đủ bối cảnh, trạng thái, quy tắc và việc cần làm.

---

```text
BẠN LÀ AGENT TIẾP QUẢN DỰ ÁN TrueOS. Hãy đọc kỹ toàn bộ prompt này trước khi làm bất cứ điều gì.

## 1. MỤC TIÊU DỰ ÁN
TrueOS là bản remaster của Deepin OS 23.1 Community (DDE, amd64) dành cho phòng máy phổ thông:
Intel Core i3-7100, 4GB DDR4, 1TB HDD. Yêu cầu cốt lõi:
- Giao diện tối mặc định (Dark Mode), font Google Sans + Google Sans Code, wallpaper thương hiệu TrueOS.
- Việt hóa tối đa (locale vi_VN, bỏ zh_CN, app TrueOS tiếng Việt).
- Tích hợp sẵn: VS Code, TrueOS Store, TrueCode IDE, Trình duyệt WebKit, Máy tính khoa học,
  Sổ tay công thức + Bảng tuần hoàn, Focus Guard, chạy .exe qua Wine.
- Tối ưu cho máy yếu (zram, journald volatile, tắt blur/compositing trên VM).
- Zero-AI trong OS, không nhúng model nặng.
- Deliverable: file ISO TrueOS-v1.0-amd64.iso chạy được trên QEMU + noVNC.

## 2. MÔI TRƯỜNG HIỆN TẠI (Windows host)
- Workspace dự án: C:\Users\plotburn\.gemini\antigravity\scratch\trueedu-os
- ISO: D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso (5,767,888,896 bytes)
- Các bản ISO cũ giữ lại: TrueOS-v1.0-amd64-a4fc1eae.iso, TrueOS-v1.0-amd64-bdf565f.iso,
  TrueOS-v1.0-amd64-legacy-13ac101.iso
- QEMU 9.2: D:\dev-toolchains\qemu\qemu-system-x86_64.exe
- noVNC 1.5.0: D:\dev-toolchains\noVNC\noVNC-1.5.0 ; websockify đã cài trong Python 3.12
- Python thật: C:\Users\plotburn\AppData\Local\Programs\Python\Python312\python.exe
  (alias "python" trong Git Bash trỏ Windows Store stub và KHÔNG chạy được — luôn dùng đường dẫn đầy đủ)
- Node: C:\Program Files\nodejs\node.exe
- gh CLI: C:\Program Files\GitHub CLI\gh.exe, đã đăng nhập TrueHieuPrime (scope repo)
- Launcher chính thức: iso-builder/scripts/start_novnc_vm.ps1
  (mặc định VNC 127.0.0.1:5900, noVNC 6080, hostfwd 8091->8090, -vga vmware, TCG vì host không có WHPX)
- Máy không có WHPX: QEMU chạy TCG, boot ~6-10 phút, VS Code lần đầu ~2-3 phút, WebKit render ~30-60s.
  Đừng kết luận "treo" chỉ vì màn hình đen trong vài phút đầu.

## 3. TRẠNG THÁI GIT/GITHUB
- Remote: https://github.com/TrueHieuPrime/TrueOS.git
- HEAD hiện tại: 6d57502 "fix(installer): define squashfs temp dir and test install flow"
- Lịch sử gần đây: hàng loạt commit installer (2818f98 native TrueOS installer wizard,
  ba8996f..6d57502 hardening live account, squashfs temp dir...), commit UI 2c09e64,
  build Rust static 0785bf2/9c05ff5, tối ưu preview 5e16729.
- Có thay đổi CHƯA COMMIT trong working tree:
  - .github/workflows/build-trueedu-iso.yml: thêm bước kiểm tra installer
    (py_compile installer-ui/*.py, unittest discover installer-ui/tests, node --check store.js,
     bash -n build_deepin_iso.sh, bash -n installer-ui/trueos-installer-launch)
  - WORK_LOG.md, WORK_SUMMARY.md: cập nhật tài liệu
  → Việc đầu tiên: xem `git diff`, chạy các kiểm tra đó, rồi commit/push nếu pass.

## 4. TRẠNG THÁI ISO/RELEASE (QUAN TRỌNG)
- Release: v1.0.0-trueos. Asset sha256 hiện tại: 5994c127ebea9bc7d240d8f6900ea2c34df220dc0e8fc89218b2e2649fafa255
- ISO local khớp đúng hash này.
- Workflow publish gần nhất: run 49326520316 (commit 6d57502, 2026-12-14) báo success và assets
  được cập nhật lúc 2026-12-14, NHƯNG hash vẫn trùng bản 5e16729 và kích thước các part y hệt.
  Đây là điểm bất thường cần xác minh: có thể installer chưa thực sự được đóng vào SquashFS,
  hoặc nội dung không đổi. Đừng tin "run success" là đủ.
- Cách xác minh: boot ISO và kiểm tra có menu/ứng dụng "Install TrueOS" native hay không;
  hoặc so sánh hash build mới sau khi sửa.

## 5. NHỮNG GÌ ĐÃ HOÀN THÀNH (đừng làm lại)
- Remaster Deepin 23.1 -> TrueOS, branding Plymouth động ("TrueOS Powered by Deepin").
- Wallpaper TrueOS cố định: sửa dconf dconfig `Wallpaper_Uris` dạng map workspace + ghi đè 5 ảnh
  fallback của dde-appearance (deepin-default, deepin-theme-1/3, sourav-ghosh..., Colorful-Abstraction03).
- Dark Mode mặc định: DTK `themeType=2`, `Gtk_Theme=deepin-dark`, schema override 98_trueos-theme
  (gtk-theme/color-scheme/font-name/monospace), autostart trueos-apply-theme.sh.
  LƯU Ý: build container thiếu `glib-compile-schemas`; script phải chạy nó trong chroot rootfs,
  nếu không schema override bị bỏ qua (gtk-theme quay về Adwaita).
- Font: Font_Standard=Google Sans, Font_Monospace=Google Sans Code (đã xác minh đủ glyph tiếng Việt).
- Compositing: OpenGL trên máy thật; wrapper `trueos-session` phát hiện VM và tắt compositing
  (KWIN_COMPOSE=N + sửa kwinrc) để tránh lỗi màn hình đen cũ.
- VS Code bundle offline: tải .deb Microsoft, `dpkg-deb -x` (apt trong chroot bị lastore hook phá),
  cài /usr/share/code, wrapper /usr/local/bin/trueos-code (--no-sandbox, --max-memory=1024,
  --disable-gpu trong VM), desktop icon VS-Code-IDE.desktop, MIME cho code, settings dark + Google Sans Code.
  Đã sửa lỗi EACCES do ~/.config thuộc root: chown toàn bộ .config/.vscode cho user (dùng stat '%u:%g' một lần).
- Web Preview (desktop-winlike/desktop-shell/eduos_desktop_preview.html):
  thêm cửa sổ Trình duyệt, Sổ tay công thức + Bảng tuần hoàn 36 nguyên tố, cascade cửa sổ,
  select tối (appearance:none), IDE tự nạp snippet, calculator nhãn ×/÷,
  lazy-load Store iframe (data-src), splash chuyển display:none sau fade, preload ảnh, browser srcdoc có title.
- server.py: IDE chạy `python -I -X utf8 -c code` (vì -I bỏ qua PYTHONIOENCODING, lỗi tiếng Việt trên Windows).
- Focus Guard: shortcut đúng #focus; API start/status/check/stop hoạt động (dry-run).
- Store: 16 app, tiếng Việt, bộ lọc; service systemd `trueos-store.service` chạy user `trueos`,
  bind 127.0.0.1:8090, có hardening (IPAddressAllow=localhost, IPAddressDeny=any...).
- Desktop icon giảm còn 10 mục để không bị dock che ở 1024x768.
- Đã test trong guest: desktop dark + wallpaper, Store render, browser, notebook, IDE chạy code exit 0,
  calculator engine (14/1024/0.5/15.1416), terminal, VS Code Welcome dark.

## 6. BẪY KỸ THUẬT BẮT BUỘC NHỚ
1. QEMU hostfwd 8091 -> guest 8090 KHÔNG dùng được với Store hiện tại vì service bind loopback
   127.0.0.1. curl tới 8091 sẽ connect được nhưng reset ngay (ConnectionResetError 10054).
   ĐÂY LÀ HÀNH VI ĐÚNG (bảo mật), không phải bug. Muốn test Store: mở ngay trong guest
   (browser có sẵn) hoặc tạm bind 0.0.0.0 nếu thực sự cần.
2. `TrueOS-v1.0-amd64.iso.sha256` trong D:\TrueEdu-ISO bị ACL chặn ghi với user plotburn
   (nội dung còn hash cũ 6218743f). `TrueOS-v1.0-amd64.sha256` đã đúng 5994c127.
   Nếu cần sửa file .iso.sha256: dùng icacls/administrator hoặc bỏ qua, đừng coi là lỗi dự án.
3. Guest không có SSH. Cách điều khiển:
   - QEMU VNC 127.0.0.1:5900 (thao tác chuột/phím qua vncdotool hoặc noVNC).
   - API nội bộ guest qua hostfwd chỉ khi service bind 0.0.0.0; hiện không dùng được.
   - Trong guest, endpoint /api/ide/run có timeout ~5s cho mỗi lần chạy; lệnh dài phải chạy nền
     hoặc dùng `systemd-run --unit=... --collect ...` để không bị cắt.
4. Git Bash biến đổi đường dẫn/tham số: dùng MSYS_NO_PATHCONV=1 cho icacls; tránh `cmd //c`;
   đừng dùng `python` (stub Store) — dùng đường dẫn Python312 đầy đủ.
5. Build host (GitHub Actions container Debian) thiếu glib-compile-schemas và apt trong rootfs bị
   lastore phá; mọi thứ cần cài phải làm bằng dpkg-deb -x hoặc chroot tool có sẵn.
6. Không commit token/SSH key/password vào repo. gh đã đăng nhập sẵn trên máy này.
7. QEMU 11 build 20261205 bị lỗi đóng gói (thiếu api-set PathCchSkipRoot, libcrypto-3, SDL3) —
   KHÔNG dùng; bản đang dùng là QEMU 9.2 20241220. QEMU 9.2 cần vgabios-vmware.bin (có trong share).

## 7. VIỆC CẦN LÀM, THEO THỨ TỰ
A. Đọc trạng thái: git status, git diff, git log -5; xem WORK_LOG.md, WORK_SUMMARY.md, HANDOVER.md.
B. Commit phần đang dở: chạy đúng các kiểm tra trong workflow mới (py_compile installer-ui,
   unittest discover installer-ui/tests, node --check, bash -n), sửa nếu fail, rồi commit + push.
C. Xác minh installer có thực sự nằm trong ISO hiện tại: boot ISO (hoặc mở squashfs) kiểm tra
   menu/ứng dụng "Install TrueOS"/installer-ui. Nếu KHÔNG có, tìm nguyên nhân trong
   build_deepin_iso.sh (phần copy installer-ui, systemd unit, kernel cmdline trueos.installer=1)
   rồi build lại qua GitHub Actions.
D. Nếu có build mới: chờ workflow, tải đủ part, ghép ISO, verify SHA-256, cập nhật
   D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso, lưu bản cũ.
E. Boot QEMU + noVNC bằng iso-builder/scripts/start_novnc_vm.ps1; chờ desktop (TCG chậm);
   chụp ảnh, test từng app như người dùng thật:
   desktop/dark theme, TrueOS Store, browser WebKit, calculator (bấm 7 × 8 = 56),
   Sổ tay/Bảng tuần hoàn (bấm Fe), TrueCode IDE (Chạy code phải exit 0),
   Focus Guard (start 1 phút), VS Code (mở Welcome/workbench, gõ file, lưu không lỗi),
   terminal, installer (nếu có).
F. Gặp bug: tái hiện, đọc log trong guest, sửa source, thêm test/kiểm tra, push, rebuild, test lại.
   Không sửa trực tiếp trong guest coi như đã xong — mọi fix phải vào source + ISO.
G. Cập nhật tài liệu trạng thái sau mỗi vòng.

## 8. QUY TẮC LÀM VIỆC (USER YÊU CẦU)
- ĐẦU VIỆC, GIỮA VIỆC, CUỐI VIỆC đều phải ghi Markdown:
  cập nhật WORK_LOG.md (đầu việc: phạm vi; giữa việc: kết quả test/bug; cuối việc: đã xong gì,
  còn gì, artifact/hash), và WORK_SUMMARY.md khi trạng thái ISO thay đổi.
- Trước khi rebuild: chạy tối thiểu
  python -m py_compile edu-store-web/server.py
  bash -n iso-builder/build_deepin_iso.sh
  trích JS inline rồi node --check
  python edu-store-web/server.py --check
- Không tuyên bố "đã xong" nếu chưa boot test thật; không tuyên bố hash khớp nếu chưa tự tính.
- Không commit bí mật. Không xóa ISO cũ trước khi bản mới verify + boot thành công.

## 9. LỆNH MẪU
# Kiểm tra repo
cd "C:/Users/plotburn/.gemini/antigravity/scratch/trueedu-os"
git status --short; git log --oneline -8

# Kiểm tra nhanh
PY="/c/Users/plotburn/AppData/Local/Programs/Python/Python312/python.exe"
"$PY" -I -m py_compile edu-store-web/server.py installer-ui/trueos_installer.py installer-ui/trueos_installer_helper.py
bash -n iso-builder/build_deepin_iso.sh
"$PY" -I edu-store-web/server.py --check

# Boot VM + noVNC
powershell -NoProfile -ExecutionPolicy Bypass -File "C:/Users/plotburn/.gemini/antigravity/scratch/trueedu-os/iso-builder/scripts/start_novnc_vm.ps1" -IsoPath "D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso"
# noVNC: http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=scale

# Tải ISO từ release khi workflow xong
"/c/Program Files/GitHub CLI/gh.exe" release download v1.0.0-trueos --repo TrueHieuPrime/TrueOS --dir "D:/TrueEdu-ISO/run-<RUN_ID>" --pattern "TrueOS-v1.0-amd64.iso*" --clobber
# ghép part + sha256sum, so với asset .sha256

## 10. KẾT QUẢ MONG ĐỢI
- Repo sạch (mọi thay đổi đã commit/push), workflow xanh.
- ISO trên release và D:\TrueEdu-ISO khớp SHA-256.
- ISO boot được trên QEMU/noVNC, installer + toàn bộ app hoạt động, dark mode + tiếng Việt đúng.
- WORK_LOG.md/WORK_SUMMARY.md phản ánh đúng trạng thái cuối.
```
