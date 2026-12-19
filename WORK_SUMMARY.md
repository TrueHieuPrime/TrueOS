# TrueOS — Tóm tắt công việc

**Ngày cập nhật:** Rạng sáng 2026-12-18 (giờ Việt Nam) — **bản chốt cuối**, sau khi ISO `000ee85` cài đặt đĩa thật thành công và reboot riêng vào hệ thống đã cài được xác minh.  
**Repository:** `TrueHieuPrime/TrueOS`, nhánh `main`  
**HEAD hiện tại:** `000ee85` — `fix(installer): let chroot_run accept check and guard helper signatures` (đã push; full `000ee8514e8af79a18bda996fe4aadaddc107a57`; trước đó là `ce10cae`, `aaa05bc`, `29a19ff`, `6d57502`)  
**ISO chuẩn/release hiện tại:** `TrueOS-v1.0-amd64.iso` — build từ `000ee85`, 5,779,243,008 bytes.  
**SHA-256 ISO chuẩn hiện tại:**

```text
14fcf02b65f6f0dcee996b3cc8b32033f49a53f8a671431f1d9075ab04efe3ad
```

**Trạng thái nghiệm thu kỹ thuật:** **ĐẠT** — cài đặt đĩa thật + reboot riêng vào hệ thống đã cài trên QEMU/TCG (BIOS/SeaBIOS mặc định): desktop/terminal thật, tự đăng nhập `minhanh`, kernel `6.6.84-amd64-desktop-hwe`, sudo cần mật khẩu. Chưa retest toàn bộ ứng dụng trên ổ cài; chưa xác nhận UEFI boot firmware; live mode mới boot thật xác nhận trên `29a19ff`.

## 1. Trạng thái nhanh cuối cùng

| Hạng mục | Trạng thái |
|---|---|
| Build và phát hành ISO | **Hoàn tất:** workflow `50119114764` cho `000ee85` **SUCCESS attempt 1** lúc `2026-12-17T18:09:02Z` (01:09:02 giờ VN 2026-12-18). Hash ISO cuối `14fcf02b…04efe3ad`. Release `v1.0.0-trueos` đầy đủ, updated `2026-12-17T18:08:58Z` |
| Tải, ghép và xác minh hash | **Hoàn tất:** tải vào `D:\TrueEdu-ISO\run-50119114764` (lần đầu bị reset, đã retry); tự verify **4 part MATCH** + full hash `14fcf02b…04efe3ad` khớp CI log và release checksum; ghép đủ 5,779,243,008 bytes |
| ISO chuẩn hiện tại | `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso` **đã thay bằng bản `000ee85` hash `14fcf02b…04efe3ad`**; `TrueOS-v1.0-amd64.sha256` đúng hash mới. `.iso.sha256` vẫn stale `6218743f…` do ACL — đã biết, không phải lỗi build |
| Bản vá trong ISO cuối | Helper `usr/lib/trueos-installer/trueos_installer_helper.py` trong SquashFS cuối có SHA-256 `989ee6d2519364b29a7018dfbda4f131706d7fcfb694e5b36b325b7101de16fd`, **trùng repo**; chứa `live_kernel_release`, `unmount_path`, `chroot_run(check=True)`, `installed_desktop_session`, `quarantine_stock_kernels` |
| Cài đặt đĩa thật trên ISO `000ee85` | **THÀNH CÔNG.** Qcow2 sạch `D:\TrueEdu-ISO\installer-test-000ee85.qcow2` 32 GiB; wizard thật nhập `trueos lab` / `minhanh` / mật khẩu 13 ký tự / `ERASE /dev/vda`, bấm nút. Mốc OCR: 01:22:17 bấm cài → partition; copy tới 01:37:13; 01:37:45 `Đang tạo kernel/initramfs native…`; 01:39:13 `Đang cài bootloader UEFI/BIOS…`; **01:40:23 `Cài đặt hoàn tất. Bạn có thể khởi động lại máy.`** không lỗi. Qcow2 allocated 13 GiB / file 13 GiB, `corrupt:false` |
| Reboot vào hệ thống đã cài | **ĐÃ XÁC MINH.** Lead dừng VM installer, boot QEMU **chỉ với qcow2 đã cài, không gắn ISO**. GRUB `reboot-01-grub.png`: GNU GRUB 2.06-13+deb12u2, mục mặc định `*TrueOS GNU/Linux` + Advanced options; không còn stock `6.12` ở menu chính. Vào desktop/terminal thật; prompt `minhanh@trueos`, `whoami`→`minhanh`, `hostname`→`trueos`, `uname -r`→`6.6.84-amd64-desktop-hwe`, `sudo -n id`→đòi mật khẩu |
| Live mode | Mới boot thật xác nhận trên ISO `29a19ff` (desktop dark/branded, tài khoản `trueos-live` UID/GID 1000 không sudo). `ce10cae`/`000ee85` chỉ khác helper/tests nên live kỳ vọng giữ nguyên, nhưng **chưa boot lại live riêng** để xác nhận |
| Kiểm thử | **15/15 unittest OK** (gồm `HelperCallSignatureTests` AST guard), `py_compile` OK local. Các check `node --check store.js`, `server.py --check` HTTP 200, `bash -n` build script + launcher đã đạt trong phiên |
| Việc còn tồn | (1) Chưa retest toàn bộ app (Store/VS Code/browser/calculator/Focus Guard…) trên ổ cài; (2) chưa xác nhận UEFI boot firmware (QEMU dùng BIOS/SeaBIOS mặc định; installer cài cả hai target); (3) theme GRUB mặc định đơn giản, chưa branded; (4) workflow local vẫn modified chưa push do `gh` token thiếu scope `workflow` |

> **Phạm vi chứng nhận — không phóng đại:** (1) Live mode: boot thật chỉ xác nhận trên `29a19ff`; chưa boot lại live riêng `ce10cae`/`000ee85`. (2) Trên ISO `000ee85`: **cài đặt đĩa thật thành công và reboot riêng vào desktop/terminal thật thành công**; đã xác nhận autologin `minhanh`, hostname `trueos`, kernel `6.6.84-amd64-desktop-hwe`, sudo cần mật khẩu, GRUB mặc định TrueOS không còn stock `6.12` ở menu chính. (3) **Chưa retest toàn bộ ứng dụng trên ổ cài**; chưa xác nhận UEFI firmware. Có thể gọi trạng thái là **“cài đặt + reboot kỹ thuật đạt”**, không phải “mọi app đã retest”.

