# AGENT_HANDOVER-000ee85 — Prompt bàn giao TrueOS cho Agent kế nhiệm

**Cập nhật:** Rạng sáng 2026-12-18 (giờ Việt Nam) — **bản chốt sau nghiệm thu cài đặt + reboot thành công trên ISO `000ee85`.** Tài liệu tự chứa; hãy đọc kỹ trước khi làm bất cứ điều gì.

> **Tóm tắt một câu:** Dự án đã đạt mốc kỹ thuật quan trọng: ISO chuẩn build `000ee85` (hash `14fcf02b…04efe3ad`) đã được phát hành/verify, **cài đặt đĩa thật thành công** và **reboot riêng vào hệ thống đã cài thành công** (desktop/terminal thật, autologin `minhanh`, kernel `6.6.84-amd64-desktop-hwe`, GRUB mặc định TrueOS). **Không cần làm lại cài đặt/reboot cơ bản.** Việc còn lại: đưa workflow local (đang modified do thiếu scope `workflow`) lên remote và xác nhận CI xanh; tùy chọn retest toàn bộ ứng dụng trên ổ cài, xác nhận UEFI firmware, hoàn thiện theme GRUB. Live mode mới boot thật xác nhận trên `29a19ff`, chưa boot lại live riêng `000ee85`.

## 1. Mục tiêu dự án

TrueOS là bản remaster của Deepin OS 23.1 Community (DDE, amd64) cho phòng máy phổ thông: Intel Core i3-7100, 4GB DDR4, 1TB HDD. Yêu cầu cốt lõi:

- Giao diện tối mặc định, font Google Sans + Google Sans Code, wallpaper thương hiệu TrueOS; Việt hóa tối đa (locale `vi_VN`, bỏ `zh_CN`, ứng dụng TrueOS tiếng Việt).
- Tích hợp sẵn VS Code, TrueOS Store, TrueCode IDE, Trình duyệt WebKit, Máy tính khoa học, Sổ tay công thức + Bảng tuần hoàn, Focus Guard, chạy `.exe` qua Wine.
- Tối ưu máy yếu (zram, journald volatile, tắt blur/compositing trên VM); zero-AI, không nhúng model nặng.
- Deliverable: ISO `TrueOS-v1.0-amd64.iso` boot được trên QEMU + noVNC, **cài được lên đĩa và khởi động lại vào hệ thống đã cài** với installer hoạt động đúng.

## 2. Môi trường host và cách điều khiển

- **Thư mục dự án:** `C:\Users\plotburn\TrueOS` (Windows junction; resolve tới `C:\Users\plotburn\.gemini\antigravity\scratch\trueedu-os`). Dùng đường dẫn này cho source, tài liệu, launcher.
- **QEMU 9.2:** `D:\dev-toolchains\qemu\qemu-system-x86_64.exe`. Launcher chính thức `iso-builder\scripts\start_novnc_vm.ps1` hiện có tham số `IsoPath`, VNC `5900`, noVNC `6080`, `-vga vmware`, hostfwd Store `8091 -> 8090`, thử WHPX rồi fallback `tcg,thread=multi`. **Launcher chỉ dùng cho ISO, không có tham số đĩa/qcow2** — boot lại ổ đã cài phải dùng QEMU thủ công (mục 10).
- **noVNC:** `D:\dev-toolchains\noVNC\noVNC-1.5.0`; websockify dùng Python 3.12. URL `http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=scale`; VNC trực tiếp `127.0.0.1:5900`.
- **Host không có WHPX → QEMU TCG rất chậm:** boot ~6–10 phút; VS Code lần đầu vài phút; WebKit vài chục giây. Lần cài `000ee85`: bấm cài 01:22:17 → copy xong 01:37:13 → kernel/initramfs 01:37:45 → bootloader 01:39:13 → thành công **01:40:23**. Reboot ổ cài từ ~01:41:32 tới desktop ~01:47:08. Đừng kết luận treo chỉ vì màn hình đen/chậm; chờ trạng thái UI ổn định.
- **Python thật:** `C:\Users\plotburn\AppData\Local\Programs\Python\Python312\python.exe`. Alias `python` trong Git Bash có thể là Windows Store stub — dùng đường dẫn đầy đủ. **PyYAML không được cài sẵn;** đừng giả định `import yaml` chạy được.
- **Node:** `C:\Program Files\nodejs\node.exe`. **gh CLI:** `C:\Program Files\GitHub CLI\gh.exe`, đã đăng nhập `TrueHieuPrime`, scope hiện thiếu `workflow`. Không in/ghi token, secret hay mật khẩu vào repo/tài liệu.
- **Guest không có SSH.** Điều khiển qua VNC/noVNC; endpoint `/api/ide/run` timeout khoảng 5 giây, lệnh dài chạy nền/`systemd-run`.
- **TrueOS Store bind loopback `127.0.0.1:8090`** trong guest; hostfwd `8091 -> 8090` thường reset (`ConnectionResetError 10054`) — đúng bảo mật, không phải bug. Test Store ngay trong guest; chỉ tạm bind `0.0.0.0` nếu thật sự cần.
- Git Bash có thể biến đổi đường dẫn: dùng `MSYS_NO_PATHCONV=1` cho `icacls`, tránh `cmd //c`.
- QEMU 11 build 20261205 từng lỗi đóng gói (thiếu api-set/libcrypto/SDL3) — không dùng; dùng QEMU 9.2 (cần `vgabios-vmware.bin` trong share).

