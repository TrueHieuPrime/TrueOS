# TrueOS — Tóm tắt công việc

**Ngày cập nhật:** 2026-12-17  
**Repository:** `TrueHieuPrime/TrueOS`  
**ISO cuối đã build:** `TrueOS-v1.0-amd64.iso`  
**Commit cuối đã build:** `5e16729`

## 1. Đã hoàn thành

### Build và phát hành ISO

- Đã cài GitHub CLI `gh` v2.106.1, đăng nhập tài khoản `TrueHieuPrime` và cấu hình `gh auth setup-git`.
- Đã push các commit lên `main`.
- Workflow cuối `48680110523` hoàn tất thành công với commit `5e16729`.
- ISO cuối đã tải, ghép và xác minh SHA-256:

```text
5994c127ebea9bc7d240d8f6900ea2c34df220dc0e8fc89218b2e2649fafa255
```

- File ISO chuẩn hiện tại:

```text
D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso
```

- Các bản ISO cũ được giữ lại:

```text
D:\TrueEdu-ISO\TrueOS-v1.0-amd64-a4fc1eae.iso
D:\TrueEdu-ISO\TrueOS-v1.0-amd64-bdf565f.iso
D:\TrueEdu-ISO\TrueOS-v1.0-amd64-legacy-13ac101.iso
```

### QEMU và noVNC

- QEMU 9.2 đã cài tại `D:\dev-toolchains\qemu`.
- noVNC 1.5.0 và websockify đã cài.
- Launcher chính thức đã chạy với:
  - QEMU VNC: `127.0.0.1:5900`
  - noVNC: `http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=scale`
  - TrueOS Store forward: `127.0.0.1:8091`
- Máy hiện tại không có WHPX, nên QEMU dùng TCG multi-thread; boot và Electron/WebKit sẽ chậm hơn phần cứng thật.

### Giao diện và desktop

- Wallpaper TrueOS đã được sửa gốc để không bị `dde-appearance` ghi đè lại bằng wallpaper Deepin.
- Đã sửa định dạng DDE `Wallpaper_Uris` thành workspace map mà DDE 23 yêu cầu.
- Đã ghi đè các wallpaper fallback của DDE (`deepin-default.jpg`, `deepin-theme-1/3.jpg`, `sourav-ghosh…`, `Colorful-Abstraction03.jpg`).
- Desktop cuối đã hiển thị wallpaper TrueOS chính xác.
- Desktop icon đã rút gọn còn 10 icon để không bị dock che ở độ phân giải 1024×768.
- Dock hiển thị dark, wallpaper và branding TrueOS hoạt động.

### VS Code

- Đã bundle VS Code chính thức từ `.deb` Microsoft bằng `dpkg-deb -x`, không phụ thuộc `apt` trong chroot.
- Kích thước VS Code trong SquashFS khoảng 962 MB.
- Đã thêm:
  - `/usr/local/bin/trueos-code`
  - symlink `/usr/bin/code`
  - desktop entry `VS-Code-IDE.desktop`
  - MIME association cho Python/C/C++/HTML/CSS/JS/JSON/XML/shell script
  - Dark Modern theme
  - Google Sans Code
  - giới hạn RAM Electron `--max-memory=1024`
  - `--disable-gpu` khi chạy trong VM
- Đã test VS Code mở được trang Welcome và workbench dark.
- Đã sửa lỗi VS Code không ghi được user data do ownership sai của `~/.config`.

### Web Preview và ứng dụng học tập

- Đã thêm cửa sổ **Trình duyệt Web** trong Web Preview.
- Đã thêm **Sổ tay Công thức & Bảng tuần hoàn** với 36 nguyên tố đầu tiên.
- Đã thêm shortcut desktop cho sổ tay.
- Đã sửa IDE preview:
  - select tối, không còn hộp trắng WebKit
  - editor tự nạp snippet Python
  - chạy code trả `exit 0`
- Calculator engine đã kiểm tra:
  - `2+3*4 = 14`
  - `2^10 = 1024`
  - `sin(30°) = 0.5`
  - `sqrt(144)+π = 15.141592653...`
- Focus Guard API đã kiểm tra start/status/block/stop và shortcut đã sửa sang `#focus`.
- TrueOS Store đã kiểm tra HTTP 200, 16 ứng dụng và các bộ lọc.
- Trình duyệt WebKit đã render được Store và các trang local.
- Terminal Deepin đã mở được.

## 2. Các bug đã tìm thấy và đã sửa

| Bug | Fix |
|---|---|
| DDE ghi đè wallpaper TrueOS bằng wallpaper Deepin | Workspace map + fallback wallpaper replacement |
| VS Code lỗi `EACCES` khi tạo `~/.config/TrueOS` | Sửa ownership toàn bộ `.config` và `.vscode` |
| Container build thiếu `glib-compile-schemas` | Compile schema bên trong Deepin rootfs |
| Select IDE hiển thị trắng trong dark WebKit | `appearance:none` + caret dark |
| IDE mở editor trống | Tự nạp Python snippet mặc định |
| Desktop icon bị dock che | Giảm desktop icon còn 10 mục |
| Focus Guard shortcut mở sai URL | Thêm `#focus` |
| IDE Python in tiếng Việt lỗi trên Windows cp1252 | Đang bổ sung `python -X utf8` trong server runner |

## 3. Hạn chế đã biết

- VS Code không có gói tiếng Việt chính thức từ Microsoft trong Marketplace hiện tại; UI VS Code vẫn tiếng Anh.
- `dde-shell`/dock Qt thiếu file dịch tiếng Việt `.qm`; một số menu hệ thống có thể fallback tiếng Anh.
- QEMU TCG làm VS Code khởi động khoảng vài phút và WebKit tải trang khoảng vài chục giây; trên i3-7100 thật sẽ nhanh hơn.
- Khi compositing bị tắt trong VM, DDE có thể hiện nhắc “ứng dụng cần hiệu ứng cửa sổ”; đây là hành vi VM-safe, phần cứng thật sẽ bật OpenGL compositing.

## 4. Phần đang làm dở sau commit ISO cuối

Các tối ưu sau đã được chỉnh local nhưng **chưa được build vào ISO cuối**:

- Lazy-load Store iframe để giảm tải lúc khởi động Web Preview.
- Dừng hoàn toàn animation splash sau khi splash ẩn.
- Preload wallpaper/logo cho first paint nhanh hơn.
- Đổi ký hiệu calculator từ `*`/`/` sang `×`/`÷`.
- Ép IDE Python chạy UTF-8 bằng `python -X utf8` để output tiếng Việt không lỗi trên Windows.

## 5. Commit chính

```text
6a569a9  feat(trueos): bundle VS Code and make the OS dark, branded and Vietnamese-first
bdf565f  fix(trueos): compile gschema overrides in chroot, focus shortcut opens its window
6017e23  fix(trueos): user-owned config tree, dark selects, IDE default snippet
```

## 6. Dịch vụ hiện tại

- Web Preview: [http://127.0.0.1:8090/desktop](http://127.0.0.1:8090/desktop)
- noVNC: [http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=scale](http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=scale)
- Guest Store: [http://127.0.0.1:8091/](http://127.0.0.1:8091/)
