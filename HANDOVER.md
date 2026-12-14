# Tài Liệu Bàn Giao Dự Án TrueOS (Agent Handover)

**Thời điểm bàn giao:** `2026-12-08 08:25 (+07:00)`  
**Trạng thái hệ thống:** **ĐÃ TẠM DỪNG TOÀN BỘ** (mọi tiến trình nền `:8090`, `:6080`, `:5900` và GitHub Actions run `47961506169` đã được dừng sạch để giải phóng tài nguyên cho Agent tiếp quản).

---

## 1. Tổng Quan Dự Án & Yêu Cầu Cốt Lõi Của User

- **Tên dự án:** **TrueOS** (trước đó là `EduOS` / `TrueEdu-OS`) — Ghi nhận bản quyền hiển thị: **`TrueOS Powered by Deepin`**.
- **Nền tảng gốc:** **Official Deepin OS 23.1 Community (`amd64`, DDE — Deepin Desktop Environment)** (`https://mirrors.edge.kernel.org/deepin-cd/23.1/amd64/deepin-desktop-community-23.1-amd64.iso`).
- **Phần cứng mục tiêu cần tối ưu:** Phòng máy phổ thông **Intel Core i3-7100 | 4GB DDR4 RAM | 1TB SATA HDD** (Zero-Blur / tắt `backdrop-filter: blur`, tắt OpenGL compositing nặng, bật `zram zstd 50%`, `journald Storage=volatile 32M`, `--low-ram`, cooldown ghi log bảo vệ HDD).
- **Ràng buộc kiến trúc:** **Zero-AI trong OS** (không nhúng mô hình AI/numpy/scipy nặng vào hệ điều hành), phông chữ **`Google Sans`** & **`Google Sans Code`** toàn hệ thống, giao diện **Eye-Care Dark Mode** sát thiết kế Deepin 23.
- **Repository GitHub (Đã chuyển sang Public & đổi tên):**
  - URL: `https://github.com/TrueHieuPrime/TrueOS` (`visibility: PUBLIC`)
  - Tài khoản `gh` CLI đang đăng nhập: `TrueHieuPrime`
  - Tuyệt đối **KHÔNG** commit bất kỳ API key / token nào vào repo.

---

## 2. Môi Trường & Đường Dẫn Trên Máy Host (Windows)

| Thành phần | Đường dẫn thực tế trên máy |
| :--- | :--- |
| **Thư mục mã nguồn (Workspace)** | `C:\Users\RealTrueHieu\.gemini\antigravity\scratch\trueedu-os` |
| **Rust / MinGW Toolchain** | `D:\dev-toolchains\cargo\bin` & `D:\dev-toolchains\mingw64\bin` (`RUSTUP_HOME=D:\dev-toolchains\rustup`, `CARGO_HOME=D:\dev-toolchains\cargo`) |
| **QEMU x86_64** | `D:\dev-toolchains\qemu\qemu-system-x86_64.exe` |
| **noVNC 1.5.0** | `D:\dev-toolchains\noVNC\noVNC-1.5.0` (chạy qua `python -m websockify`) |
| **Thư mục chứa file ISO đầu ra** | `D:\TrueEdu-ISO\` (hiện có bản cũ `EduOS-Deepin-v1.0-amd64.iso` nặng `5,559,128,064` bytes từ commit `069077d`) |
| **8 Bộ Design Skills đã cài** | `C:\Users\RealTrueHieu\.gemini\config\skills\` và `.agents/skills/` (đã thêm `.agents/` vào `.gitignore`) |

---

## 3. Những Công Việc ĐÃ HOÀN THÀNH & ĐÃ KIỂM THỬ

### 3.1. Đã commit & push lên `TrueHieuPrime/TrueOS` (`HEAD = 5cc163b`)
1. **Tách nền Logo TrueOS & Hiệu ứng xuất hiện Logo (Loading Screen):**
   - Ảnh gốc user tải lên đã lưu tại `iso-builder/assets/trueos-logo-source.jpg`.
   - Đã tách sạch nền trắng bằng thuật toán un-premultiply alpha matting (không viền trắng trên nền tối `#0d1016`), xuất thành:
     - `iso-builder/assets/trueos-logo.png` & `edu-store-web/public/trueos-logo.png` (`512x512`, full biểu tượng + chữ `TrueOS`).
     - `iso-builder/assets/trueos-mark.png` & `edu-store-web/public/trueos-mark.png` (`256x256`, riêng biểu tượng sách-T + tia sáng).
   - **Plymouth Boot Loading Screen động (`iso-builder/assets/generate_branding.py` + `iso-builder/build_deepin_iso.sh`):**
     - Sinh chủ đề Plymouth `script` tại `/usr/share/plymouth/themes/trueos/` (`trueos.plymouth` + `trueos.script` 50fps: hiệu ứng Logo bay lên + mờ dần vào `cubic ease-out`, hào quang thở nhịp nhàng, thanh tiến trình chạy ngang và dòng chữ **`TrueOS Powered by Deepin`** xuất hiện lệch pha).
     - Đóng gói kèm module `script.so` vào `trueos-plymouth-overlay.cpio.gz` nối trực tiếp vào cuối `/live/initrd-6.6` và `/live/initrd` để hiệu ứng hiển thị ngay từ giây đầu tiên khi boot ISO.
   - **Web / Desktop Preview Loading Screen (`desktop-winlike/desktop-shell/eduos_desktop_preview.html`):**
     - Overlay `#trueosBootSplash` chạy keyframe xuất hiện Logo + hào quang + thanh tiến trình + `TrueOS Powered by Deepin` (Zero-Blur, thuần `transform`/`opacity`), có thể bấm vào huy hiệu góc trái trên để phát lại.