## 3. Trạng thái Git/GitHub

- Remote `https://github.com/TrueHieuPrime/TrueOS.git`, nhánh `main`. **HEAD hiện tại `000ee85`**, full **`000ee8514e8af79a18bda996fe4aadaddc107a57`** — `fix(installer): let chroot_run accept check and guard helper signatures`, **đã push**. Trước đó `ce10cae`; trước phiên `6d57502`.
- Commit trong phiên (lịch sử): `3a8cd38` docs record installer verification; `70b0681` live boot non-admin `trueos-live`; `c306dd3` bundle `sgdisk` + GRUB offline; `29a19ff` sửa nested quoting chroot; `aaa05bc` initramfs cho kernel thật `6.6.84` + harden installed boot; `ce10cae` unmount SquashFS nguồn an toàn; `000ee85` thêm `check` cho `chroot_run` + guard chữ ký helper. Chuỗi chính: `29a19ff` → `aaa05bc` → `ce10cae` → `000ee85`.
- **Theo lead:** `WORK_LOG.md`, `WORK_SUMMARY.md`, `AGENT_HANDOVER_PROMPT.md` và source/tests sẽ được lead commit. Tự xem `git status --short`; đừng discard thay đổi tài liệu/source đang có.
- **RIÊNG `.github/workflows/build-trueedu-iso.yml` vẫn modified/uncommitted, CHƯA push** vì `gh` token thiếu scope `workflow`. Bản local gồm thêm bước checks installer **và** bước publish upload từng asset riêng, retry tối đa **8 lần**, backoff `15s * attempt`, fail rõ nếu hết retry. **Không xóa/discard thay đổi này.**
- **Việc cần làm tiếp với workflow:** user cấp scope bằng `gh auth refresh -h github.com -s workflow` (có thể cần duyệt/đăng nhập thiết bị) **hoặc** chủ repo cập nhật file; sau đó commit/push workflow và xác nhận CI xanh. Remote vẫn dùng workflow cũ (chưa có retry): `ce10cae` từng fail publish HTTP408 part01 phải `rerun --failed` attempt 2; `000ee85` may mắn thành công attempt 1. HTTP408 có thể tái diễn.
- Không commit token/secret/SSH key/password.

## 4. Release và ISO hiện tại (chốt)

- **ISO chuẩn:** `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso`, build từ `000ee85`, **5,779,243,008 bytes**, SHA-256:
  `14fcf02b65f6f0dcee996b3cc8b32033f49a53f8a671431f1d9075ab04efe3ad`
- **Workflow:** `50119114764` cho `000ee85` — **SUCCESS attempt 1 lúc `2026-12-17T18:09:02Z`** (01:09:02 giờ VN 2026-12-18). Release `v1.0.0-trueos` đầy đủ, updated **`2026-12-17T18:08:58Z`**.
- Digest GitHub: `part.00` `4beb905a…046c`; `part.01` `09995dbe…7cd8`; `part.02` `dd91b3c8…cc3f`; `part.03` `a0951333…67a4`; asset `.sha256` `0060cbaf…125d`.
- Đã tải vào `D:\TrueEdu-ISO\run-50119114764` (lần đầu bị reset, đã retry); tự verify **4 part MATCH**, full hash `14fc…efe3ad` khớp CI + release; ghép đủ bytes. ISO chuẩn đã thay bằng bản này.
- **Checksum:** `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.sha256` đúng hash mới `14fc…efe3ad`. File `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso.sha256` vẫn stale `6218743f…` do ACL — đã biết, không phải lỗi build; luôn dùng file `.sha256` (không `.iso`).
- **Helper trong SquashFS cuối:** `usr/lib/trueos-installer/trueos_installer_helper.py` SHA-256 `989ee6d2519364b29a7018dfbda4f131706d7fcfb694e5b36b325b7101de16fd`, **trùng repo**; chứa `live_kernel_release`, `unmount_path`, `chroot_run(check=True)`, `installed_desktop_session`, `quarantine_stock_kernels`.
- **Metadata:** `D:\TrueEdu-ISO\acceptance-2026-12-18-final\final-iso-verification.txt`.
- **Backup (không xóa):** `D:\TrueEdu-ISO\TrueOS-v1.0-amd64-ce10cae.iso` (hash `21f3a7c1…36e5ee`); `TrueOS-v1.0-amd64-29a19ff.iso` (`796f1a27…`); `TrueOS-v1.0-amd64-6d57502.iso`; `TrueOS-v1.0-amd64-a4fc1eae.iso`; `TrueOS-v1.0-amd64-bdf565f.iso`; `TrueOS-v1.0-amd64-legacy-13ac101.iso`.
- **Đừng nhầm hash cũ:** `5994c127…` thực chất là build `6d57502`; run cũ `48680110523` ở `5e16729` cho `95de4fbd…`; `21f3…36e5ee` là bản `ce10cae` trước; **hash hiện tại là `14fc…efe3ad`**.