## 2. Phát hành và xác minh ISO cuối (build `000ee85`)

### 2.1. Workflow, release và hash

- Repo `TrueHieuPrime/TrueOS`, nhánh `main`: HEAD `000ee85` (full `000ee8514e8af79a18bda996fe4aadaddc107a57`) đã push; ISO chuẩn/release hiện tại là bản build từ `000ee85`.
- Chuỗi commit chính của phiên: `29a19ff` → `aaa05bc` → `ce10cae` → `000ee85`.
- Workflow **`50119114764`** cho `000ee85`: **SUCCESS attempt 1 lúc `2026-12-17T18:09:02Z`** (01:09:02 giờ VN 2026-12-18).
- Hash ISO cuối:

```text
14fcf02b65f6f0dcee996b3cc8b32033f49a53f8a671431f1d9075ab04efe3ad
```

- Release **`v1.0.0-trueos`** đầy đủ, updated **`2026-12-17T18:08:58Z`**. Digest GitHub:
  - `part.00`: `4beb905a…046c`
  - `part.01`: `09995dbe…7cd8`
  - `part.02`: `dd91b3c8…cc3f`
  - `part.03`: `a0951333…67a4`
  - asset `.sha256`: `0060cbaf…125d`
- Đã tải vào `D:\TrueEdu-ISO\run-50119114764` (lần tải đầu bị reset, đã retry); tự verify **cả 4 part MATCH** và full hash `14fcf02b…04efe3ad` khớp CI log + release checksum; ghép đủ 5,779,243,008 bytes.
- ISO chuẩn đã được thay tại `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso` (hash `14fcf02b…04efe3ad`).
- `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.sha256` đúng hash mới (`14fcf02b…04efe3ad  TrueOS-v1.0-amd64.iso`).
- `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso.sha256` vẫn stale hash cũ `6218743f…` do ACL; dùng file `.sha256` (không có `.iso`).

### 2.2. Backup và đính chính ISO cũ

- Bản chuẩn trước `ce10cae` (hash `21f3a7c1…36e5ee`) đã backup tại `D:\TrueEdu-ISO\TrueOS-v1.0-amd64-ce10cae.iso`.
- Bản `29a19ff` (hash `796f1a27…`) tại `D:\TrueEdu-ISO\TrueOS-v1.0-amd64-29a19ff.iso`.
- Các bản cũ khác vẫn còn: `D:\TrueEdu-ISO\TrueOS-v1.0-amd64-6d57502.iso`, `TrueOS-v1.0-amd64-a4fc1eae.iso`, `TrueOS-v1.0-amd64-bdf565f.iso`, `TrueOS-v1.0-amd64-legacy-13ac101.iso`. **Không xóa backup.**
- Đính chính lịch sử: ISO bàn giao ban đầu giả định hash `5994c127…` thực chất là build từ `6d57502` (đã có file native installer); run cũ `48680110523` ở `5e16729` thực tế cho hash `95de4fbd…`, không phải `5994…`.

### 2.3. Nội dung ISO cuối và bằng chứng kiểm tra

- Metadata: `D:\TrueEdu-ISO\acceptance-2026-12-18-final\final-iso-verification.txt` — commit `000ee8514e8af79a18bda996fe4aadaddc107a57`; workflow `50119114764` success `2026-12-17T18:09:02Z`; bytes `5779243008`; SHA-256 `14fc…efe3ad`; helper hash `989ee6d2…16fd`; 4 part digest tự tính MATCH GitHub.
- Helper `usr/lib/trueos-installer/trueos_installer_helper.py` trong SquashFS cuối:

```text
989ee6d2519364b29a7018dfbda4f131706d7fcfb694e5b36b325b7101de16fd
```

  Hash này trùng repo. Helper chứa `live_kernel_release`, `unmount_path`, `chroot_run` có `check=True`, `installed_desktop_session`, `quarantine_stock_kernels`.
- Kiến trúc build/audit lịch sử trên `29a19ff` (nền trước khi vá helper; các bản sau chỉ khác helper/tests): SquashFS zstd 394,685 entry, ~4,641.55 MiB; payload native installer + systemd `trueos-installer.service/.socket`; menu GRUB/ISOLINUX `Try Live`, `Try Live Safe`, `Install to Disk`, `Install Safe`, `Check SHA`; 8 mục live/install có `live-config.username=trueos-live live-config.noroot`; toolchain offline `sgdisk` 207,264 bytes, `grub-install` 1,202,528, `grub-mkimage` 362,760, `grub-mkconfig` 8,660, `grub-bios-setup` 966,256, 541 file GRUB module.
- **Thực tế chứng minh toolchain và boot đã hoạt động:** lần cài `000ee85` đi qua partition → copy → kernel/initramfs → accounts → cài bootloader UEFI/BIOS → thành công; reboot lên GRUB TrueOS và kernel `6.6.84-amd64-desktop-hwe`.

## 3. Các lỗi tìm thấy và đã sửa trong phiên

### 3.1. Live boot chạy bằng tài khoản sudo mặc định thay vì `trueos-live`

- **Nguyên nhân:** `live-config` trong base bỏ qua cấu hình LightDM `trueos-live` vì cmdline thiếu `username`; nó tạo tài khoản mặc định `user` UID 1000, sudo không cần mật khẩu (`NOPASSWD`), trong khi `trueos-live` của dự án bị khóa, system uid 997, không thuộc sudo/installer group.
- **Sửa:** thêm cờ `username`/`noroot` trên cmdline; tạo `trueos-live` là tài khoản thường UID/GID 1000, mật khẩu ngẫu nhiên, chỉ có nhóm bổ sung audio/video/`trueos-installer`, **không sudo**. Có regression tests.
- **Bằng chứng:** kiểm chứng thật trên live ISO `29a19ff` (mục 4.1). Chưa boot lại live riêng `ce10cae`/`000ee85`.