2. **Sửa lỗi Màn hình đen (Black Screen) khi boot trên QEMU / noVNC / VirtualBox:**
   - Cấu hình `/etc/xdg/kwinrc` & `/etc/skel/.config/kwinrc`: `Backend=XRender`, `Enabled=false`, `OpenGLIsUnsafe=true`, tắt plugin blur.
   - Thêm `/etc/profile.d/trueos-gfx-safe.sh` và drop-in `lightdm.service.d/99-trueos-vm-gfx.conf`: luôn đặt `KWIN_COMPOSE=N`, `QSG_RENDER_LOOP=basic`, và tự động bật `QT_QUICK_BACKEND=software` + `LIBGL_ALWAYS_SOFTWARE=1` khi phát hiện DMI máy ảo (`QEMU`, `Bochs`, `VirtualBox`, `VMware`, `KVM`) — khắc phục triệt để lỗi màn hình đen do QML/QtQuick OpenGL của `lightdm-deepin-greeter` và `dde-kwin`.
   - Tắt DPMS/BlankTime X11 (`90-trueos-nodpms.conf`), ép phiên X11 (`user-session` tự dò từ `/usr/share/xsessions`), thêm `timeout 40` (4 giây tự động boot) cho ISOLINUX & `timeout=4` cho GRUB, kèm mục menu dự phòng `Safe Graphics / nomodeset`.
   - Cập nhật `iso-builder/scripts/start_novnc_vm.ps1`: đổi mặc định sang **`-vga vmware`** (tương thích hoàn hảo với `vmwgfx` KMS & `xserver-xorg-video-vmware` có sẵn trong Deepin 23.1) và forward cổng `127.0.0.1:8091 -> :8090`.
3. **Xóa sạch chữ tiếng Trung (`zh_CN`) trong Menu Boot, Hệ thống & Bộ cài (`deepin-installer`):**
   - Viết lại hoàn toàn `/boot/grub/grub.cfg`, `/isolinux/live.cfg`, `/isolinux/menu.cfg` sang `locales=vi_VN.UTF-8 keyboard-layouts=us timezone=Asia/Ho_Chi_Minh` và tiêu đề **TrueOS v1.0**.
   - Khóa `/etc/default/locale`, `/etc/locale.conf`, `/etc/locale.gen` (`vi_VN.UTF-8` + fallback `en_US.UTF-8` qua `LANGUAGE=vi_VN:vi:en_US:en` để mọi chuỗi thiếu bản dịch tiếng Việt sẽ hiển thị tiếng Anh thay vì tiếng Trung!).
   - Vá cấu hình `/etc/deepin-installer/deepin-installer.conf` và toàn bộ file `.ini`/`.conf`/`.json` trong `/usr/share/deepin-installer` từ `zh_CN` -> `vi_VN.UTF-8` / `en_US`, múi giờ `Asia/Ho_Chi_Minh`.
   - Xóa autostart bộ gõ tiếng Trung Sogou & `deepin-manual.desktop`; cấu hình sẵn `fcitx5` dùng bàn phím `us` + bộ gõ tiếng Việt **`unikey`** (`fcitx5-unikey` đã có sẵn trong ISO gốc).