## 5. Kết quả nghiệm thu cuối trên ISO `000ee85`

### 5.1. Cài đặt đĩa thật — THÀNH CÔNG

- Qcow2 sạch `D:\TrueEdu-ISO\installer-test-000ee85.qcow2`, 32 GiB. SubAgent `installer-driver` thao tác wizard thật: nhập `trueos lab` / `minhanh` / mật khẩu 13 ký tự / `ERASE /dev/vda`, click nút.
- Mốc OCR thật:
  - **01:22:17** bấm cài → partition.
  - Copy tới **01:37:13**.
  - **01:37:45** `Đang tạo kernel/initramfs native…`.
  - **01:39:13** `Đang cài bootloader UEFI/BIOS…` (qcow2 13 GiB) — đã qua accounts, không còn lỗi `chroot_run`.
  - **01:40:23** `Cài đặt hoàn tất. Bạn có thể khởi động lại máy.` — không lỗi, ổn định tới 01:40:58.
- Qcow2 cuối: allocated **13 GiB** / file **13 GiB**, virtual 32 GiB, `corrupt:false`.
- Bằng chứng: `D:\TrueEdu-ISO\acceptance-2026-12-18-final\installer-*` — **100 file** (ảnh + OCR + notes + log + qcow info), gồm `installer-40-success.png`, `installer-acceptance-notes.md`, `installer-monitor-log.txt`, `installer-qcow2-info-at-success.txt`, `installer-qcow2-info-after-reboot-vm-started.txt`.

### 5.2. Reboot riêng vào hệ thống đã cài — ĐÃ XÁC MINH

- Lead dừng VM installer, boot QEMU **chỉ với qcow2 đã cài, không gắn ISO** (QEMU PID 20116, start ~01:41:32).
- **GRUB:** `reboot-01-grub.png` — GNU GRUB `2.06-13+deb12u2`; mục mặc định `*TrueOS GNU/Linux`, kế tiếp `Advanced options for TrueOS GNU/Linux`; **không còn stock `6.12` ở menu chính**.
- **Desktop/terminal thật:** hệ thống boot lên desktop (panel `01:47 18/12/2026`) và mở terminal trên hệ thống ĐÃ CÀI, không phải live. OCR `reboot-*.ocr.txt` + ảnh:
  - prompt `minhanh@trueos`;
  - `whoami` → `minhanh`;
  - `hostname` → `trueos`;
  - `uname -r` → `6.6.84-amd64-desktop-hwe`;
  - `id` → người dùng `minhanh`, các nhóm `27(sudo)`, `29(audio)`, `44(video)`, `46(plugdev)`, `108(netdev)`;
  - `sudo -n id` → `sudo: bắt buộc phải có mật khẩu`.
- **Kết luận:** autologin đúng tài khoản đích `minhanh` (không phải `trueos-live`/greeter); chạy đúng nhân `6.6.84-amd64-desktop-hwe`; tài khoản admin có mật khẩu, không NOPASSWD. **Cài đặt + reboot kỹ thuật đạt.**
- **Lưu ý trung thực khi trích bằng chứng:** OCR có thể méo dấu tiếng Việt; UID hiển thị bị OCR thành `ø` nhưng tên user rõ. Lệnh `ls` wildcard `/boot` của driver bị OCR lỗi quyền (`Không đủ quyền truy cập`) nên **không dùng làm bằng chứng danh sách file**; bằng chứng kernel là `uname -r` + GRUB screenshot/OCR. Chưa kiểm tra riêng từng file `/boot`, chưa retest toàn bộ app, chưa test UEFI firmware.

## 6. Lịch sử các vòng và bug đã sửa (để hiểu vì sao có `000ee85`)

### 6.1. Live user: default `user` có NOPASSWD sudo → `trueos-live` không sudo (`70b0681`)