### 3.2. Base image thiếu công cụ phân vùng và GRUB cho installer

- **Nguyên nhân:** base thiếu `sgdisk`, `grub-install`, GRUB modules.
- **Sửa (`c306dd3`):** bundle offline Debian bookworm `gdisk_1.0.9-2.1`; `grub-common`, `grub2-common`, `grub-pc-bin`, `grub-efi-amd64-bin` `2.06-13+deb12u2` bằng `apt-get download` + `dpkg-deb -x`; xử lý symlink `/sbin` kiểu usr-merged; có build guards.
- **Bằng chứng:** audit SquashFS `29a19ff` (mục 2.3); lần cài `000ee85` đã thực sự phân vùng, copy, chạy bootloader và reboot thành công.

### 3.3. Kernel `6.6.84`/initrd, autologin `dde-x11`, GRUB mặc định và quarantine (`aaa05bc`, giữ trong `ce10cae`/`000ee85`)

**Rủi ro kế tiếp do audit tĩnh `backend-auditor` xác nhận** (không phải nguyên nhân lỗi quan sát trên `29a19ff`; cũng không phải lỗi quan sát trên `ce10cae`, nơi lỗi thực tế nằm ở stage accounts):

- Helper cũ gọi `update-initramfs -c -k 6.6`, trong khi target chỉ có modules/config cho `6.6.84-amd64-desktop-hwe` và `6.12.20-amd64-desktop-rolling`.
- Hash xác nhận `/live/vmlinuz-6.6` == `/boot/vmlinuz-6.6.84-amd64-desktop-hwe` (SHA-256 `1646e905…ba48a`).
- Likely bug: autologin ghi sai session `deepin` thay vì `dde-x11`; GRUB generic sẽ mặc định chọn stock `6.12` thay vì `6.6.84`.

**Bản vá `aaa05bc` (giữ trong các bản sau):**

- **Kernel/initramfs:** helper dùng `live_kernel_release()` từ `/proc/sys/kernel/osrelease` (release thật `6.6.84-amd64-desktop-hwe`); kiểm tra modules + config cho cả live lẫn target; copy kernel đúng tên release; `update-initramfs -c -k <release>` timeout 600; bắt buộc initrd tồn tại.
- **Tài khoản target:** xóa `trueos-live` khỏi target; validate tên hiển thị cấm `:`; mở rộng reserved names.
- **Session/autologin:** `installed_desktop_session()` phát hiện `dde-x11`, ghi đúng `user-session`/`autologin-session`.
- **GRUB và boot hệ thống đã cài:** quarantine kernel stock `6.12`/khác vào `/boot/stock-kernels-disabled`; ghi `/etc/default/grub` bản TrueOS (default `0`, timeout `5`, distributor `TrueOS`, `quiet splash`, tắt os-prober); gỡ script GRUB lỗi thời (`08_fallback_counting`, `25_bli`, `99_deepin-boot-kit`); dọn symlink systemd treo; assert `grub.cfg` chứa `vmlinuz-6.6.84` và không còn `6.12`.
- **Xác minh cuối trên `000ee85`:** cài đặt đi qua kernel/initramfs và bootloader tới thành công; reboot lên GRUB với mục mặc định `*TrueOS GNU/Linux`, không còn menu stock `6.12`; `uname -r` = `6.6.84-amd64-desktop-hwe`; autologin `minhanh`; accounts đã tạo đúng. Ghi chú trung thực: lệnh `ls` wildcard `/boot` của driver bị OCR lỗi quyền nên **không dùng làm bằng chứng danh sách file**; bằng chứng kernel là `uname -r` + GRUB. Chưa kiểm tra trực tiếp từng file `/boot` bằng `ls`.

### 3.4. Unmount nguồn SquashFS: `TypeError` bị `Errno 30` che (`ce10cae`)

- **Đã xảy ra thật trên `29a19ff`:** sau ~15 phút rsync, UI ổn định `Cài đặt thất bại: [Errno 30] Read-only file system: '/tmp/trueos-installer-source-xshse_xc/rootfs'`; qcow2 tăng thật 196 KiB → 12.2 GiB rồi QEMU idle. Thực tế chưa từng tới stage kernel. Ảnh/OCR: `acceptance-2026-12-17-evening\installer-ui-*`; ghi chú `installer-ui-acceptance-notes.md`.
- **Nguyên nhân gốc:** helper gọi `run_checked(["umount", ...], timeout=30, check=False)`, nhưng `run_checked` chỉ nhận `timeout` → `TypeError` ngay sau rsync. Khi thoát `TemporaryDirectory`, `rmtree` cố xóa thư mục vẫn mount SquashFS read-only → `Errno 30` thay thế/che `TypeError`.
- **Sửa `ce10cae`:** thêm `unmount_path(path, attempts=3)` chỉ dùng `run_checked(argv, timeout=30)` hợp lệ; thử `umount` → `umount -l` → `umount -Rlf`; kiểm tra `os.path.ismount`; bắt `CalledProcessError`/`Timeout`/`OSError`. Thay `TemporaryDirectory` bằng `mkdtemp` thủ công; chỉ `rmtree(ignore_errors=True)` sau khi unmount nguồn xác nhận thành công; outer `finally` dùng `unmount_path` cho source và target root/EFI.
- **Xác minh:** trên `ce10cae`, cài đặt đã thực sự vượt `Errno 30`, hoàn tất copy + rsync/unmount, đi tới kernel/initramfs rồi mới lỗi ở accounts (mục 3.6). Trên `000ee85`, toàn bộ luồng đi tới thành công. Helper cuối chứa `unmount_path`; tests `assertNotIn("check", kwargs)` + plain `umount` source/target.

### 3.5. Publish asset HTTP408 và retry trong workflow local