4. **Đổi tên đồng bộ sang TrueOS & Public Repo:**
   - Toàn bộ giao diện `TrueOS Store`, `TrueCode IDE`, `TrueOS Desktop`, `.desktop` launchers, `.github/workflows/build-trueedu-iso.yml` (xuất `TrueOS-v1.0-amd64.iso` lên release `v1.0.0-trueos`), `README.md`.
   - Đã chạy pass `cargo test --workspace` (21/21 pass), `python edu-store-web/server.py --check` (HTTP 200 OK), `node --check`, `scripts/run_demo.ps1 -Fast` (exit 0).

---

### 3.2. Các thay đổi ĐANG LÀM DỞ trên Working Tree (Chưa commit — Cần Agent tiếp quản hoàn thiện nốt!)

Ngay sau khi push `5cc163b`, User gửi thêm yêu cầu mới:
> *"thêm cái này làm hình nền mặc định + cài sẵn vài công cụ học tập như máy tính cầm tay,... vào máy trước, thiếu cả trình duyệt nữa"*

**Phát hiện kỹ thuật cực kỳ quan trọng từ `live/filesystem.manifest` của Deepin 23.1 base ISO:**
- Base ISO Deepin 23.1 **KHÔNG cài sẵn trình duyệt web nào** (không có `org.deepin.browser`, `firefox`, hay `chromium` trong SquashFS!), **NHƯNG ĐÃ CÓ SẴN:**
  - `deepin-calculator` (`6.0.1` — có chế độ Khoa học), `deepin-editor` (`6.5.7`), `deepin-reader` (`6.5.2` đọc PDF), trọn bộ `libreoffice` (`24.2.0` kèm gói tiếng Việt `libreoffice-l10n-vi`: Writer, Calc, Impress, Draw, Math), `gcc-13`, `python3.12`, `python3-gi`, `libwebkit2gtk-4.1-0`, `libqt6webenginewidgets6`.

**Những file đã chuẩn bị sẵn trên ổ đĩa (uncommitted trong `git status`):**
1. `iso-builder/assets/trueos-default-wallpaper.png` (`1920x1080` PNG) & `iso-builder/assets/trueos-default-wallpaper.jpg` (`1920x1080` JPEG quality 95, `243,681` bytes) — đã upscale sắc nét từ bức ảnh hình nền TrueOS màu xanh đậm User tải lên (`media_1796692880048_0268f222.png`).
2. `edu-store-web/public/trueos-wallpaper.jpg` (`243,681` bytes) + đã thêm route `GET /trueos-wallpaper.jpg` và self-check vào `edu-store-web/server.py`.
3. `demo-kit/desktop/trueos-browser.desktop` & `demo-kit/desktop/trueos-calculator.desktop` — shortcut Tiếng Việt cho **Trình duyệt Web** và **Máy tính Khoa học**.

---

## 4. Danh Sách Công Việc Cụ Thể Cho Agent Tiếp Quản (Next Steps)

Agent tiếp quản chỉ cần thực hiện tuần tự **4 bước** sau:

### Bước 1: Hoàn thiện tích hợp Hình nền mặc định + Trình duyệt + Bộ công cụ học tập vào `iso-builder/build_deepin_iso.sh`
1. **Hình nền mặc định TrueOS (`trueos-default-wallpaper.jpg` / `.png`):**
   - Copy `iso-builder/assets/trueos-default-wallpaper.jpg` đè lên:
     - `$ROOTFS/usr/share/backgrounds/deepin/desktop.jpg`
     - `$ROOTFS/usr/share/backgrounds/default_background.jpg`
     - `$ROOTFS/usr/share/wallpapers/deepin/desktop.jpg`
   - Copy `iso-builder/assets/trueos-default-wallpaper.png` đè lên:
     - `$ROOTFS/usr/share/backgrounds/deepin/trueos-default.png`
     - `$ROOTFS/usr/share/wallpapers/deepin/desktop.png`
   - Trong `/usr/local/bin/trueos-autostart-browser.sh` (chạy khi vào DDE), gọi đồng thời `gsettings` và DBus DDE 23 (`org.deepin.dde.Appearance1` / `com.deepin.daemon.Appearance`) trỏ tới `file:///usr/share/backgrounds/deepin/desktop.jpg` để đảm bảo 100% hình nền mới hiển thị ngay lần boot đầu tiên.