- `live-config` bỏ qua cấu hình LightDM `trueos-live` vì cmdline thiếu `username`; tạo `user` UID 1000 NOPASSWD sudo; `trueos-live` bị khóa/system uid 997, không thuộc sudo/installer group.
- Sửa: cờ `username`/`noroot`; `trueos-live` thường UID/GID 1000, mật khẩu ngẫu nhiên, chỉ nhóm audio/video/`trueos-installer`, không sudo. **Bằng chứng live chỉ trên `29a19ff`:** `whoami`→`trueos-live`; `id` uid/gid 1000, groups `29(audio)`, `44(video)`, `985(trueos-installer)`, không sudo; `sudo -n id`→đòi mật khẩu; `/proc/cmdline` có `live-config.username=trueos-live live-config.noroot`; ảnh `new-*.png`, `boot-menu*.png`. Chưa boot lại live riêng `ce10cae`/`000ee85`.

### 6.2. Base thiếu `sgdisk`/GRUB → bundle offline (`c306dd3`)

- Thiếu `sgdisk`, `grub-install`, GRUB modules. Bundle `gdisk_1.0.9-2.1`; `grub-common/grub2-common/grub-pc-bin/grub-efi-amd64-bin` `2.06-13+deb12u2` bằng `apt-get download` + `dpkg-deb -x`; xử lý symlink `/sbin` usr-merged; build guards.
- Audit `29a19ff`: `sgdisk` 207,264 bytes; `grub-install` 1,202,528; `grub-mkimage` 362,760; `grub-mkconfig` 8,660; `grub-bios-setup` 966,256; 541 module. Thực tế `000ee85` đã phân vùng, cài bootloader và reboot thành công.

### 6.3. Kernel thật `6.6.84`/initrd, autologin `dde-x11`, GRUB defaults/quarantine (`aaa05bc`)

- Audit tĩnh `backend-auditor`: helper cũ gọi `update-initramfs -c -k 6.6`, trong khi target chỉ có modules/config cho `6.6.84-amd64-desktop-hwe` và `6.12.20-amd64-desktop-rolling`; `/live/vmlinuz-6.6` == `/boot/vmlinuz-6.6.84-amd64-desktop-hwe` (SHA-256 `1646e905…ba48a`); likely bug autologin ghi `deepin` thay vì `dde-x11`; GRUB generic sẽ chọn stock `6.12`.
- Vá: `live_kernel_release()` từ `/proc/sys/kernel/osrelease` (release thật `6.6.84-amd64-desktop-hwe`); kiểm tra modules + config live/target; copy kernel đúng tên; `update-initramfs -c -k <release>` timeout 600; bắt buộc initrd tồn tại. Xóa `trueos-live` khỏi target; validate display name cấm `:`; reserved names. `installed_desktop_session()` phát hiện `dde-x11`, ghi đúng `user-session`/`autologin-session`. Quarantine kernel stock `6.12`/khác vào `/boot/stock-kernels-disabled`; `/etc/default/grub` TrueOS default `0`, timeout `5`, distributor `TrueOS`, `quiet splash`, tắt os-prober; gỡ script cũ (`08_fallback_counting`, `25_bli`, `99_deepin-boot-kit`); dọn symlink systemd treo; assert `grub.cfg` chứa `vmlinuz-6.6.84`, không còn `6.12`.
- **Xác minh cuối `000ee85`:** reboot GRUB mặc định `*TrueOS GNU/Linux`, không còn stock `6.12` menu chính; `uname -r` = `6.6.84-amd64-desktop-hwe`; autologin `minhanh`; accounts tạo đúng. Không dùng lệnh `ls /boot` lỗi OCR làm bằng chứng file.

### 6.4. Unmount nguồn SquashFS: `run_checked(check=False)` → `TypeError` bị `Errno 30` che (`ce10cae`)

- **Vòng `29a19ff`:** sau ~15 phút rsync, UI `Cài đặt thất bại: [Errno 30] Read-only file system: '/tmp/trueos-installer-source-xshse_xc/rootfs'`; qcow2 196 KiB→12.2 GiB rồi idle; chưa từng tới kernel. Bằng chứng `acceptance-2026-12-17-evening\installer-ui-*`, `installer-ui-acceptance-notes.md`.
- Nguyên nhân: `run_checked(["umount", ...], timeout=30, check=False)` nhưng `run_checked` chỉ nhận `timeout` → `TypeError` ngay sau rsync; `TemporaryDirectory` cleanup `rmtree` xóa thư mục vẫn mount read-only → `Errno 30` thay thế/che `TypeError`.
- Vá `ce10cae`: `unmount_path(path, attempts=3)` chỉ dùng `run_checked(argv, timeout=30)`; `umount` → `umount -l` → `umount -Rlf`; kiểm tra `os.path.ismount`; bắt `CalledProcessError`/`Timeout`/`OSError`. Thay `TemporaryDirectory` bằng `mkdtemp` thủ công; chỉ `rmtree(ignore_errors=True)` sau khi unmount nguồn xác nhận thành công; outer `finally` dùng `unmount_path` cho source + target root/EFI.
- **Xác minh:** `ce10cae` thực sự vượt `Errno 30`, qua copy/rsync + `update-initramfs` 6.6.84 rồi lỗi accounts; `000ee85` hoàn tất toàn bộ tới reboot. Tests `assertNotIn("check", kwargs)` + plain `umount` source/target đã cập nhật.