- Workflow `50104510164` (`ce10cae`): attempt 1 hash `ad37f46a…` fail publish **HTTP408 ở part01**, không dùng; rerun `--failed` → **attempt 2 thành công**, hash `21f3a7c1…36e5ee`.
- Workflow `50119114764` (`000ee85`): **may mắn thành công ngay attempt 1**, hash `14fcf02b…04efe3ad`.
- Workflow local `.github/workflows/build-trueedu-iso.yml` **vẫn modified chưa push** (token thiếu scope `workflow`): gồm thêm bước checks installer **và** publish upload từng asset riêng, retry tối đa **8 lần**, backoff `15s * attempt`, fail rõ nếu hết retry.
- Remote vẫn dùng workflow cũ (chưa có retry), nên HTTP408 có thể tái diễn; cần push workflow local sau khi có scope.

### 3.6. Stage accounts: `chroot_run` thiếu tham số `check` (`000ee85`)

- **Đã xảy ra thật trên `ce10cae`:** sau khi copy, rsync/unmount và kernel/initramfs hoàn tất, cài đặt vào stage accounts và lỗi ổn định `Cài đặt thất bại: chroot_run() got an unexpected keyword argument 'check'`. Nguyên nhân: `chroot_run(userdel,...,check=False)` truyền `check`, nhưng chữ ký chưa có; test/mô phỏng trước đó không bắt được vì `fake_chroot` không phản ánh chữ ký thật.
- **Sửa `000ee85`:** thêm `check: bool=True` vào `chroot_run`, truyền xuống `run_command`; rà mọi lời gọi có keyword; thêm `HelperCallSignatureTests` parse AST mọi lời gọi hàm nội bộ kiểm tra keyword được khai báo (>20 call sites) + inspect chữ ký `chroot_run`; `fake_chroot` dùng chữ ký thật.
- **Xác minh:** **15/15 unittest OK, `py_compile` OK local**; trên ISO `000ee85`, cài đặt đã đi qua accounts tới `Đang cài bootloader UEFI/BIOS…` rồi hoàn tất, reboot autologin `minhanh` thành công. Đây là bằng chứng bản vá hoạt động thực tế.

## 4. Những gì đã thực sự được boot-test / thử cài

### 4.1. Boot live thật trên ISO `29a19ff`

- Boot bằng launcher chính thức `start_novnc_vm.ps1`; desktop dark/branded ở 800×600, các icon desktop hiển thị; `trueos-live` autostart mở được TrueOS Browser và Store.
- Kiểm tra Terminal trên ISO `29a19ff`:

| Lệnh | Kết quả quan sát |
|---|---|
| `whoami` | `trueos-live` |
| `id` | `uid=1000(trueos-live)`, `gid=1000(trueos-live)`; groups gồm `29(audio)`, `44(video)`, `985(trueos-installer)`; không có sudo |
| `sudo -n id` | `sudo: bắt buộc phải có mật khẩu` — không lên root |
| `/proc/cmdline` (runtime) | Có `live-config.username=trueos-live live-config.noroot` |

- Ảnh: `D:\TrueEdu-ISO\acceptance-2026-12-17-evening\new-*.png`, `boot-menu*.png`. **Đây là bằng chứng live duy nhất; chưa boot lại live riêng `ce10cae`/`000ee85`.**

### 4.2. Wizard installer — ghi nhận ban đầu trên `29a19ff`

- QEMU với đĩa trống 32 GiB `D:\TrueEdu-ISO\installer-test.qcow2`; phân tích pixel xác nhận highlight ISOLINUX chuyển từ entry 1 sang entry 3 **Install TrueOS to Disk** sau Down Down; GTK wizard mở ở chế độ không đặc quyền, hiện `/dev/vda` 32 GiB.
- OCR ghi nhận tiêu đề **Cài đặt TrueOS**, cảnh báo wizard, mục chọn đĩa `/dev/vda`/`Unknown disk`/`32.0`, các trường **Tên hiển thị**, **Tên người dùng**, **Mật khẩu**, **Xác nhận mật khẩu**.

### 4.3. Vòng thất bại 1 — ISO `29a19ff`: `Errno 30` (đã vượt)

- Driver nhập `trueos lab` / `minhanh` / mật khẩu 13 ký tự / `ERASE /dev/vda`, bấm nút; UI qua “Đang xóa và tạo phân vùng…” rồi “Đang sao chép hệ thống TrueOS offline…”. qcow2 tăng thật 196 KiB → 12.2 GiB rồi QEMU idle.
- Sau ~15 phút rsync, lỗi ổn định: `Cài đặt thất bại: [Errno 30] Read-only file system: '/tmp/trueos-installer-source-xshse_xc/rootfs'`. **Chưa từng tới stage kernel**; nguyên nhân gốc ở mục 3.4.
- Bằng chứng: `D:\TrueEdu-ISO\acceptance-2026-12-17-evening\installer-ui-*`, `installer-ui-acceptance-notes.md`. **Đây là lịch sử vòng cũ, đã được khắc phục ở `ce10cae` và xác nhận thực tế trên `000ee85`.**

### 4.4. Vòng thất bại 2 — ISO `ce10cae`: lỗi accounts `chroot_run` (đã vượt)

- Qcow2 mới `D:\TrueEdu-ISO\installer-test-ce10.qcow2` 32 GiB; boot entry Install TrueOS (Down Down Enter; ảnh `final-boot-menu-install-selected.png`); driver nhận ~00:24–00:27.
- Copy 00:31:35→00:44:34 (qcow2 1.38→11.8 GiB); 00:45:30 status `Đang tạo kernel/initramfs native...`, qcow2 12.2→12.5 GiB lúc 00:46:27; 00:47:37 lỗi ổn định tới 00:49:41: `Cài đặt thất bại: chroot_run() got an unexpected keyword argument 'check'`; qcow2 cuối 13.02 GiB, virtual 32 GiB, `corrupt:false`.
- **Ý nghĩa:** `ce10cae` đã thực sự vượt `Errno 30`, hoàn tất rsync/unmount, `update-initramfs` 6.6.84 chạy xong; lỗi mới ở stage accounts (mục 3.6). Bằng chứng `acceptance-2026-12-17-evening\final-installer-*`, `final-installer-acceptance-notes.md`, `final-installer-monitor-log.txt`, `final-installer-qcow2-info-at-error.txt`. **Lịch sử vòng cũ.**