2. **Cài sẵn Trình duyệt Web & Bộ công cụ học tập trong `chroot "$ROOTFS"`:**
   - Mount `/proc`, `/sys`, `/dev/pts` và copy tạm `/etc/resolv.conf` vào `$ROOTFS`, chạy `apt-get update` và cài đặt (`apt-get install -y --no-install-recommends`):
     - **Trình duyệt Web:** `firefox-esr` (hoặc `firefox` / `chromium` / `epiphany-browser` + `gir1.2-webkit2-4.1`; kiểm tra linh hoạt bằng `apt-cache show` để tránh lỗi nếu tên gói khác nhau trên kho `beige` của Deepin 23).
     - **Công cụ học tập cài sẵn:**
       - Máy tính cầm tay khoa học: `qalculate-gtk`, `galculator` (kết hợp cùng `deepin-calculator` đã có sẵn).
       - Bảng tuần hoàn Hóa học: `gperiodic`.
       - Lập trình & Toán học: `geany`, `g++`, `thonny`, `python3-tk`.
   - Dọn sạch `apt-get clean` và `umount -lf` `/dev/pts`, `/sys`, `/proc` trước khi chạy `mksquashfs`!
   - Viết 2 script điều phối `/usr/local/bin/trueos-browser` (ưu tiên `chromium` / `firefox` / `firefox-esr` / `org.deepin.browser` / `epiphany`, kèm fallback trình duyệt nhẹ Python GTK+WebKit2) và `/usr/local/bin/trueos-calculator` (ưu tiên `qalculate-gtk` -> `galculator` -> `deepin-calculator`).
   - Đặt sẵn các biểu tượng `.desktop` ra màn hình nền (`/etc/skel/Desktop/` và `/home/*/Desktop/`): **Trình duyệt Web**, **Máy tính Khoa học**, **TrueOS Store**, **TrueCode IDE**, **Bảng tuần hoàn Hóa học** (`gperiodic.desktop`), **LibreOffice Writer / Math**, **Geany IDE**.

### Bước 2: Cập nhật giao diện Web Preview (`desktop-winlike/desktop-shell/eduos_desktop_preview.html`)
- Đổi nền `#wallpaper` sang ảnh thật `/trueos-wallpaper.jpg` (`background: #081226 url('/trueos-wallpaper.jpg') center/cover no-repeat`).
- Bổ sung cửa sổ **Máy tính Khoa học** (`sin, cos, tan, log, ln, √, xʸ, π`) và **Trình duyệt / Sổ tay công thức & Bảng tuần hoàn** ngay trên Dock của `/desktop` để bản Web Preview đồng bộ 100% với bản ISO.

### Bước 3: Kiểm thử cục bộ & Push lên `TrueHieuPrime/TrueOS` để build ISO
Chạy kiểm thử trên PowerShell (nhớ chuẩn hóa LF `\n` cho mọi file `*.sh` trước khi commit!):
```powershell
Set-Location C:\Users\RealTrueHieu\.gemini\antigravity\scratch\trueedu-os
python -m py_compile edu-store-web\server.py iso-builder\assets\generate_branding.py
python edu-store-web\server.py --check
cargo test --workspace
```
Sau khi kiểm tra không có khóa bí mật nào (`git diff`), commit & push lên `origin main`:
```powershell
git add -A
git commit -m "feat(trueos): set default TrueOS wallpaper and preinstall browser & study tools"
git push origin main
```

### Bước 4: Tải ISO từ GitHub Release & Khởi chạy lại QEMU + noVNC
- Theo dõi GitHub Actions workflow `Build TrueOS v1.0 Live ISO` hoàn tất (~20 phút), xuất các file `TrueOS-v1.0-amd64.iso.part.*` và `TrueOS-v1.0-amd64.iso.sha256` lên Release `v1.0.0-trueos`.
- Tải về `D:\TrueEdu-ISO\`, ghép file và đối chiếu mã băm SHA-256:
  ```powershell
  gh release download v1.0.0-trueos --repo TrueHieuPrime/TrueOS --dir D:\TrueEdu-ISO\trueos-parts --clobber
  cmd /c "copy /b D:\TrueEdu-ISO\trueos-parts\TrueOS-v1.0-amd64.iso.part.* D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso"
  Get-FileHash D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso -Algorithm SHA256
  ```
- Khởi chạy lại Web Preview (`:8090`) và máy ảo QEMU (`-vga vmware`) + noVNC (`:6080`):
  ```powershell
  powershell -ExecutionPolicy Bypass -File iso-builder\scripts\start_novnc_vm.ps1 -IsoPath D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso
  ```
  Truy cập kiểm tra trực quan tại: `http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=scale`