### 6.5. Publish HTTP408 và retry

- `ce10cae` workflow `50104510164`: attempt 1 hash `ad37f46a…` fail publish HTTP408 part01, không dùng; `gh run rerun <id> --failed` → attempt 2 thành công hash `21f3…36e5ee`.
- `000ee85` workflow `50119114764`: **attempt 1 thành công** hash `14fc…efe3ad`.
- Workflow local chưa push (token thiếu `workflow`) đã thêm upload từng asset + retry tối đa 8 lần backoff `15s * attempt`, fail rõ khi hết retry. Remote còn bản cũ nên HTTP408 có thể tái diễn.

### 6.6. Stage accounts: `chroot_run` thiếu `check` (`000ee85`)

- **Vòng `ce10cae`:** copy 00:31:35→00:44:34 (qcow2 1.38→11.8 GiB); 00:45:30 `Đang tạo kernel/initramfs native...`, qcow2 12.2→12.5 GiB lúc 00:46:27; 00:47:37 lỗi ổn định tới 00:49:41: `Cài đặt thất bại: chroot_run() got an unexpected keyword argument 'check'`; qcow2 cuối 13.02 GiB, `corrupt:false`. Bằng chứng `acceptance-2026-12-17-evening\final-installer-*`, `final-installer-acceptance-notes.md`, `final-installer-monitor-log.txt`, `final-installer-qcow2-info-at-error.txt`.
- Nguyên nhân: `chroot_run(userdel,...,check=False)` truyền `check` nhưng chữ ký chưa có; test/mô phỏng trước đó không bắt được vì `fake_chroot` không phản ánh chữ ký thật.
- Vá `000ee85`: thêm `check: bool=True` vào `chroot_run`, truyền xuống `run_command`; rà mọi call keyword; thêm `HelperCallSignatureTests` parse AST mọi lời gọi nội bộ kiểm tra keyword được khai báo (>20 call sites) + inspect chữ ký `chroot_run`; `fake_chroot` dùng chữ ký thật. **15/15 unittest OK, `py_compile` OK local; thực tế `000ee85` đã qua accounts và cài đặt thành công.**

## 7. Việc tiếp theo, theo thứ tự ưu tiên

1. **KHÔNG làm lại cài đặt/reboot cơ bản** — đã đạt trên `000ee85`; giữ nguyên bằng chứng, ISO và các backup. Đọc `WORK_SUMMARY.md` mục 4.5–4.6 nếu cần trích dẫn.
2. **Đưa workflow local lên remote:** user cấp scope `gh auth refresh -h github.com -s workflow` (hoặc chủ repo cập nhật `.github/workflows/build-trueedu-iso.yml`); sau đó commit/push file workflow đang modified, **không xóa thay đổi**, và xác nhận CI xanh. Kiểm tra `git status --short` vì lead sẽ commit source/tests/docs; không discard bất kỳ thay đổi nào. Nếu cần rebuild sau này, workflow mới có checks installer + publish retry giúp tránh HTTP408.
3. **Tùy chọn — retest toàn bộ ứng dụng trên ổ đã cài:** boot QEMU chỉ với `installer-test-000ee85.qcow2` (không gắn ISO; xem mục 10), autologin `minhanh` có sẵn. Mở và kiểm tra như người dùng thật: TrueOS Store (mở trong guest vì bind loopback), VS Code, trình duyệt WebKit, calculator (ví dụ `7 × 8 = 56`), Sổ tay/Bảng tuần hoàn, TrueCode IDE (chạy code exit 0), Focus Guard, terminal, dark/branding/tiếng Việt. Lưu ảnh/OCR vào thư mục nghiệm thu **mới** (đừng ghi đè `acceptance-2026-12-18-final`); chỉ ghi nhận điều thực sự test. Không ghi mật khẩu test vào repo/tài liệu.
4. **Tùy chọn — xác nhận UEFI firmware:** QEMU lần cuối dùng BIOS/SeaBIOS mặc định; installer đã cài cả hai target UEFI/BIOS nhưng mới xác nhận đường boot BIOS. Có thể boot thử ổ cài bằng firmware UEFI (OVMF) để chắc chắn; ghi rõ kết quả. Theme GRUB hiện mặc định đơn giản, chưa branded — cải thiện cosmetic nếu muốn.
5. **Tùy chọn — live mode trên `000ee85`:** mới boot live thật trên `29a19ff`; `ce10cae`/`000ee85` chỉ khác helper/tests nên kỳ vọng giữ nguyên, nhưng chưa boot lại riêng. Nếu cần tuyên bố live trên bản cuối, boot ISO `000ee85` entry Try Live và kiểm tra như mục 6.1.
6. **Nếu có thay đổi/rebuild:** sửa source + test, chạy baseline local, commit/push, build qua workflow, tải/verify lại từng part + full hash, backup ISO hiện tại trước khi thay, cập nhật `.sha256`, rồi test lại trên qcow2 sạch. Cập nhật `WORK_LOG.md`, `WORK_SUMMARY.md`, `AGENT_HANDOVER_PROMPT.md` sau mỗi mốc.