### 4.5. Vòng THÀNH CÔNG — cài đặt đĩa thật trên ISO `000ee85`

- Qcow2 sạch: `D:\TrueEdu-ISO\installer-test-000ee85.qcow2`, 32 GiB. SubAgent `installer-driver` thao tác wizard thật: nhập `trueos lab` / `minhanh` / mật khẩu 13 ký tự / `ERASE /dev/vda`, click nút.
- Mốc OCR thật:
  - **01:22:17** bấm cài → partition.
  - Copy tới **01:37:13**.
  - **01:37:45** `Đang tạo kernel/initramfs native…`.
  - **01:39:13** `Đang cài bootloader UEFI/BIOS…` (qcow2 13 GiB) — đã qua accounts, không còn lỗi `chroot_run`.
  - **01:40:23** `Cài đặt hoàn tất. Bạn có thể khởi động lại máy.` — không lỗi.
- Trạng thái đĩa: qcow2 allocated **13 GiB** / file **13 GiB**, `corrupt:false`.
- Bằng chứng: `D:\TrueEdu-ISO\acceptance-2026-12-18-final\installer-*` — **100 file** (ảnh + OCR + notes + monitor log + qcow info), gồm ảnh success `installer-40-success.png`, ghi chú `installer-acceptance-notes.md`, `installer-monitor-log.txt`, `installer-qcow2-info-at-success.txt`, `installer-qcow2-info-after-reboot-vm-started.txt`.

### 4.6. Reboot riêng vào hệ thống đã cài — ĐÃ XÁC MINH

- Lead dừng VM installer, sau đó boot QEMU **chỉ với qcow2 đã cài, không gắn ISO** (`installer-test-000ee85.qcow2`, QEMU PID 20116 start ~01:41:32).
- **GRUB:** ảnh `reboot-01-grub.png` — GNU GRUB `2.06-13+deb12u2`; mục mặc định `*TrueOS GNU/Linux`, kế tiếp `Advanced options for TrueOS GNU/Linux`; **không còn menu stock `6.12` ở menu chính**.
- **Desktop/terminal thật:** hệ thống lên desktop và mở được terminal trên hệ thống ĐÃ CÀI (không phải live ISO). OCR `reboot-*.ocr.txt` (ảnh tương ứng):
  - prompt `minhanh@trueos`;
  - `whoami` → `minhanh`;
  - `hostname` → `trueos`;
  - `uname -r` → `6.6.84-amd64-desktop-hwe`;
  - `id` → người dùng `minhanh` thuộc các nhóm `27(sudo)`, `29(audio)`, `44(video)`, `46(plugdev)`, `108(netdev)`;
  - `sudo -n id` → `sudo: bắt buộc phải có mật khẩu`.
- **Kết luận:** autologin đúng tài khoản đích `minhanh` (không phải `trueos-live`/greeter), chạy đúng nhân `6.6.84-amd64-desktop-hwe`; tài khoản admin có mật khẩu, không NOPASSWD. **Cài đặt + reboot kỹ thuật đạt.**
- **Lưu ý bằng chứng:** OCR diacritics có thể méo; UID hiển thị như `ø` nhưng tên user rõ. Lệnh `ls` wildcard `/boot` của driver bị OCR lỗi quyền nên **không dùng làm bằng chứng file**; bằng chứng kernel là `uname -r` + GRUB screenshot/OCR. Chưa kiểm tra riêng file `/boot`, chưa retest ứng dụng rộng, chưa test UEFI firmware.

## 5. Kiểm thử đã chạy

- `py_compile`: đạt sau bản vá `000ee85` (trước đó `ce10cae`, `aaa05bc`).
- `unittest discover installer-ui/tests`: **15/15 test pass local** sau `000ee85` (trước đó `ce10cae` đạt 13/13; trước `aaa05bc` đạt 12 test OK).
  - `HelperCallSignatureTests`: parse AST mọi lời gọi hàm nội bộ kiểm tra keyword được khai báo (>20 call sites) + inspect chữ ký `chroot_run`; `fake_chroot` dùng chữ ký thật.
  - Tests `ce10cae`: mock `run_checked` với `assertNotIn("check", kwargs)`; kiểm tra plain `umount` cho cả source lẫn target.
- `node --check store.js`: đạt.
- `server.py --check`: HTTP 200.
- `bash -n` cho build script và launcher: đạt.
- `installer-ui/tests/test_live_boot_contract.py`: boot cmdline/tài khoản live (`live-config.username=trueos-live`, `live-config.noroot`, `trueos-live` không sudo) và bundle toolchain (sgdisk/GRUB).
- **Xác minh end-to-end:** helper trong SquashFS cuối hash trùng repo; cài đặt thật + reboot thật trên `000ee85` đã xác nhận các bản vá kernel/initrd/accounts/GRUB/autologin. Các test tự động phía trên là kiểm thử code/build/contract local.

## 6. Ứng dụng và công việc phiên trước (lịch sử; chưa retest toàn bộ trên ổ cài)

Các mục dưới đây được ghi nhận từ các phiên trước. Lần reboot `000ee85` đã xác nhận desktop/terminal thật hoạt động, nhưng **chưa mở và retest từng ứng dụng** trên ổ cài.

### 6.1. Môi trường QEMU/noVNC

- QEMU 9.2 tại `D:\dev-toolchains\qemu`; noVNC 1.5.0 + websockify. Launcher `start_novnc_vm.ps1`: VNC `127.0.0.1:5900`, noVNC `6080`, hostfwd Store `8091 -> 8090`, `-vga vmware`, thử WHPX rồi fallback TCG.
- Host không có WHPX → TCG multi-thread rất chậm: boot ~6–10 phút; copy cài đặt ~15 phút; don't kết luận treo chỉ vì màn hình đen.

### 6.2. Giao diện và desktop

- Đã sửa gốc wallpaper TrueOS để `dde-appearance` không ghi đè bằng wallpaper Deepin: workspace map `Wallpaper_Uris` theo DDE 23 + ghi đè fallback (`deepin-default.jpg`, `deepin-theme-1/3.jpg`, `sourav-ghosh…`, `Colorful-Abstraction03.jpg`); icon desktop rút gọn còn 10 ở 1024×768; dock dark/branding.
- Live `29a19ff` ghi nhận desktop dark/branded ở 800×600. Hệ thống cài `000ee85` lên được desktop/terminal thật; chưa đánh giá lại chi tiết giao diện/theme trên ổ cài.

### 6.3. VS Code

- Bundle offline từ `.deb` Microsoft bằng `dpkg-deb -x`; `/usr/local/bin/trueos-code`, symlink `/usr/bin/code`, desktop entry, MIME associations, Dark Modern, Google Sans Code, `--max-memory=1024`, `--disable-gpu` trong VM.
- Từng test mở Welcome/workbench dark và sửa ownership `~/.config`. **Chưa retest VS Code trên ổ cài.**

### 6.4. Web Preview, Store và ứng dụng học tập

- Web Preview có cửa sổ Trình duyệt, Sổ tay Công thức + Bảng tuần hoàn 36 nguyên tố, IDE preview tự nạp snippet/chạy `exit 0`, calculator (`2+3*4=14`, `2^10=1024`, `sin(30°)=0.5`, `sqrt(144)+π≈15.14159`), Focus Guard (`#focus`), TrueOS Store 16 ứng dụng/HTTP 200/WebKit render, Terminal Deepin.
- Các kết quả trên là kiểm thử trước đây; **chưa retest Store/VS Code/browser/calculator/Focus Guard… trên ổ cài `000ee85`**. Lưu ý Store bind loopback `127.0.0.1:8090`, hostfwd `8091` không thay thế test trong guest.

### 6.5. Ghi chú cũ về tối ưu chưa xác minh

Một số tối ưu chỉnh local từng ghi nhận (lazy-load Store iframe, dừng splash animation, preload wallpaper/logo, ký hiệu calculator `×`/`÷`, `python -X utf8`) chưa được xác minh lại trên ổ cài/ISO cuối.

## 7. Hạn chế, tồn đọng và việc cần làm tiếp

- **Đã đạt:** cài đặt đĩa thật + reboot riêng vào hệ thống đã cài trên `000ee85`; autologin `minhanh`, hostname `trueos`, kernel `6.6.84-amd64-desktop-hwe`, sudo cần mật khẩu; GRUB mặc định TrueOS không còn stock `6.12` ở menu chính. **Không cần làm lại cài đặt/reboot cơ bản.**
- **Chưa retest toàn bộ ứng dụng trên ổ cài:** Store, VS Code, browser WebKit, calculator, Focus Guard, TrueCode IDE… mới chỉ có kết quả các phiên trước/live; cần retest như người dùng thật trên `installer-test-000ee85.qcow2` nếu muốn tuyên bố “mọi app hoạt động trên hệ thống đã cài”. Không phóng đại kết quả hiện có.
- **Chưa xác nhận UEFI boot firmware:** QEMU dùng BIOS/SeaBIOS mặc định; installer đã cài cả hai target UEFI/BIOS nhưng mới xác nhận đường boot BIOS. Theme GRUB hiện mặc định đơn giản, chưa branded (cosmetic).
- **Bằng chứng file `/boot`:** chưa có danh sách file từ `ls /boot` do lệnh driver bị OCR lỗi quyền; chỉ nên dùng `uname -r`, GRUB screenshot/OCR, `findmnt`/`lsblk` nếu cần kiểm tra thêm. Không suy diễn quá mức từ lệnh lỗi.
- **Live mode:** mới boot thật xác nhận trên `29a19ff`; chưa boot lại live riêng `ce10cae`/`000ee85`.
- **Workflow local chưa push:** `.github/workflows/build-trueedu-iso.yml` vẫn modified/uncommitted do `gh` token thiếu scope `workflow`; đã gồm checks installer + publish upload từng asset riêng, retry tối đa 8 lần backoff `15s * attempt`, fail rõ nếu hết retry. Cần user cấp scope `gh auth refresh -h github.com -s workflow` (hoặc chủ repo cập nhật), rồi commit/push workflow và xác nhận CI xanh. Remote đã rebuild từ commit không có workflow mới; `000ee85` may mắn thành công attempt 1, nhưng HTTP408 có thể tái diễn.
- **Git/docs:** theo lead, `WORK_LOG.md`, `WORK_SUMMARY.md`, `AGENT_HANDOVER_PROMPT.md` và source/tests sẽ được lead commit; riêng workflow local vẫn chưa push.
- **Checksum cũ:** `.iso.sha256` stale `6218743f…` do ACL; file đúng là `TrueOS-v1.0-amd64.sha256` với hash `14fcf02b…04efe3ad`. Không phải lỗi build.
- **Hạn chế cũ chưa xác minh lại trên ổ cài:** VS Code chưa có gói tiếng Việt chính thức (UI tiếng Anh); `dde-shell`/dock Qt thiếu `.qm`; TCG chậm; compositing bị tắt trong VM có thể nhắc “ứng dụng cần hiệu ứng cửa sổ”; ghi chú cũ về IDE Python cp1252/`python -X utf8`.

## 7bis. Retest ứng dụng trên ổ cài `000ee85` (2026-12-18)

Báo cáo chi tiết: `D:\TrueEdu-ISO\acceptance-2026-12-18-retest\RETEST-REPORT-2026-12-18.md`.

Kết luận nhanh (không tuyên bố "mọi app OK"):