## 8. Quy tắc làm việc

- ĐẦU VIỆC, GIỮA VIỆC, CUỐI VIỆC ghi Markdown: `WORK_LOG.md` (phạm vi, kết quả test/bug, đã xong gì/còn gì/artifact/hash); cập nhật `WORK_SUMMARY.md` khi trạng thái thay đổi; cập nhật prompt bàn giao cuối ca. Nếu chỉ được giao sửa tài liệu: chỉ sửa đúng file được giao, không chạy git, không sửa `WORK_LOG.md`/source/workflow.
- **Không tuyên bố quá phạm vi:** đã đạt “cài đặt + reboot kỹ thuật”; **chưa retest toàn bộ app trên ổ cài, chưa xác nhận UEFI firmware, chưa boot lại live riêng `000ee85`**. Không tuyên bố hash khớp nếu chưa tự tính; không đồng nhất “run success” với “ISO đúng”.
- **Không xóa backup ISO nào** (gồm `ce10cae`, `29a19ff`, các bản cũ) hoặc archive bằng chứng; luôn giữ bản trước.
- Mọi fix phải vào source + test + commit/push + ISO mới; không sửa trực tiếp trong guest rồi coi như xong.
- Không commit token/secret/SSH key/password (kể cả mật khẩu test của `minhanh`).
- Trước khi rebuild chạy baseline mục 10: hiện **15/15 unittest pass local**, `py_compile` OK. Nếu sửa chữ ký/hành vi helper, cập nhật test tương ứng (`assertNotIn("check", kwargs)` cho `run_checked`; `HelperCallSignatureTests` cho chữ ký nội bộ; `fake_chroot` phải dùng chữ ký thật).

## 9. Cạm bẫy kỹ thuật bắt buộc nhớ

1. **Chữ ký helper phải khớp keyword của call:** `run_checked` chỉ nhận `timeout` (không nhận `check`); bug unmount `run_checked(..., check=False)` gây `TypeError` bị `Errno 30` che, đã sửa bằng `unmount_path` + `assertNotIn("check", kwargs)`. `chroot_run` trước đây cũng thiếu `check` dù nhiều call truyền `check=False` → lỗi accounts trên `ce10cae`; `000ee85` thêm `check: bool=True`, truyền xuống `run_command`, và AST guard mọi call nội bộ (>20 call sites). Khi thêm/sửa call hoặc chữ ký, chạy lại test; đừng đưa `check=` vào `run_checked`.
2. **Nested quoting trong chroot:** từng làm CI fail 2 lần ở script kiểm tra nhóm sudo; sửa bằng `29a19ff`. Quote cẩn thận, kiểm tra `bash -n` + test thật.
3. **Base image: `apt` trong chroot bị lastore hook phá; thiếu `glib-compile-schemas`:** không `apt install` trong rootfs; bundle offline bằng `apt-get download` + `dpkg-deb -x` (gdisk/GRUB/VS Code). Schema GTK phải chạy `glib-compile-schemas` bên trong chroot rootfs, nếu không override bị bỏ qua (gtk-theme về Adwaita).
4. **Publish dễ lỗi HTTP408/clobber asset:** `ce10cae` attempt 1 fail part01 phải rerun attempt 2; `000ee85` thành công attempt 1 nhưng remote vẫn dùng workflow cũ chưa có retry. Chỉ dùng bộ part đã verify; nếu release dở dang/không khớp digest, rerun `--failed` hoặc tải lại. Workflow local retry chưa push do token thiếu scope.
5. **`.iso.sha256` bị ACL chặn ghi:** file đó còn hash cũ `6218743f…`; file đúng là `TrueOS-v1.0-amd64.sha256` (không `.iso`) với hash `14fc…efe3ad`. Đừng coi là lỗi build; sửa cần admin/`icacls`.
6. **`gh` token thiếu scope `workflow`:** không push được workflow local; xử lý ở mục 3/7, không xóa thay đổi, không in token.
7. **PyYAML không có sẵn:** đừng giả định `import yaml`; kiểm tra trước nếu cần parse YAML.
8. **Store bind loopback:** hostfwd `8091 -> 8090` không thay thế test Store trong guest; reset là bình thường.
9. **TCG rất chậm:** boot ~6–10 phút; cài `000ee85` copy ~15 phút (01:22:17→01:37:13) rồi thêm ~3 phút tới success 01:40:23; reboot ổ cài tới desktop ~01:47. Chờ UI ổn định, đừng kill sớm kết luận treo. Dùng QEMU 9.2, không dùng QEMU 11 build lỗi.
10. **Python alias:** `python` trong Git Bash có thể là Windows Store stub; dùng đường dẫn Python312 đầy đủ. `MSYS_NO_PATHCONV=1` cho `icacls`.
11. **Guest không SSH; IDE run ~5s timeout:** lệnh dài chạy nền/`systemd-run`; điều khiển VNC/noVNC. Không kỳ vọng curl host vào Store qua hostfwd.
12. **Đừng nhầm hash/tài liệu cũ:** `5994…` là build `6d57502`; run cũ cho `95de4fbd…`; `21f3…36e5ee` là `ce10cae` (đã backup); **hiện tại `14fc…efe3ad`**. Luôn tự verify.
13. **Đừng nhầm các vòng:** `29a19ff` fail `Errno 30` (chưa tới kernel); `ce10cae` qua copy/kernel/initramfs nhưng fail accounts do `chroot_run` check; **`000ee85` đã cài đặt + reboot thành công**. Không ghi nhận “mọi app đã retest trên ổ cài” hay “UEFI đã xác nhận”.
14. **Launcher không boot qcow2-only:** `start_novnc_vm.ps1` chỉ nhận `IsoPath` và gắn ISO; muốn boot lại ổ đã cài phải dùng QEMU thủ công chỉ với qcow2, không `-cdrom`/không ISO (mục 10). Đảm bảo không còn QEMU nào đang giữ qcow2 trước khi boot.

## 10. Lệnh mẫu

```bash
# Kiểm tra repo (chỉ đọc; không discard thay đổi workflow local)
cd "C:/Users/plotburn/TrueOS"
git status --short
git diff --stat
git log --oneline -8

# Kiểm tra nhanh trước khi rebuild (Python thật, không alias python)
PY="/c/Users/plotburn/AppData/Local/Programs/Python/Python312/python.exe"
"$PY" -I -m py_compile edu-store-web/server.py installer-ui/trueos_installer.py installer-ui/trueos_installer_helper.py
"$PY" -m unittest discover -s installer-ui/tests -v
"/c/Program Files/nodejs/node.exe" --check edu-store-web/public/store.js
"$PY" -I edu-store-web/server.py --check
bash -n iso-builder/build_deepin_iso.sh installer-ui/trueos-installer-launch

# Boot ISO (live/install) + noVNC bằng launcher — KHÔNG dùng để boot qcow2-only
powershell -NoProfile -ExecutionPolicy Bypass -File "C:/Users/plotburn/TrueOS/iso-builder/scripts/start_novnc_vm.ps1" -IsoPath "D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso"
# noVNC: http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=scale

# Boot lại Ổ ĐÃ CÀI để retest (chỉ qcow2, KHÔNG gắn ISO). Launcher không có tham số đĩa;
# lead đã boot QEMU thủ công. Ví dụ tham khảo (gắn virtio như /dev/vda lúc cài; cần QEMU 9.2):
D:/dev-toolchains/qemu/qemu-system-x86_64.exe -accel tcg,thread=multi -m 4096 -smp 2 \
  -drive file=D:/TrueEdu-ISO/installer-test-000ee85.qcow2,format=qcow2,if=virtio \
  -boot c -rtc base=localtime,clock=host -vga vmware -usb -device usb-tablet \
  -vnc 127.0.0.1:5900
# Kiểm tra không còn QEMU nào giữ qcow2 trước khi boot. VNC 127.0.0.1:5900; noVNC cần websockify đang chạy.
# Hệ thống tự đăng nhập minhanh; sudo cần mật khẩu test (không ghi vào repo/tài liệu).

# Cấp scope workflow cho gh (nếu được user cho phép) rồi commit/push workflow local
# "/c/Program Files/GitHub CLI/gh.exe" auth refresh -h github.com -s workflow

# Xem workflow đã thành công của 000ee85
"/c/Program Files/GitHub CLI/gh.exe" run view 50119114764 --repo TrueHieuPrime/TrueOS

# Tải asset release khi có workflow mới (kiểm tra tên asset/digest thực tế trước)
"/c/Program Files/GitHub CLI/gh.exe" release download v1.0.0-trueos --repo TrueHieuPrime/TrueOS --dir "D:/TrueEdu-ISO/run-<RUN_ID>" --pattern "TrueOS-v1.0-amd64.iso*" --clobber
# Rồi tự verify từng part + ghép + tự tính SHA-256, so với CI log và release checksum
```