- Desktop + ổ cài: đăng nhập `minhanh`/`trueos`/kernel `6.6.84-amd64-desktop-hwe`; locale `vi_VN.UTF-8`; font Google Sans cài đúng; GTK theme `deepin-dark`. Còn lưu ý cosmetic: thanh tiêu đề trên cùng và dải ~30px trên dock vẫn sáng dù theme tối.
- **Store KHÔNG đạt:** "Tải & Cài ngay" cho cả APT và `.exe` trả `ok:true`/"Đã cài", API đánh dấu `installed`, nhưng payload ghi `mode: dry_run_apt` / `execution_mode: dry_run`, `wine_binary: null`; `dpkg`/`pgrep`/`dpkg.log` xác nhận không có gói/tiến trình/apt thật. Fixture bundled `.exe` 128 byte là "Harmless Test Fixture", không phải phần mềm.
- **Wine không có trong PATH** trong guest (`command -v wine wine64` rỗng; `wine --version` → không tìm thấy lệnh). TrueOS Store "Windows .exe" path chỉ demo dry-run.
- Deepin Calculator native mở và tính được `7 × 8 = 56`; Web preview calculator và trang Sổ tay/Bảng tuần hoàn chỉ render/một phần tương tác — chưa đủ kết luận toàn bộ.
- Chưa retest (không ghi đạt): Focus Guard, TrueCode IDE, VS Code, browser `window.open`/`file://`. Hai subagent UI thất bại vì lỗi máy chủ (HTTP 522/TRANSPORT); evidence thư mục: `D:\TrueEdu-ISO\acceptance-2026-12-18-retest\`.
- **Chưa rebuild/ISO mới**: ghi nhận trên `000ee85`; không commit/push; `.github/workflows/...` vẫn modified sẵn.

## 7ter. Bản vá audit 2026-12-19 (đã sửa trong working tree — CHƯA rebuild ISO, CHƯA runtime-verify trên guest)

Chi tiết từng mục: `D:\TrueEdu-ISO\acceptance-2026-12-18-retest\FIX-2026-12-19.md`. Mục này **không** tuyên bố nghiệm thu; mọi thứ vẫn `Chưa đến mức "đạt"` cho tới khi rebuild ISO và retest trên VM.

- **Store server (`edu-store-web/server.py`):** cài APT chỉ chạy thật khi `--allow-live-apt` + `posix` + có `apt-get`, kèm kiểm chứng `dpkg-query -W -f=${Status}` chứa `install ok installed`; mọi trường hợp còn lại (fixture ≤1KB, thiếu wine64, thiếu `--allow-live-apt`, `os.name != posix`) → trả `simulated: true` và **không** ghi `installed` vào `state.json`; history ghi thêm `simulated: true`. `/api/focus/start` validate `subject` (≤80 ký tự) và `minutes` qua `parse_focus_minutes` (nguyên, 1..=480; sai → HTTP 400); `/api/focus/stop` + `/api/focus/check` validate target (1–253 ký tự); các endpoint focus trả `error` khi focus-guard thoát ≠ 0. `/api/ide/run` thêm `error` khi chạy lỗi/timeout.
- **Store web (`edu-store-web/public/store.js`):** tìm kiếm bỏ dấu tiếng Việt (`foldVi`); kết quả cài hiển thị rõ "MÔ PHỎNG — KHÔNG CÀI ĐẶT THẬT" kèm `detail.note`/`detail.command`; cài hàng loạt đếm cài thật/mô phỏng/lỗi; drawer tự cập nhật badge/nút sau khi cài xong; script phòng máy sinh ra trung thực (không `--dry-run`, kiểm fixture 128B, báo `wc -c`, yêu cầu root, báo rõ là tham khảo); subtitle view "đã cài đặt" đúng nghĩa (chỉ bản cài thật).
- **Focus Guard (Rust):** mọi JSON có `enforcement: "simulate"`; `--minutes` giới hạn 1..=480 (lỗi → exit 2); `focus_policy.toml` + README ghi rõ **không chặn thật** (không iptables/hosts/kill); thêm `ENFORCEMENT_MODE` + `ended` vào JSON; thêm `README.md` cho crate.
- **Preview desktop (`eduos_desktop_preview.html`):** sửa lỗi token `%` (pct postfix), `tan` gần ±kπ báo lỗi, IDE Python hiển thị `error`/stderr, tự ẩn iframe khi chạy Python/đổi ngôn ngữ, poll `/api/focus/status` 1s để ẩn/hiện badge focus (gguard `focusLoading`), parse phút nghiêm ngặt (1..=480), `openWindowForHash()` dùng chung cho `hashchange`, nhãn "36 nguyên tố đầu (H→Kr)".
- **TrueOS Browser (`iso-builder/assets/trueos-browser.py`):** `normalize_url()` (đường dẫn cục bộ→`file://`, có scheme giữ nguyên, bare host→http); popup `window.open`/`target=_blank` qua tín hiệu `create` (mở cửa sổ thật); `js can open windows` bật; thoát khi đóng cửa sổ cuối.
- **ISO builder (`iso-builder/build_deepin_iso.sh`):** fallback calculator → `http://127.0.0.1:8090/desktop#calc` (trước đây thiếu `#calc` → rơi vào Store). `bash -n` OK.
- **verify đã chạy (mức công cụ, chưa phải runtime):** `python -m py_compile edu-store-web/server.py` OK; self-test cục bộ (parse_focus_minutes 11/11, is_fixture_exe 3/3, install_app dry-run wine+apt đều `simulated=True`, state không bẩn) OK; `node --check` store.js + script preview OK; `foldVi` test 8/8; `bash -n` build_deepin_iso.sh OK. **Chưa** rebuild ISO, **chưa** retest trên VM.
- **verify Rust (mới, 2026-12-19):** đã cài `stable-x86_64-pc-windows-gnu` + mingw-w64; `cargo test -p focus-guard` → **10 unit + 1 integration PASS, exit 0**. Compile phát hiện 14 struct literal thiếu field `enforcement` (đã bổ sung). Runtime CLI: `--minutes 0/481/1.5/abc/-5` → exit 2; `start --json` có `enforcement:"simulate"`; `status` có `ended` + đếm ngược; `check-target facebook.com` → `WOULD_BLOCK (dry-run)`.
- **verify HTTP end-to-end (mới):** `python edu-store-web/server.py --check` PASS exit 0 với `target/release/focus-guard.exe` mới build. Test trực tiếp: minutes 0/600/1.9 → 400; subject rỗng → 400 (sửa lỗi cũ đổi ngầm thành "Toán 12"); target rỗng → 400; start/stop 200 có `enforcement`/`ended`; `/api/install` trả `simulated:true`, `installed:{}`. Lưu ý: `find_rust_binary` ưu tiên `target/release` nên đã rebuild release (ảnh hưởng server cục bộ, **không** ảnh hưởng ISO vì builder tự compile trong container Debian 12).
- **verify UI thật (mới, Chromium headless/Puppeteer):** **30/30 + 7/7 PASS** — `parseFocusMinutes` 7 ca, `%` postfix `5%+1=1.05`, `tan` cực báo lỗi + `tan(45)` hiển thị `1`, hash routing `#calc/#focus/#ide`, badge + dòng "CHẾ ĐỘ MÔ PHỎNG", `foldVi`/tìm không dấu (`toan`==`toán`), IDE `SyntaxError` + ẩn/hiện khung HTML, badge focus tự hiện/đếm ngược/tự ẩn. Script: `D:\TrueEdu-ISO\acceptance-2026-12-18-retest\uitest\`.

## 8. Đường dẫn quan trọng

| Mục | Đường dẫn |
|---|---|
| ISO chuẩn/release hiện tại (build `000ee85`, hash `14fcf02b…04efe3ad`) | `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso` |
| Checksum đúng hiện tại (`14fc…efe3ad`) | `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.sha256` |
| 4 phần ISO đã tải (attempt 1, build `000ee85`) | `D:\TrueEdu-ISO\run-50119114764` |
| Metadata xác minh ISO cuối | `D:\TrueEdu-ISO\acceptance-2026-12-18-final\final-iso-verification.txt` |
| Bằng chứng cài đặt thành công | `D:\TrueEdu-ISO\acceptance-2026-12-18-final\installer-*` — 100 file, gồm `installer-40-success.png`, `installer-acceptance-notes.md`, `installer-monitor-log.txt`, qcow info |
| Bằng chứng reboot hệ thống đã cài | `D:\TrueEdu-ISO\acceptance-2026-12-18-final\reboot-*` — 28 file, gồm `reboot-01-grub.png`, `reboot-09-whoami.*`, `reboot-10-hostname.*`, `reboot-11-uname-r.*`, `reboot-12-id.*`, `reboot-13-sudo-n-id.*` |
| Ổ đã cài để retest (qcow2-only, không gắn ISO) | `D:\TrueEdu-ISO\installer-test-000ee85.qcow2` — 32 GiB; allocated/file 13 GiB, `corrupt:false`; đã boot riêng thành công lên desktop/terminal |
| Backup bản chuẩn trước (`ce10cae`, hash `21f3a7c1…36e5ee`) | `D:\TrueEdu-ISO\TrueOS-v1.0-amd64-ce10cae.iso` |
| Backup cũ (`29a19ff`, hash `796f1a27…`) | `D:\TrueEdu-ISO\TrueOS-v1.0-amd64-29a19ff.iso` |
| Backup cũ hơn | `D:\TrueEdu-ISO\TrueOS-v1.0-amd64-6d57502.iso`, `TrueOS-v1.0-amd64-a4fc1eae.iso`, `TrueOS-v1.0-amd64-bdf565f.iso`, `TrueOS-v1.0-amd64-legacy-13ac101.iso` |
| Bằng chứng lịch sử vòng `29a19ff` thất bại | `D:\TrueEdu-ISO\acceptance-2026-12-17-evening\installer-ui-*`, `installer-ui-acceptance-notes.md` |
| Bằng chứng lịch sử vòng `ce10cae` thất bại | `D:\TrueEdu-ISO\acceptance-2026-12-17-evening\final-installer-*`, `final-installer-acceptance-notes.md`, `final-installer-monitor-log.txt`, `final-installer-qcow2-info-at-error.txt` |
| Ổ thử cài cũ (thất bại, không dùng để retest) | `D:\TrueEdu-ISO\installer-test.qcow2`, `D:\TrueEdu-ISO\installer-test-ce10.qcow2` |
| Checksum cũ còn stale do ACL | `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso.sha256` (`6218743f…`) |

**Boot lại ổ đã cài để retest:** launcher `start_novnc_vm.ps1` hiện chỉ nhận `IsoPath`, không có tham số đĩa; lần reboot cuối do lead boot **QEMU thủ công chỉ với qcow2, không gắn ISO**. Xem ví dụ lệnh tham khảo trong `AGENT_HANDOVER_PROMPT.md` mục 9.

## 9. Commit chính

**Phiên này (HEAD hiện tại `000ee85`):**

```text
3a8cd38  docs record installer verification
70b0681  fix(live): boot as non-admin trueos-live instead of live-config sudo user
c306dd3  fix(installer): bundle sgdisk and GRUB BIOS/UEFI toolchain offline
29a19ff  fix(live): avoid nested quoting in chroot sudo-group check
aaa05bc  fix(installer): build initramfs for real 6.6.84 kernel and harden installed boot
ce10cae  fix(installer): unmount source squashfs safely after rsync
000ee85  fix(installer): let chroot_run accept check and guard helper signatures
```

HEAD trước phiên là `6d57502`; HEAD hiện tại là `000ee8514e8af79a18bda996fe4aadaddc107a57`.

**Các commit từng ghi nhận trong phiên trước:**

```text
6a569a9  feat(trueos): bundle VS Code and make the OS dark, branded and Vietnamese-first
bdf565f  fix(trueos): compile gschema overrides in chroot, focus shortcut opens its window
6017e23  fix(trueos): user-owned config tree, dark selects, IDE default snippet
```

## 10. Tham chiếu vận hành (ghi chép cũ, chưa kiểm tra lại trạng thái dịch vụ)

- Web Preview: [http://127.0.0.1:8090/desktop](http://127.0.0.1:8090/desktop)
- noVNC: [http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=scale](http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=scale)
- Guest Store: [http://127.0.0.1:8091/](http://127.0.0.1:8091/)

Các địa chỉ trên là ghi chép vận hành cũ; tài liệu này không xác nhận dịch vụ nào đang chạy. Tham số mặc định launcher đã đối chiếu: VNC `5900`, noVNC `6080`, hostfwd Store `8091 -> 8090`.