## 11. Trạng thái mong đợi / kết quả cuối cùng

- **Đã xong kỹ thuật:** HEAD `000ee85` (full `000ee8514e8af79a18bda996fe4aadaddc107a57`) đã push; ISO chuẩn `TrueOS-v1.0-amd64.iso` hash `14fcf02b…04efe3ad` khớp release; cài đặt đĩa thật + reboot riêng vào hệ thống đã cài thành công (autologin `minhanh`, hostname `trueos`, kernel `6.6.84-amd64-desktop-hwe`, GRUB mặc định TrueOS, sudo cần mật khẩu). Backup các bản cũ còn nguyên.
- **Còn lại:** (a) đưa workflow local (checks installer + publish retry) lên remote sau khi có scope `workflow`/chủ repo cập nhật, xác nhận CI xanh; (b) tùy chọn retest toàn bộ ứng dụng trên ổ cài; (c) tùy chọn xác nhận UEFI firmware; (d) tùy chọn theme GRUB branded; (e) tùy chọn boot live riêng `000ee85`.
- **Còn lại:** (a) đưa workflow local (checks installer + publish retry) lên remote sau khi có scope `workflow`/chủ repo cập nhật, xác nhận CI xanh; (b) hoàn tất retest toàn bộ ứng dụng trên ổ cài — xem phần dưới; (c) tùy chọn xác nhận UEFI firmware; (d) tùy chọn theme GRUB branded; (e) tùy chọn boot live riêng `000ee85`.
- **Retest ổ cài 2026-12-18 (chưa đủ để tuyên bố hoàn tất):** Desktop/locale/font/Store render đạt có lưu ý cosmetic; nhưng **Store cài giả (dry-run)**, **Wine không có trong PATH**, Deepin Calculator native OK, Sổ tay/Bảng tuần hoàn chỉ render/một phần tương tác; **Focus Guard, TrueCode IDE, VS Code, browser `window.open`/`file://` chưa retest** (subagent fail HTTP 522/TRANSPORT). Chi tiết: `D:\TrueEdu-ISO\acceptance-2026-12-18-retest\RETEST-REPORT-2026-12-18.md`. Không rebuild/reboot ISO chỉ để “đóng” mục này.
- **Bản vá audit 2026-12-19 (đã sửa trong working tree, CHƯA build ISO mới, CHƯA runtime-verify trên guest):** Store server không còn báo “đã cài” cho dry-run — trả `simulated: true` và KHÔNG ghi `installed` vào state khi là mô phỏng (fixture ≤1KB / thiếu wine64 / apt dry-run / thiếu `--allow-live-apt`); cài thật APT chỉ khi `allow_live_apt + os.name==posix + apt-get`, kèm kiểm chứng `dpkg-query`. Focus Guard được tuyên bố rõ là **simulate-only** (`enforcement: "simulate"` trong JSON, README + `focus_policy.toml` ghi rõ không chặn thật; `--minutes` giới hạn 1..=480, từ chối 0/>480/thập phân/rác với exit 2); server focus endpoints validate phút và trả `error` khi focus-guard lỗi; preview HTML sửa lỗi `%` (pct postfix), `tan` gần ±kπ, lỗi IDE hiển thị `stderr`/`error`, tự ẩn iframe khi chạy Python, poll `/api/focus/status` 1s để ẩn/hiện badge, parse phút nghiêm ngặt; browser wrapper hỗ trợ `file://`/đường dẫn cục bộ + popup qua tín hiệu `create`, fallback calculator→`#calc`; Store JS tìm kiếm bỏ dấu tiếng Việt, toast cài hàng loạt đếm cài thật/mô phỏng/lỗi, drawer tự cập nhật sau khi cài, script phòng máy sinh ra trung thực (không `--dry-run`, kiểm fixture 128B, báo `wc -c`). Chi tiết + mức verify: `D:\TrueEdu-ISO\acceptance-2026-12-18-retest\FIX-2026-12-19.md`. **Không** tuyên bố “đã sửa xong/đã nghiệm thu” cho tới khi rebuild ISO và retest trên VM; các bản vá chưa vào ISO hiện tại.
- Tài liệu `WORK_LOG.md`, `WORK_SUMMARY.md`, `AGENT_HANDOVER_PROMPT.md` phản ánh đúng những gì đã kiểm chứng và những gì còn tùy chọn; không phóng đại thành “mọi ứng dụng đã retest”.
