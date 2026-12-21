# TrueOS — Nhật ký đầu việc

## Đầu việc — 2026-12-11

### Phạm vi
Tối ưu sau ISO `bdf565f`, kiểm thử toàn bộ Web Preview và các app chính, sau đó sửa các lỗi có thể tái hiện.

### Đã có từ trước
- ISO cuối đã build và xác minh SHA-256.
- QEMU + noVNC đang hoạt động.
- VS Code, Dark Mode, Google Sans, Store, Browser, Calculator, Notebook, IDE và Focus Guard đã được tích hợp.
- Commit nền hiện tại: `bdf565f`.

## Giữa việc — kết quả kiểm thử vòng 1

### Đã pass
- Store: 16 app card, bộ lọc và giao diện tiếng Việt.
- Browser: trang start, thanh địa chỉ, Store local.
- Calculator engine: `14`, `1024`, `0.5`, `15.141592653...`.
- Notebook: 36 nguyên tố; Fe hiển thị đúng chi tiết.
- Focus Guard: start/status/block/stop.
- TrueCode IDE: chạy code trả `exit 0`; snippet mặc định và select tối đã được test trên preview.
- VS Code: Welcome/workbench dark, không còn EACCES sau fix ownership.
- ISO cuối: `gtk-theme=deepin-dark`, `color-scheme=prefer-dark`, schema compiled có `deepin-dark`, 10 desktop icons, Focus Guard có `#focus`.

### Bug phát hiện trong vòng test
- `/api/ide/run` dùng Python `-I`, khiến `PYTHONIOENCODING` bị bỏ qua trên Windows và output tiếng Việt có thể lỗi cp1252.
- Splash overlay vẫn `display:flex` sau khi opacity về 0; animation aura tiếp tục chạy nền.
- Store iframe tải ngay lúc mở desktop dù cửa sổ Store chưa được mở.
- Calculator hiển thị `*` và `/`, không thân thiện với người dùng phổ thông.
- Preview Browser srcdoc thiếu `<title>`.

## Giữa việc — kết quả kiểm thử vòng 2

- `py_compile`, `bash -n`, `node --check` và Store self-check đều pass.
- Lần test IDE UTF-8 bằng `curl` trong Git Bash trả lỗi decode vì shell gửi chuỗi tiếng Việt bằng encoding Windows (`0xe0`), không phải UTF-8.
- Client Python gửi JSON UTF-8 chuẩn đã pass: `ok=True`, `exit=0`, output giữ đúng `Xin chào TrueOS — tiếng Việt: ế ộ ữ đ`.
- Test DOM preview pass: Store iframe chưa có `src` khi mở IDE; splash chuyển `display:none`; IDE có snippet mặc định; calculator có nhãn `×`/`÷`.

## Cuối việc — tối ưu đã áp dụng local và đã kiểm thử

- `server.py`: thêm `python -X utf8` cho sandbox IDE, giữ `-I` để cô lập môi trường.
- Preview shell:
  - lazy-load Store iframe khi mở cửa sổ;
  - splash thêm trạng thái `gone` để dừng animation hoàn toàn sau fade;
  - preload wallpaper/logo;
  - Browser srcdoc có `<title>`;
  - Calculator hiển thị `×`/`÷` nhưng giữ toán tử nội bộ `*`/`/`.
- Kiểm tra pass:
  - Python compile;
  - `bash -n iso-builder/build_deepin_iso.sh`;
  - `node --check` JS inline;
  - Store self-check HTTP 200;
  - IDE UTF-8 bằng client Python;
  - lazy iframe/splash/editor/calculator bằng DOM snapshot/evaluate.

### Kết thúc vòng tối ưu
- Commit đã tạo: `5e16729 perf(trueos): lazy-load preview store and harden UTF-8 IDE output`.
- Đã push thành công lên `origin/main`.
- Các test local pass trước khi push: Python compile, `bash -n`, `node --check`, Store self-check HTTP 200, IDE UTF-8 chuẩn, lazy iframe, splash `display:none`, snippet IDE và nhãn calculator.
- Push này cần một workflow ISO mới để đưa các tối ưu vào file ISO phát hành; ISO hiện trên đĩa vẫn là build `bdf565f` cho đến khi workflow mới hoàn tất.
- `WORK_SUMMARY.md` giữ trạng thái ISO trước vòng tối ưu; file này là nhật ký chi tiết của vòng hiện tại.

## Cuối việc — ISO mới `5e16729` đã phát hành và cập nhật

- Workflow ISO `48680110523` hoàn tất thành công cho commit `5e16729`.
- Đã tải 4 part ISO từ release `v1.0.0-trueos`, ghép thành `TrueOS-v1.0-amd64.iso` và verify SHA-256 khớp `5994c127ebea9bc7d240d8f6900ea2c34df220dc0e8fc89218b2e2649fafa255`.
- ISO chuẩn `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso` đã được thay bằng bản mới; bản cũ `a4fc1eae…` giữ lại thành `TrueOS-v1.0-amd64-a4fc1eae.iso`.
- `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.sha256` đã cập nhật hash mới; riêng `TrueOS-v1.0-amd64.iso.sha256` không ghi được do ACL (user chỉ có quyền RX) nên vẫn chứa hash cũ `6218743f…`.

## Cuối việc — bàn giao bằng một prompt duy nhất (2026-12-17)

- Đã tạo `AGENT_HANDOVER_PROMPT.md`: một prompt tự chứa để agent khác tiếp quản toàn bộ dự án.
- Nội dung gồm: mục tiêu, môi trường Windows (đường dẫn QEMU/noVNC/Python/gh), trạng thái Git
  (HEAD `6d57502`, có thay đổi chưa commit gồm workflow + tài liệu), trạng thái ISO/release
  (hash `5994c127…`, run `49326520316`, điểm bất thường cần xác minh installer),
  danh sách việc đã xong, bẫy kỹ thuật (Store bind loopback nên hostfwd 8091 reset là đúng,
  ACL file `.iso.sha256`, TCG chậm, `python` stub, glib-compile-schemas, apt/lastore),
  thứ tự việc cần làm và quy tắc ghi Markdown đầu/giữa/cuối việc.
- Việc còn mở: commit phần workflow/tài liệu đang dở; xác minh installer có thật sự trong ISO;
  nếu cần thì rebuild, tải ISO, verify SHA, boot QEMU + noVNC và test lại toàn bộ app.

## Đầu việc — tiếp quản dự án từ `C:\Users\plotburn\TrueOS` (2026-12-17, tối)

### Phạm vi
- Tiếp quản theo `AGENT_HANDOVER_PROMPT.md`: rà soát working tree (HEAD `6d57502`, nhánh `main`),
  chạy đủ kiểm tra của workflow mới rồi commit/push phần đang dở.
- Xác minh installer native có thực sự được đóng vào SquashFS/ISO phát hành hay không; nếu thiếu
  thì tìm nguyên nhân trong `iso-builder/build_deepin_iso.sh`, sửa, rebuild và kiểm thử thực tế.
- Nguyên tắc: không tuyên bố hoàn tất khi chưa boot test thật; mọi thay đổi phải vào source + ISO.

### Trạng thái lúc nhận
- `git status`: sửa `.github/workflows/build-trueedu-iso.yml`, `WORK_LOG.md`, `WORK_SUMMARY.md`;
  untracked `AGENT_HANDOVER_PROMPT.md`.
- ISO trên đĩa: `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso` (5,767,888,896 bytes, sửa lần cuối 2026-12-17 06:55).
- Có sẵn các thư mục `acceptance-2026-12-17`, `run-48680110523` trong `D:\TrueEdu-ISO` để đối chiếu.

## Giữa việc — kiểm tra phần đang dở và đối chiếu ISO hiện tại (2026-12-17, tối)

### Kiểm tra workflow (đều pass)
- `py_compile` (`server.py`, `trueos_installer.py`, `trueos_installer_helper.py`): pass.
- `unittest discover -s installer-ui/tests -v`: 4/4 test pass.
- `node --check edu-store-web/public/store.js`: pass.
- `server.py --check`: OK HTTP 200 trên tất cả endpoint.
- `bash -n iso-builder/build_deepin_iso.sh` và `bash -n installer-ui/trueos-installer-launch`: pass.
- `.github/workflows/build-trueedu-iso.yml` có bước kiểm tra installer mới; đã sẵn sàng commit cùng tài liệu.

### Đối chiếu ISO thực tế — phát hiện quan trọng, sửa giả định trong bàn giao cũ
- Tự tính SHA-256 `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso`: `5994c127ebea9bc7d240d8f6900ea2c34df220dc0e8fc89218b2e2649fafa255` (5,767,888,896 bytes), khớp `TrueOS-v1.0-amd64.sha256`; file `.iso.sha256` vẫn là hash cũ `6218743f…` do ACL (không phải lỗi build).
- Log thật của workflow `48680110523` (commit `5e16729`) trên GitHub ghi hash build `95de4fbd5c47dc18d51a91d890fe683cb1ec4083349f1586e4dd6bd7c3406a48`, kích thước SquashFS 4,859,927.45 KB. Vì vậy ghi chú cũ “ISO `5e16729` có hash `5994c127…`” là **không chính xác**.
- Workflow `49326520316` (commit `6d57502`) ghi hash `5994c127…`, kích thước SquashFS 4,741,652.95 KB; GitHub Release `v1.0.0-trueos` có asset cập nhật lúc 2026-12-14T16:01Z, digest từng part do GitHub trả về (sẽ đối chiếu tiếp với file local).
- Đã trích `live/filesystem.squashfs` từ ISO hiện tại và liệt kê 393,953 entry. **Installer native CÓ trong ISO hiện tại**: `usr/local/sbin/trueos-installer` (282 B), `usr/lib/trueos-installer/trueos_installer.py` (11,015 B), `trueos_installer_helper.py` (15,646 B), `trueos-installer.css` (457 B), `usr/local/bin/trueos-session` (684 B), `etc/systemd/system/trueos-installer.service` + `.socket`, `trueos-store.service`, `home/trueos-live/Desktop`, các app chính. Các file installer mang timestamp build 2026-12-14 22:55 (giờ địa phương), tức được đóng bởi run mới, không phải asset cũ.
- Menu GRUB trong ISO hiện tại có đủ 2 mục “Install TrueOS v1.0 to Disk” (thường + Safe Graphics) với `trueos.installer=1`; ISOLINUX `live.cfg` cũng có `install` và `install-safe`.
- Phát hiện phụ: SquashFS còn sót binary/package cũ của Deepin installer (`usr/bin/deepin-installer*`, `usr/lib/deepin-installer`, `var/lib/dpkg/info/deepin-installer.*`); các thư mục cấu hình/UI đã bị xóa. Cần đánh giá xem có ảnh hưởng khởi động/autostart không.
- Log CI cho thấy cả run cũ lẫn run mới đều tải base ISO thiếu `12,824,576` bytes so với kích thước kỳ vọng (`5546303488` vs `5559128064`) mà chỉ cảnh báo; cần xem xét siết kiểm tra toàn vẹn base ISO.
- Bước tiếp theo: đối chiếu hash từng file installer trong ISO với source repo, đọc mã installer/helper, sau đó boot QEMU thực tế để kiểm thử luồng cài đặt và các app.

### Đối chiếu file installer trong ISO với repo
- Hash SHA-256 các file trích từ SquashFS khớp 100% source tại HEAD: `trueos_installer.py`, `trueos_installer_helper.py`, `trueos-installer.css`, `trueos-installer-launch`, `server.py`, `trueos-browser.py`.
- `trueos-installer-launch` từ chối chạy nếu `/proc/cmdline` không có `trueos.installer=1`.

### Commit/push phần đang dở
- Push commit `d7d498b` bị GitHub từ chối: token gh hiện tại thiếu scope `workflow`, không cho cập nhật `.github/workflows/build-trueedu-iso.yml`.
- Đã tách phần workflow ra khỏi commit; push thành công commit `3a8cd38` (`docs: record native installer verification in current ISO`) gồm WORK_LOG, WORK_SUMMARY, AGENT_HANDOVER_PROMPT lên `origin/main`.
- Phần sửa workflow kiểm tra installer vẫn giữ nguyên trong working tree local (chưa push được), chờ cấp scope `workflow`.
- Workflow `50078001733` chạy trên `3a8cd38` báo success lúc 2026-12-17T14:48:59Z (theo dõi asset release sau).

### Boot thật ISO hiện tại bằng launcher chính thức (QEMU TCG + noVNC VNC 5900/6080)
- QEMU PID 10760 khởi động 21:33:30; desktop hiện sau khoảng 5 phút; ảnh OCR xác nhận có wallpaper TrueOS, panel giờ 21:41 17/12/2026, 10 biểu tượng desktop (Computer, LibreOffice Writer, Máy tính khoa học, Sổ tay công thức, TrueCode IDE, Focus Guard, TrueOS Store, Trình duyệt TrueOS, Visual Studio Code…).
- Mở được terminal Deepin (Ctrl+Alt+T sau khi đóng launcher) và chạy lệnh thật trong guest.

### BUG NGHIÊM TRỌNG phát hiện khi test thật: live session đăng nhập sai tài khoản
- Trong terminal guest: `whoami` → `user`; `id` → `uid=1000(user) gid=1000(user) groups=...27(sudo),29(audio),44(video),...`; `sudo -n id` → `uid=0(root)` (thành công không cần mật khẩu).
- Đây KHÔNG phải tài khoản `trueos-live` dự kiến: SquashFS chỉ có `trueos-live` (uid 997, system account, nhóm phụ `trueos-installer`, KHÔNG ở nhóm `sudo`); không có `user` trong `/etc/passwd` tĩnh và `/home` chỉ có `trueos-live`.
- Nguyên nhân gốc: base dùng `live-config` (`/usr/lib/live/config/0030-user-setup`, `0040-sudo`, `0100-lightdm`). Khi cmdline không có `username=`, live-config tự tạo user mặc định `user` (UID 1000), thêm `/etc/sudoers.d/live` NOPASSWD và sửa `autologin-user` trong `/etc/lightdm/lightdm.conf` thành `user`, đè lên cấu hình `99-trueos-live.conf` ta đặt sẵn.
- Hậu quả: live desktop chạy bằng tài khoản có toàn quyền root không mật khẩu, không thuộc nhóm `trueos-installer`; desktop/autostart chạy từ home `user` không phải home TrueOS đã chuẩn bị; wizard native nếu chạy dưới `user` sẽ không kết nối được socket root-only (Permission denied). Cần sửa bắt buộc trước khi coi installer/live session hoạt động.
- Hướng sửa dự kiến: tạo `trueos-live` là tài khoản người dùng thường (UID >= UID_MIN 1000, không `--system`) với mật khẩu random, không sudo; thêm `live-config.username=trueos-live live-config.noroot` vào mọi entry Live/Install trong GRUB và ISOLINUX để live-config dùng đúng tài khoản, không tạo `user`/không cấp NOPASSWD sudo; thêm test hồi quy; rebuild và boot lại xác minh `whoami`, `id`, `sudo -n id` thất bại, installer UI kết nối backend.

## Giữa việc — sửa live session, CI thất bại do quoting và phát hiện thiếu toolchain installer

### Thay đổi đã làm cho live session
- Sửa `iso-builder/build_deepin_iso.sh`: `trueos-live` tạo bằng `useradd --create-home --user-group ...` (không `--system`) để có UID thường >=1000; kiểm tra lúc build UID>=1000 và không thuộc nhóm `sudo`; mật khẩu random, không thêm vào sudo.
- Thêm `live-config.username=trueos-live live-config.noroot` vào 4 entry GRUB + 4 entry ISOLINUX kiểu Live/Install (không đụng entry kiểm tra SHA).
- Thêm `installer-ui/tests/test_live_boot_contract.py` kiểm tra hợp đồng cmdline/tài khoản. 8 test pass local.
- Commit `70b0681` đã push lên `origin/main`; workflow `50081552880` chạy và **FAIL** ở bước remaster.

### Nguyên nhân CI fail (đã sửa)
- Log: `/work/iso-builder/build_deepin_iso.sh: line 1132: $1: unbound variable`. Do dòng kiểm tra UID ban đầu dùng `awk -F: '$1=="trueos-live"...'` nằm trong khối `chroot ... /bin/sh -c '...'` đã được bao bằng nháy đơn từ host; dấu nháy đơn của awk làm vỡ quoting, host shell hiểu `$1`.
- Đã thay bằng `grep "^trueos-live:" /etc/passwd | cut -d: -f3/-f4` (cùng mẫu các dòng kế bên đang dùng). Lưu ý: không đặt dấu nháy đơn mới bên trong khối chroot đó.

### Blocker thứ hai: toolchain cài đặt không có trong base ISO
- Đối chiếu danh sách 393,953 entry của SquashFS: **không có `sgdisk`/`gdisk`**, **không có `grub-install`**, không có bất kỳ GRUB module `.mod`/`boot.img` nào (`/usr/lib/grub` chỉ có mỗi file text `grub-mkconfig_lib`). Base chỉ cài `grub-common` (có `grub-mkconfig`, `grub-probe`, `grub-mkimage`), thiếu `grub2-common`, `grub-pc-bin`, `grub-efi-amd64-bin`, `gdisk`.
- Hậu quả: helper `preflight()` yêu cầu `sgdisk` và `grub-install` sẽ báo “Thiếu công cụ installer: sgdisk, grub-install…” ngay khi bấm Làm mới/khởi động wizard; kể cả bỏ preflight thì `grub-install --target=x86_64-efi` và `--target=i386-pc` không thể chạy. Installer chưa thể cài thật nếu không bundle các gói này.
- Các tool còn lại đã có: `lsblk`, `findmnt`, `partprobe`, `mkfs.vfat` (symlink→mkfs.fat), `mkfs.ext4` (→mke2fs), `mount`, `umount`, `rsync`, `chroot`, `grub-mkconfig`, `grub-probe`, `grub-mkimage`, `update-initramfs`, `useradd`, `userdel`, `usermod`, `chpasswd`, `passwd`, `efibootmgr`. Rootfs là usr-merged: `/sbin` là symlink tới `usr/sbin`.
- Đã kiểm tra gói Debian bookworm tải về: `gdisk_1.0.9-2.1_amd64.deb` chứa `/sbin/sgdisk` (207 KB); `grub2-common_2.06-13+deb12u2` chứa `/usr/sbin/grub-install`; `grub-pc-bin` chứa `/usr/lib/grub/i386-pc/{boot.img,kernel.img,normal.mod,grub-bios-setup,...}` (275 module `.mod`); `grub-efi-amd64-bin` chứa `/usr/lib/grub/x86_64-efi/{kernel.img,normal.mod,...}`; `grub-common` đồng bộ phiên bản.
- Đã thêm bước `[5.10d]` vào build script: host `apt-get download gdisk grub2-common grub-common grub-efi-amd64-bin grub-pc-bin`, `dpkg-deb -x` vào staging, merge `usr/` + `etc/` vào rootfs, cài riêng các binary gdisk từ `sbin/` vào `/usr/sbin/` để không phá symlink `/sbin`, kiểm tra đủ executable/module/boot.img và fail build nếu thiếu. Thêm test hợp đồng toolchain.
- Release hiện tại sau run `50078001733` (docs `3a8cd38`, vẫn còn bug tài khoản live) đã bị ghi đè bởi asset mới có digest khác `5994c127…`; run `50081552880` fail nên chưa publish. Sẽ chỉ thay ISO chuẩn sau khi build mới pass + verify + boot test.

### CI run `50084704872` (commit `c306dd3`) — fail lần nữa do quoting, đã sửa
- Log fail: `: 32: Syntax error: end of file unexpected (expecting "then")`, xảy ra trong khối chroot tài khoản. Nguyên nhân: dòng kiểm tra nhóm `id -nG trueos-live | tr ' ' '\n' | grep -qx sudo` có nháy đơn bên trong argument nháy đơn của `chroot ... -c`; host shell strip quote làm vỡ câu lệnh trước khi dash nhận.
- Đã thay bằng `id -nG trueos-live | grep -qw sudo` (không cần quote). Các dòng `grep -q '^trueos:'` cũ vẫn hợp lệ vì pattern không có khoảng trắng/ký tự host mở rộng; không sửa các dòng đó.
- Bổ sung test `test_embedded_chroot_account_script_avoids_host_expanded_quoting`: cấm `awk ` và `tr ' '` trong khối chroot; kiểm tra mọi `$` số/@... phải nằm trong nháy kép hoặc escape. Tổng 12 test pass local, `bash -n` pass.

## Cuối việc (mốc 1) — ISO mới `29a19ff` build thành công, đã verify và boot thật (2026-12-17 ~23:00)

- Đã push commit `29a19ff`; workflow `50087130573` kết thúc **success** lúc 2026-12-17T15:40:16Z.
- Log CI xác nhận bước `[5.10d]`: tải/giải nén `gdisk_1.0.9-2.1`, `grub-common`, `grub-efi-amd64-bin`, `grub-pc-bin`, `grub2-common` đều version `2.06-13+deb12u2` (grub); dòng “installer toolchain bundled: sgdisk + GRUB BIOS (i386-pc) + UEFI (x86_64-efi)”. SquashFS mới: 394,685 entry, 4,752,945.79 KB.
- CI in hash `796f1a277f2f5c44f102a3507767c8156052a5360b1f4225d9433a2485167f68`. Release `v1.0.0-trueos` cập nhật lúc 15:40:11Z.
- Đã tải đủ 4 part + `.sha256` vào `D:\TrueEdu-ISO\run-50087130573`. Tự tính SHA-256 từng part: `part.00 b5ca9047…`, `part.01 803ae1f1…`, `part.02 55f96…`, `part.03 dcd6089d…` — tất cả khớp digest GitHub API. Ghép bằng `copy /b`, kích thước 5,779,243,008 bytes; tự tính hash toàn ISO khớp `796f1a27…67f68` (11 giây).
- Đã giữ bản chuẩn cũ thành `D:\TrueEdu-ISO\TrueOS-v1.0-amd64-6d57502.iso` (hash cũ `5994c127…`); thay `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso` bằng bản mới, hash lại lần nữa trên file chuẩn đúng `796f1a27…67f68`; cập nhật `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.sha256`. File `.iso.sha256` vẫn cũ do ACL (không phải lỗi build).
- Kiểm tra SquashFS mới: `trueos-live:x:1000:1000::/home/trueos-live:/bin/bash`; group `sudo:x:27:` rỗng, `trueos-installer:x:985:trueos-live`, `trueos-live:x:1000:`; có `/usr/sbin/sgdisk` 207,264 B, `/usr/sbin/grub-install` 1,202,528 B, `/usr/bin/grub-mkimage` 362,760 B, `/usr/sbin/grub-mkconfig` 8,660 B, `/usr/lib/grub/i386-pc/grub-bios-setup` 966,256 B, 541 file `.mod`, các ảnh boot/kernel i386-pc. Boot config trong ISO final có đủ `live-config.username=trueos-live live-config.noroot` ở 8 entry live/install.
- **Boot thật lần 1 (live mode) bằng launcher chính thức**, ISO chuẩn mới: QEMU PID 18592 start22:46:58, desktop lên ~22:52 (800×600), wallpaper TrueOS + icon; đăng nhập thật là `trueos-live`. Mở terminal bằng Super→gõ terminal→Enter (widget chờ), rồi Ctrl+Alt+T:
  - `whoami` → `trueos-live`.
  - `id` → `uid=1000(trueos-live) gid=1000(trueos-live) nhóm=1000(trueos-live),29(audio),44(video),985(trueos-installer)` (OCR dòng xuống dòng).
  - `sudo -n id` → `sudo: bắt buộc phải có mật khẩu`; sau đó `END` — KHÔNG có root không mật khẩu. Bug tài khoản đã được khắc phục trên ISO thật.
  - `cat /proc/cmdline` runtime xác nhận `... union=overlay liv[e]-config.username=trueos-live live-config.noroot locales=vi_VN.UTF-8 ...`. noVNC `http://127.0.0.1:6080/vnc.html` trả HTTP200. Autostart Store/TrueOS Browser đã mở (tiêu đề `TrueOS Browser http://127.0.0.1:8090/`).
  - Screenshot bằng chứng: `D:\TrueEdu-ISO\acceptance-2026-12-17-evening\new-*.png` (live desktop, whoami/id, sudo denied, cmdline) và `term-*.png`, `guest-status.png` của bản cũ (bug).
- **Boot thật lần 2 (installer mode)** bằng QEMU thủ công với ISO chuẩn mới + ổ trống `D:\TrueEdu-ISO\installer-test.qcow2` 32 GiB: bắt frame ISOLINUX bằng harness `%TEMP%\trueos-acceptance\menu.py`, OCR xác nhận menu TrueOS; phân tích màu pixel cho thấy mặc định highlight dòng 1 (Try Live), sau Down Down highlight chuyển sang dòng 3 **Install TrueOS v1.0 to Disk (Kernel 6.6 LTS)** mới gửi Enter. Ảnh `boot-menu-default.png`, `boot-menu-install-selected.png`.
- Wizard native đã thực sự mở dưới tài khoản live KHÔNG sudo, OCR thấy tiêu đề “Cài đặt TrueOS”, cảnh báo xóa dữ liệu, mục “1. Chọn ổ đĩa”, combo `/dev/vda — Unknown disk — 32.0`…, nút “Làm mới danh sách ổ đĩa”, các trường Tên hiển thị/Tên người dùng/Mật khẩu/Xác nhận mật khẩu. Việc hiện `/dev/vda` chứng minh socket activation + quyền nhóm `trueos-installer` + backend `list_disks` hoạt động. Ảnh `installer-boot1.png` (đã OCR).
- Lúc ghi log: SubAgent `installer-driver` đang nhập form và thử cài thật lên qcow2; `backend-auditor` đang audit tĩnh các rủi ro sau `list_disks`; `docs-steward` cập nhật WORK_SUMMARY. **Chưa có kết quả cài đặt thực tế/khởi động hệ thống đã cài**, chưa được tuyên bố installer hoàn tất.

## Giữa việc — kết quả audit backend + thử cài thật trên ISO `29a19ff` (23:27–23:35)

### Thử nghiệm thực tế của SubAgent `installer-driver`
- Form GTK 900×650 bị cắt cạnh dưới trên màn hình800×600; driver đã nhập `trueos lab`, `minhanh`, mật khẩu `trueoslab2026` (13 ký tự ẩn), cuộn xuống, nhập `ERASE /dev/vda` (kiểm tra glyph/màu), bấm phần trên của nút cài màu xanh tại (740,588).
- Backend thật đã chạy: trạng thái đổi “Đang xóa và tạo phân vùng trên /dev/vda (32.0 GB)…” → “Đang mount phân vùng hệ thống…” → **“Đang sao chép hệ thống TrueOS offline…”**. qcow2 tăng thật 196KiB → 512KiB → 4.3 → 5.38 → 7.88 → 8.7 → 9.4 GiB (lúc23:34:45 vẫn đang rsync). Như vậy sgdisk/mkfs/mount/rsync và quyền socket hoạt động thật, không chỉ mock.

### Báo cáo SubAgent `backend-auditor` (read-only) — blocker/likely bug
- **BLOCKER xác nhận:** helper cũ copy media `/live/vmlinuz-6.6` → target `/boot/vmlinuz-6.6`, chỉ kiểm tra `/lib/modules` tồn tại, rồi chạy `update-initramfs -c -k 6.6`. Target chỉ có module/config cho `6.6.84-amd64-desktop-hwe` và `6.12.20-amd64-desktop-rolling`; không có `/lib/modules/6.6`, không có `/boot/config-6.6`. `mkinitramfs` sẽ fail (thiếu config → fallback gzip rồi báo không hỗ trợ) hoặc tạo initrd không module. Dự kiến lỗi ở `stage=kernel` sau khi đã xóa/tạo lại phân vùng và rsync xong; chưa rollback.
- Host hash xác nhận `/live/vmlinuz-6.6` trong ISO giống hệt `/boot/vmlinuz-6.6.84-amd64-desktop-hwe` của rootfs (SHA-256 `1646e905…ba48a`, 14,060,872 B). Initrd ISO khác initrd gốc vì được append overlay Plymouth TrueOS.
- **Likely bug:** helper hardcode `user-session=deepin`/`autologin-session=deepin`; target chỉ có `usr/share/xsessions/dde-x11.desktop` (Name=deepin). LightDM chọn theo tên file `.desktop`, nên autologin sau cài sẽ rơi về greeter. Live config của ta đã đúng `dde-x11`.
- **Likely bug/spec mismatch:** GRUB generic dùng `version_find_latest`, sẽ đưa nhân stock 6.12.20 rolling lên menu mặc định thay vì6.6.84 HWE. Target không có `/etc/default/grub`, chỉ có `etc/default/grub.d/10_deepin.cfg`/`init-select.cfg`; generic grub-mkconfig vẫn chạy được. `99_deepin-boot-kit` dự kiến exit0 nhưng tạo submenu rỗng, phụ thuộc binary ngoài; script `08_fallback_counting`/`25_bli` tham chiếu module `increment`/`bli` không có trong GRUB2.06 → noise.
- **Minor:** symlink `etc/systemd/system/sockets.target.wants/trueos-installer.socket` bị bỏ quên sau cài; display name cho phép `:` → `useradd -c` fail muộn; reserved names thiếu nhiều tài khoản Deepin; nên xóa `trueos-live` khỏi target. Socket activation/sandbox/mount/rsync/group/fstab được đánh giá đúng thiết kế; rủi ro còn lại chưa chứng minh: udev partition chậm, UEFI removable trong chroot BIOS-boot chưa chạy thật.

### Bản vá đã áp dụng trong source (chờ rebuild + boot test)
- `installer-ui/trueos_installer_helper.py`:
  - Thêm `live_kernel_release()` đọc `/proc/sys/kernel/osrelease`, validate, kiểm tra live `/lib/modules/<release>` **và** `/boot/config-<release>`; `preflight()` trả thêm `"release"`.
  - `install_target` kiểm tra target có `lib/modules/<release>` + `boot/config-<release>`; copy kernel thành `/boot/vmlinuz-<release>`; chạy `update-initramfs -c -k <release>` timeout600s; bắt buộc `/boot/initrd.img-<release>` tồn tại, kích thước>0.
  - Xóa `trueos-live` khỏi target và assert `/etc/passwd` target không còn; `validate_display_name` cấm `:`/ký tự điều khiển; mở rộng `RESERVED_NAMES`.
  - Thêm `installed_desktop_session(root)` phát hiện `dde-x11` từ `/usr/share/xsessions`; ghi `user-session` + `autologin-session` đúng ID.
  - Thêm `quarantine_stock_kernels(root, release)`: chuyển các `vmlinuz-*`, `initrd.img-*`, `config-*`, `System.map-*` khác release vào `/boot/stock-kernels-disabled/` (không xoá) để chỉ6.6.84 được grub-mkconfig liệt kê.
  - Ghi `/etc/default/grub` TrueOS (`GRUB_DEFAULT=0`, timeout5, distributor TrueOS, quiet splash, tắt os-prober); gỡ `08_fallback_counting`, `25_bli`, `99_deepin-boot-kit` khỏi `/etc/grub.d`; dọn symlink socket treo; assert `grub.cfg` chứa `/boot/vmlinuz-<release>` và không còn `6.12.20-amd64-desktop-rolling`.
- `installer-ui/tests/test_helper.py`: cập nhật mock target có config/module/kernel, stock6.12 files, scripts GRUB, userdel trueos-live ảo; kiểm tra lệnh update-initramfs đúng release, kernel/initrd tên thật, LightDM dde-x11, quarantine, defaults, grub.cfg, grub-install cả hai target, display name có `:` bị từ chối, test thiếu module vẫn fail rõ. **13/13 test pass local**, py_compile pass. Chưa commit tại thời điểm ghi dòng này.

## Giữa việc — thử cài thật trên ISO `29a19ff` thất bại thật: Errno30 che TypeError ở unmount nguồn (23:39–23:43)

- SubAgent `installer-driver` xác nhận lúc 23:39:08, ổn định đến 23:40:07, trạng thái UI chính xác: `Cài đặt thất bại: [Errno 30] Read-only file system: '/tmp/trueos-installer-source-xshse_xc/rootfs'`. Nó đã rsync ~15 phút, qcow2 tăng thật từ196KiB → 512KiB (partition) → ... → 12.2GiB (last write23:38:33), QEMU sau đó idle CPU (~1994s không tăng), virtual32GiB, corrupt:false. Ảnh + OCR bằng chứng tại `D:\TrueEdu-ISO\acceptance-2026-12-17-evening\installer-ui-*`.
- **Nguyên nhân gốc thực tế (khác dự đoán kernel vì lỗi xảy ra sớm hơn):** helper dòng286 gọi `run_checked(["umount","-Rlf",str(source_mount)], timeout=30, check=False)`. `run_checked()` chỉ có tham số `timeout`, KHÔNG có `check` → `TypeError: run_checked() got an unexpected keyword argument 'check'` ngay sau khi rsync xong. Khi thoát khối `with tempfile.TemporaryDirectory(...)`, Python cố `rmtree` thư mục vẫn đang mount SquashFS read-only → `OSError [Errno30] Read-only file system` thay thế/che mất TypeError ban đầu. Vì vậy **chưa từng tới stage kernel** trên bản29a19ff; blocker module6.6.84 vẫn là rủi ro kế tiếp đã được auditor xác nhận và đã vá trước.
- Đã hủy workflow `50102944085` (build commit aaa05bc, chưa publish bản mới; ISO chuẩn/release vẫn là bản29a19ff hash796f1a27…).
- **Bản vá mới trong helper:** thêm `unmount_path(path, attempts=3)` chỉ dùng `run_checked(argv, timeout=30)` hợp lệ, thử lần lượt `umount <path>` → `umount -l <path>` → `umount -Rlf <path>`, kiểm tra `os.path.ismount`; lỗi/timeout được bắt để thử phương án kế. Thay `TemporaryDirectory` bằng `tempfile.mkdtemp` thủ công: chỉ `shutil.rmtree(ignore_errors=True)` sau khi unmount nguồn đã xác nhận thành công, không bao giờ để cleanup read-only đè lên lỗi gốc; nếu không unmount được mới báo RuntimeError rõ ràng sau khi đã thử. Outer `finally` dùng cùng `unmount_path` cho source và target (root + EFI).
- Cập nhật test: mock `run_checked` ở cả hai luồng nay `assertNotIn("check", kwargs)` để bắt đúng lỗi TypeError cũ; luồng thành công kiểm tra có lệnh unmount source/target bằng plain `umount` (không cần fallback `-Rlf`). **13/13 unittest pass**, py_compile pass.
- Ghi chú: `WORK_SUMMARY.md` đã được docs-steward cập nhật đến trạng thái aaa05bc/build501 cũ; cần cập nhật lại sau khi build bản unmount hoàn tất.

## Cuối việc (đang chờ publish) — build `ce10cae` thành công nhưng upload release bị GitHub HTTP408 (2026-12-18 ~00:00)

- Workflow `50104510164` (commit `ce10cae`): bước remaster **thành công**, log xác nhận `installer toolchain bundled`, SquashFS 4,752,950.03 KB, ISO ghi xong; hash CI in ra `ad37f46a7b0211803c5552a0bebd5902b75f8ccb029efaed43e20367b03f56c6`. Asset `.sha256` publish lúc16:54:56Z có nội dung đúng hash này.
- Bước publish **FAIL**: `HTTP 408: Upload body timed out due to inactivity` tại `...assets?...name=TrueOS-v1.0-amd64.iso.part.01`. Do `gh release upload ... --clobber` xóa asset cũ trước khi upload lại, release `v1.0.0-trueos` hiện **chỉ còn `TrueOS-v1.0-amd64.iso.sha256`**; các part cũ đã bị gỡ, bản mới chưa upload xong. **ISO chuẩn local `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso` vẫn nguyên bản đã verify29a19ff hash796f1a27…** (và backup còn đủ), không bị ảnh hưởng bởi publish fail.
- Đã lưu checksum attempt1 vào `D:\TrueEdu-ISO\run-50104510164` nhưng CHƯA có part của bản ad37…, chưa dùng làm ISO chuẩn.
- Đã chạy `gh run rerun 50104510164 --failed`: attempt 2 bắt đầu lúc16:59:40Z (23:59:40 VN), job started16:59:47Z, đang in_progress lúc00:00:51. Khi attempt2 publish thành công hash có thể khác attempt1 do timestamp; phải lấy hash thật từ log/asset của attempt2, tải đủ part, tự verify rồi mới thay ISO chuẩn.
- Đã sửa cục bộ (chưa push được do token thiếu scope `workflow`) bước Publish trong `.github/workflows/build-trueedu-iso.yml`: upload từng asset riêng, mỗi asset thử tối đa8 lần với backoff tăng dần, fail rõ nếu hết retry. Cùng file vẫn chứa các bước kiểm tra installer thêm từ đầu phiên.
- Chưa có bằng chứng bản ce10cae qua được rsync/unmount/kernel/GRUB trên VM; attempt2 đang build lại đúng source ce10cae.

## Cuối việc (mốc 2) — attempt 2 thành công, ISO cuối `ce10cae` đã verify và cài vào vị trí chuẩn (2026-12-18 ~00:23)

- Workflow `50104510164` attempt 2 (rerun `--failed`) kết thúc **success** lúc 2026-12-17T17:16:22Z cho commit `ce10caefb9e6ea30d636bb5e4783e4de675c0e62`. Log attempt2 ghi hash **`21f3a7c1db36dbec70b6f55de302bac5a3611cdcc8e8ff48eeda176d3836e5ee`**, SquashFS 4,752,950.09 KB; `Verify ... SHA-256` và `Publish ...` đều ✓.
- Release `v1.0.0-trueos` đã đầy đủ lại (updated17:16:17Z) với digest: part.00 `6522f529…a739`, part.01 `c0cf7357…9006`, part.02 `ca5b5504…ad15`, part.03 `31c1a687…a6f9`, sha256 asset digest `3065a5ed…7661`. Đã tải vào `D:\TrueEdu-ISO\run-50104510164-a2`; tự tính từng part đều **MATCH** digest GitHub; ghép ISO size 5,779,243,008 bytes; tự tính full SHA-256 đúng `21f3a7c1…36e5ee`, khớp release checksum và log CI.
- Đã giữ bản chuẩn trước thành `D:\TrueEdu-ISO\TrueOS-v1.0-amd64-29a19ff.iso` (hash796f1a27…). Đã cài bản ce10cae vào `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso`, hash lại file chuẩn đúng `21f3a7c1…36e5ee`; cập nhật `TrueOS-v1.0-amd64.sha256` (file `.iso.sha256` vẫn cũ do ACL). Các backup cũ vẫn còn: 6d57502, a4fc1eae, bdf565f, legacy13ac101.
- Kiểm tra trực tiếp trong SquashFS cuối: helper `usr/lib/trueos-installer/trueos_installer_helper.py` có SHA-256 `3c4af83d…977d` **trùng khớp** repo; có `live_kernel_release`, `installed_desktop_session`, `quarantine_stock_kernels`, `unmount_path`, timeout600. passwd trueos-live UID/GID1000; xsessions chỉ dde-x11.desktop.
- Đã tạo đĩa trống mới `D:\TrueEdu-ISO\installer-test-ce10.qcow2` 32GiB, boot QEMU thủ công ISO cuối (job `pwsh-9c621124809346f0`, PID qemu mới), `menu.py` gửi Down Down Enter lúc frame menu đầu; đã giao lại SubAgent `installer-driver` điều khiển form và theo dõi. Tại thời điểm ghi: phiên installer đang boot, **chưa có kết quả cài đặt cuối**.
- Workflow local đã thêm retry upload từng asset (chưa push do thiếu scope workflow). Sau khi experiment xong cần commit nốt WORK_LOG/WORK_SUMMARY/AGENT_HANDOVER cập nhật trạng thái cuối; phần workflow vẫn chờ user cấp quyền.

## Giữa việc — thử cài cuối trên ISO `ce10cae` đã vượt rsync/unmount sang stage kernel (00:30–00:45)

- SubAgent `installer-driver` (lượt 2) báo GUI cuối xuất hiện trước00:28:29, điền lại đúng `trueos lab`/`minhanh`/`trueoslab2026` (2 ô mật khẩu đều13 glyph ẩn), `ERASE /dev/vda` lần này OCR upscaled đọc sạch, hai checkbox pixel-confirmed checked; bấm nút cài tại(740,588) lúc~00:30:38. 2 giây sau trạng thái phân vùng `/dev/vda (32.0 GB)`, qcow2→512KiB.
- 00:39:11 đang copy, qcow2 8.53GiB, CPU QEMU tăng bình thường. 00:41:03 qcow2 9.12GiB vẫn “Đang sao chép hệ thống TrueOS offline…”.
- **00:45:56: qcow2 12.3GiB, OCR trạng thái `Đang tạo kernel/initramfs native...`, QEMU CPU~1818s, driver log cũng ghi nhận.** Nghĩa là bản vá ce10cae đã thực sự hoàn tất rsync, unmount nguồn không còn TypeError/Errno30, target unmounted/mounted EFI và đã vào `stage=kernel` gọi update-initramfs đúng release. Đây là bước tiến vượt blocker thực tế của bản29a19ff; kết quả cuối (initramfs/accounts/GRUB/reboot) CHƯA biết, đang chờ.

## Giữa việc — ISO `ce10cae` qua rsync + kernel/initramfs nhưng lỗi mới ở accounts: `chroot_run(..., check=False)` (00:47–00:52)

- SubAgent `installer-driver` xác nhận: status copy00:31:35→00:44:34 (qcow2 1.38→11.8GiB); 00:45:30 status `Dang tao kernel/initramfs native...`, qcow2 12.2→12.5GiB lúc00:46:27; **00:47:37 chuyển lỗi ổn định qua00:49:41**: raw OCR `Gi dät thåt bai: chroot_run() got an unexpected keyword argument Check'`, upscaled x4/x3 đọc `Cài đặt thất bại: chroot_run() got an unexpected keyword argument 'check'` (ASCII chính xác phần `chroot_run() got an unexpected keyword argument 'check'`). qcow2 cuối 13.02GiB (13 GiB allocated), last write00:47:04, virtual32GiB, corrupt:false. QEMU PID20076 vẫn chạy/Responding, CPU còn tăng chậm dù đĩa ngừng ghi (có thể guest idle/DDE, không phải thành công). Ảnh/OCR `D:\TrueEdu-ISO\acceptance-2026-12-17-evening\final-installer-*` (đã archive), bản gốc temp `driver-final`.
- Thành tựu xác nhận từ lần chạy thật này: ce10cae đã **thực sự vượt lỗi Errno30**, hoàn tất copy, unmount nguồn/target, vào stage kernel và **update-initramfs cho6.6.84 đã chạy xong** (vì lỗi xuất hiện khi tới vòng `userdel` ở stage accounts ngay sau đó). Các bản vá kernel/initramfs/GRUB chưa được kiểm chứng trọn vẹn tới grub.cfg/reboot.
- **Nguyên nhân lỗi mới:** `chroot_run(root, argv, *, timeout=120, input_text=None)` không khai báo `check`, nhưng install_target gọi `chroot_run(root, ["userdel","-r",old], timeout=60, check=False)` trong vòng dọn tài khoản (và `chroot_run(root, ["passwd","-l","root"], timeout=30, check=False)` ngay sau). TypeError bắn trước khi vào hàm, nên không chạy userdel/passwd; đã rsync/initramfs xog rồi mới fail. Mock `fake_chroot(**kwargs)` trước đây che lỗi này.
- **Bản vá:** thêm `check: bool = True` vào chữ ký `chroot_run`, truyền `check=check` xuống `run_command(...)` (khi False trả stdout mà không raise; các lệnh không quan trọng như userdel tài khoản vắng/passwd lock được phép lỗi mềm). Rà toàn bộ helper: `run_command`/`run_checked`/`chroot_run`/`write_text` không còn lời gọi keyword không hợp lệ.
- **Test mới:** `HelperCallSignatureTests` trong `test_helper.py`: (1) parse AST helper, với mọi Call tới hàm nội bộ kiểm tra từng keyword phải được khai báo (trừ hàm có **kwargs/*args) — bắt cả họ lỗi unexpected keyword; kiểm tra >20 call site. (2) inspect signature `chroot_run` có `check` mặc định True. `fake_chroot` ở hai test đổi sang chữ ký thật `(root,argv,*,timeout=120,input_text=None,check=True)`. **15/15 unittest OK**, py_compile OK. Cần commit/push + rebuild do ISO ce10cae chứa helper cũ.
- `docs-steward` đã cập nhật WORK_SUMMARY + viết lại AGENT_HANDOVER_PROMPT thành bản mới tới trạng thái ISO ce10cae đang chờ kết quả cài; sẽ cần cập nhật tiếp thất bại accounts + bản vá chữ ký này.

## Cuối việc (mốc 3) — ISO `000ee85` build/publish thành công, verify và cài vào vị trí chuẩn (2026-12-18 ~01:16)

- Commit `000ee8514e8af79a18bda996fe4aadaddc107a57`; workflow `50119114764` **success** attempt1 lúc 2026-12-17T18:09:02Z. Log: toolchain bundled, SquashFS 4,752,949.54 KB, hash **`14fcf02b65f6f0dcee996b3cc8b32033f49a53f8a671431f1d9075ab04efe3ad`**.
- Release `v1.0.0-trueos` updated18:08:58Z đầy đủ digest: part.00 `4beb905a…046c`, part.01 `09995dbe…7cd8`, part.02 `dd91b3c8…cc3f`, part.03 `a0951333…67a4`, sha256 `0060cbaf…125d`.
- Tải lần đầu bị reset kết nối (part.02 mới49KB); đã xóa dở và retry thành công vào `D:\TrueEdu-ISO\run-50119114764`. Tự tính từng part đều **MATCH** digest GitHub; ghép size5,779,243,008 bytes; full hash tự tính đúng `14fcf02b…efe3ad`, khớp release checksum+CI.
- Đã giữ bản ce10cae thành `D:\TrueEdu-ISO\TrueOS-v1.0-amd64-ce10cae.iso` (hash21f3a7c1…); cài `000ee85` vào `D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso`, hash lại trên file chuẩn đúng `14fcf02b…efe3ad`; cập nhật `TrueOS-v1.0-amd64.sha256`. Backup còn: 29a19ff, ce10cae, 6d57502, a4fc1eae, bdf565f, legacy13ac101. `.iso.sha256` vẫn cũ do ACL.
- Kiểm tra SquashFS cuối: helper SHA-256 `989ee6d2519364b29a7018dfbda4f131706d7fcfb694e5b36b325b7101de16fd` **trùng repo**; có `chroot_run(root, argv, *, timeout=120, input_text=None, check: bool=True)` và các bản vá trước.
- Đã tạo `D:\TrueEdu-ISO\installer-test-000ee85.qcow2` trống32GiB, boot QEMU cuối (job `pwsh-446bda3e48f6404d`), `menu.py` chọn Install TrueOS lúc01:16; giao lại `installer-driver` lần3, scratch `driver-final2`, archive `D:\TrueEdu-ISO\acceptance-2026-12-18-final\`. Chưa có kết quả cài đặt cuối tại thời điểm ghi.

## Cuối việc (mốc 4) — CÀI ĐẶT THẬT TRÊN ISO `000ee85` THÀNH CÔNG (01:40:23 ngày 2026-12-18)

- SubAgent `installer-driver` (lượt3) xác nhận ISO hash `14fcf02b…efe3ad`, QEMU PID16996, đĩa `installer-test-000ee85.qcow2` trống32GiB. GUI xuất hiện01:18:55 ở1024×768 (cửa sổ900×650 hiện đầy đủ, footer button x741-924 y638-683); nhập `trueos lab`, `minhanh`, mật khẩu13 glyph ẩn, `ERASE /dev/vda` OCR sạch, checkbox checked; bấm nút tâm(832,660) lúc~01:22:17.
- Các mốc thật OCR từ driver:
  - 01:22:19 phân vùng `/dev/vda (32.0 GB)` qcow2→512KiB; copy từ01:22:55 (886MiB) →01:37:13 12.1GiB, trạng thái “Đang sao chép hệ thống TrueOS offline…”.
  - **01:37:45** “Đang tạo kernel/initramfs native…” qcow2 12.3GiB — vượt Errno30; 01:38:40 vẫn kernel, qcow2 12.7GiB.
  - **01:39:13** “Đang cài bootloader UEFI/BIOS…” qcow2 13GiB — đã vượt kernel/initramfs VÀ accounts (qua điểm lỗi chroot_run của ce10cae).
  - **01:40:23** OCR: `Cài đặt hoàn tất. Bạn có thể khởi động lại máy.` — THÀNH CÔNG, không còn lỗi; QEMU PID16996 Responding, CPU~2147.6s, qcow2 allocated13GiB/file13GiB. Ảnh `driver-final2\39-monitor.png`, bằng chứng archive `D:\TrueEdu-ISO\acceptance-2026-12-18-final\installer-*`.
- Như vậy backend đã thực sự hoàn tất toàn bộ: partition→mkfs→rsync→unmount nguồn→kernel/initramfs6.6.84→accounts→grub EFI/BIOS+mkconfig→cleanup→complete. **Chưa chứng nhận reboot vào hệ thống đã cài**: lead đã dừng QEMU installer để khởi động riêng qcow2 không kèm ISO và kiểm tra `uname -r`, autologin/minhanh, desktop, cấu hình GRUB/accounts.
- SubAgent `installer-driver` đã archive xong **100 file `installer-*`** vào `D:\TrueEdu-ISO\acceptance-2026-12-18-final\` (47 PNG + 52 OCR/txt + `installer-acceptance-notes.md`), gồm ảnh success toàn màn hình1024×768 `installer-40-success.png`, footer upscaled, monitor log, qcow info lúc success (allocated13GiB, host file13,352.88MiB, last write01:39:21, corrupt:false) và lúc VM boot lại ổ cài (host file13,383.19MiB lúc01:45:03). Driver không gửi input nào sau success.
- **Boot lại ổ đã cài (chỉ qcow2, không gắn ISO)**: QEMU PID20116 start~01:41:32. Ảnh `reboot-01-grub.png` lúc01:41:36 OCR: `GNU GRUB phiên bản 2.06-13+deb12u2`, mục `*TrueOS GNU/Linux` được chọn mặc định, kế tiếp `Advanced options for TrueOS GNU/Linux`; không có kernel stock6.12 ở menu chính (quarantine + GRUB defaults hoạt động). Lưu ý giao diện GRUB mặc định tiếng Việt đơn giản, chưa có theme TrueOS thương hiệu (cosmetic).
- 01:43:11 ảnh1887B đen, QEMU CPU249s →01:45:43 ảnh299KB, CPU832s →01:47:08 ảnh346KB800×600, OCR thấy panel `01:47 18/12/2026`, avgRGB(121,168,234) nền sáng; chưa đọc được nhãn desktop nên chưa kết luận autologin/minhanh hay greeter. Đã giao `installer-driver` giai đoạn reboot acceptance: đọc màn hình, mở terminal kiểm tra whoami/hostname/uname -r/id/sudo, boot files, LightDM config/accounts/grub.cfg; kết quả chờ.

## Cuối việc (mốc 5 — NGHIỆM THU REBOOT THÀNH CÔNG trên hệ thống đã cài, ~01:52 ngày 2026-12-18)

- QEMU PID20116 boot riêng ổ `installer-test-000ee85.qcow2` (không gắn ISO): GRUB lên menu mặc định TrueOS GNU/Linux; hệ thống boot vào desktop/terminal thật. SubAgent `installer-driver` mở cửa sổ terminal trên hệ thống ĐÃ CÀI (không phải live ISO) và lưu ảnh+OCR trong `D:\TrueEdu-ISO\acceptance-2026-12-18-final\reboot-*.png/.ocr.txt`; lead cũng đọc trực tiếp ảnh `reboot-13-sudo-n-id.png`.
- **Bằng chứng OCR xác nhận:**
  - Prompt terminal: `minhanh@trueos:` — đã tự động đăng nhập đúng tài khoản đích `minhanh` trên hostname `trueos`, không dừng greeter, không phải `trueos-live`.
  - `whoami` → `minhanh`; `hostname` → `trueos`.
  - `uname -r` → `6.6.84-amd64-desktop-hwe` (OCR có khoảng trắng do font nhưng chuỗi release đúng). Đây là nhân6.6.84 HWE thật đã cài/initrd/grub chọn mặc định, không phải stock6.12.
  - `id` → `uid=... (minhanh) gid=... (minhanh) nhóm=... (minhanh),27(sudo),29(audio),44(video),46(plugdev),108(netdev)...`; UID hiển thị bị OCR thành ký tự ø ở ảnh thường nhưng tên UID/GID là minhanh, thuộc sudo đúng tùy chọn admin.
  - `sudo -n id` → `sudo: bắt buộc phải có mật khẩu` — không còn NOPASSWD, tài khoản đích được đặt mật khẩu đã nhập.
  - Lệnh liệt kê `/boot/...` bằng wildcard của driver bị terminal/OCR hiển thị lỗi truy cập quyền (`Không đủ quyền truy cập`), không dùng làm bằng chứng file; bằng chứng nhân đang chạy là `uname -r` và GRUB screenshot.
- Kết luận nghiệm thu kỹ thuật: **ISO cuối commit `000ee85`, hash14fcf02b…efe3ad, cài đặt đĩa thật trên QEMU/TCG thành công và reboot riêng vào hệ thống cài đặt thành công** với autologin minhanh, hostname trueos, kernel6.6.84-amd64-desktop-hwe, quyền sudo cần mật khẩu. Các app rộng khác/Store/VS Code/browser trên hệ thống cài chưa retest trong phiên này; giao diện chi tiết chờ báo cáo cuối driver.
- Bằng chứng bổ sung driver lưu (các file hợp lệ `reboot-15..18`, `reboot-20`): `cat /etc/lightdm/lightdm.conf.d/99-trueos-installed.conf` OCR → `[Seat:*] user-session=dde-x11 autologin-guest=false autologin-user=minhanh autologin-user-timeout=0 autologin-session=dde-x11` (chữ x11 bị OCR thành xll, timeout 0 thành ø). `grep minhanh /etc/passwd` → `minhanh:x:1000:1000:trueos lab:/home/minhanh:/bin/bash`. `grep trueos-live /etc/passwd` không có dòng output rồi trả prompt (tài khoản live đã bị xóa khỏi target). `ls -ld /boot` → `drwx------ root root`, nên các lệnh `ls /boot/...` bằng user thường báo không đủ quyền truy cập — bình thường, không phải lỗi cài đặt; menu GRUB và uname đã chứng minh kernel/initrd. Driver xác nhận cuối: `id` thực tế UID/GID1000(minhanh), groups `1000,27(sudo),29(audio),30(dip),44(video),46(plugdev),108(netdev)` (dòng trước bị wrap mất dip); terminal nền tối(37,37,37) sau khi desktop sáng lên; không có greeter. Driver phát hiện giới hạn harness `vnc.py type` với ký tự shift (`|`→`\`, `$?`→`4/`, `*`→`8`): các probe `echo $?`/`... || echo` không hợp lệ đã bị driver xóa khỏi thư mục bằng chứng (reboot-19/21/22); evidence hợp lệ reboot-20 grep trực tiếp. Không có gì nguy hiểm cần sửa ngay; tùy chọn muốn xem `/boot/grub/grub.cfg` trên hệ thống cài cần chạy bằng sudo có mật khẩu, chưa làm.


## Phiên 2026-12-19 — Bản vá audit (HOÀN THÀNH Ở MỨC SỬA MÃ, CHƯA REBUILD ISO / CHƯA RETEST VM)

- Không commit/push; `.github/workflows/...` vẫn modified sẵn như trước.
- `edu-store-web/server.py`: install chỉ ghi `installed` khi cài THẬT (APT có `--allow-live-apt` + `posix` + `apt-get` + verify `dpkg-query`); mọi trường hợp còn lại trả `simulated: true` và KHÔNG ghi state; APT verify bằng `dpkg-query -W -f=${Status}` chứa `install ok installed`; focus endpoints validate phút (1..=480, nguyên) và subject/target; endpoint focus/runner/ide-run trả `error` khi thoát khác 0. Self-test cục bộ PASS (parse_focus_minutes 11/11, is_fixture_exe 3/3, install_app dry-run wine+apt đều simulated=True). KHÔNG đổi hành vi khi máy user thật có apt + allow_live_apt.
- `edu-store-web/public/store.js`: search bỏ dấu tiếng Việt (foldVi); cài xong hiển thị MÔ PHỎNG/ĐÃ CÀI THẬT rõ ràng; drawer tự refresh; bulk install đếm ok/simulated/error; script phòng máy sinh ra trung thực (không `--dry-run`, kiểm fixture 128B, báo `wc -c`, yêu cầu root); subtitle view installed trung thực.
- Preview desktop: sửa bug `%` (pct postfix), `tan` gần ±kπ, lỗi IDE từ stderr/`error`, tự ẩn iframe khi Python, poll focus status 1s (badge), parse phút nghiêm ngặt, `#calc`/`#calculator` + `hashchange` qua `openWindowForHash()`, nhãn 36 nguyên tố. `node --check` OK; `foldVi` test 8/8.
- `iso-builder/assets/trueos-browser.py`: `normalize_url()` (đường dẫn cục bộ→file://, có scheme giữ nguyên, bare host→http); popup `window.open` qua tín hiệu `create` (mở cửa sổ thật); `bash -n` + cú pháp Python OK (chưa chạy GTK thật).
- `iso-builder/build_deepin_iso.sh`: fallback calculator `desktop#calc`; `bash -n` OK.
- focus-guard Rust: `--minutes` 1..=480 (lỗi→exit 2); mọi JSON có `enforcement: simulate`; thêm `ended`; `focus_policy.toml` + README ghi rõ KHÔNG chặn thật. **Đã cài toolchain (`stable-x86_64-pc-windows-gnu` + mingw-w64) và `cargo test -p focus-guard` PASS: 10 unit + 1 integration, exit 0.** Compile phát hiện **14 struct literal thiếu field `enforcement`** (FocusEvent ×5, CheckResult ×7, SessionState test ×3) — đã bổ sung. Runtime CLI đã kiểm: `--minutes 0/481/1.5/abc/-5` → exit 2; `start --json` có `enforcement:"simulate"`; `status` có `ended` và đếm ngược `44:59`; `check-target facebook.com` → `WOULD_BLOCK (dry-run)`.
- **Verify end-to-end HTTP (2026-12-19):** `python edu-store-web/server.py --check` **PASS (exit 0)** với binary release mới. Test trực tiếp qua HTTP: `minutes` 0/600/1.9 → **400** kèm thông điệp tiếng Việt; `subject` rỗng → **400** (đã sửa lỗi cũ âm thầm đổi thành "Toán 12"); `target` rỗng → **400**; start/stop → 200 có `enforcement:"simulate"` + `ended`; `/api/install` → `simulated:true`, `installed:{}`. **Lưu ý:** đã `cargo build --release -p focus-guard` vì `find_rust_binary` ưu tiên `target/release` (trong repo có bản cũ 8/12) — chỉ ảnh hưởng server chạy cục bộ; ISO tự compile trong container Debian 12 nên không bị ảnh hưởng.
- **Verify UI thật bằng Chromium headless (Puppeteer), 2026-12-19:** `test-preview-store.js` **30/30 PASS**, `test-focus-polling.js` **7/7 PASS**. Đã kiểm: `parseFocusMinutes` (7 ca), `evalCalcExpr` `5%+1=1.05` + `200%=2`, `tan(90/270/-90)` báo lỗi + `tan(45)` hiển thị `1`, hash `#calc/#focus/#ide` mở đúng cửa sổ, badge "Focus (mô phỏng)" + dòng "CHẾ ĐỘ MÔ PHỎNG", `foldVi` + tìm `toan` == `toán`, IDE hiện `SyntaxError` và ẩn/hiện khung HTML đúng, badge focus tự hiện + đếm ngược + tự ẩn. Script lưu tại `D:\TrueEdu-ISO\acceptance-2026-12-18-retest\uitest\`.
- Chi tiết: `D:\TrueEdu-ISO\acceptance-2026-12-18-retest\FIX-2026-12-19.md`.
- CHƯA làm: rebuild ISO, retest VM (cài thật/APT/Wine/installer), chạy GTK thật cho `trueos-browser.py` (B1/B2 mới ở mức `py_compile`), và quyết định C1 (calculator native vs preview). VM `installer-test-000ee85.qcow2` KHÔNG bị đụng vào. KHÔNG sửa/đổi `.github/workflows`. Yêu cầu user nếu muốn tiếp: rebuild ISO + retest toàn bộ.
- Preview desktop (bổ sung sau): thêm dòng "CHẾ ĐỘ MÔ PHỎNG" ngay trong cửa sổ Focus và tooltip + nhãn "Focus (mô phỏng)" cho badge tray. Chi tiết đầy đủ từng mục audit: `D:\TrueEdu-ISO\acceptance-2026-12-18-retest\FIX-2026-12-19.md`.

## Phiên 2026-12-19 (tối) — Rebuild ISO + retest trên ISO mới

- Commit `b9f30b4` (12 file sửa, KHÔNG gồm `.github/workflows`) và `386b6e7` (sửa mirror builder) đã **push** theo yêu cầu của chủ repo. File workflow vẫn để nguyên modified, không đưa vào commit.
- Build CI lần 1 (`50489490360`) **fail**: mirror `edge.kernel.org` ~30 KB/s → tải 99 MB/5289 MiB trong 57 phút → timeout 60 phút.
- Đã sửa `iso-builder/build_deepin_iso.sh`: default mirror → `mirrors.nju.edu.cn`; `EXPECTED_ISO_BYTES` 5559128064 → 5546303488 (upstream phát hành lại ISO 23.1). Build CI lần 2 (`50495559264`) **success**.
- ISO tải về: 5,779,243,008 B, **SHA-256 MATCH** (`76d6aa72…b6a894`), lưu `D:\TrueEdu-ISO\run-50495559264\`.
- Retest ISO mới (QEMU TCG, không KVM/WHPX): boot live **PASS**; trong ISO có `focus-guard` mới (680,072 B, `enforcement:"simulate"` + `ended`), `store.js` có `foldVi` (3), `server.py` 42,868 B khớp repo, preview 81,403 B đúng chỗ.
- **Installer chạy được nhưng không hoàn tất dưới TCG**: `sock.settimeout(900)` bị vượt (rsync ~11 MB/s) → "Cài đặt thất bại: timed out", đĩa ghi dở 11.2 GiB, không boot. Đây là giới hạn môi trường giả lập, nhưng lộ điểm cần cải thiện: timeout không kèm cảnh báo đĩa đã ghi dở.
- Chi tiết + bằng chứng: `D:\TrueEdu-ISO\acceptance-2026-12-18-retest\NOTES-rebuild-retest-2026-12-19.md` và mục 23 của `FIX-2026-12-19.md`.
- CHƯA làm được: boot hệ thống **đã cài** từ ISO mới; kiểm B1/B2 bằng GTK thật; quyết định C1.

## Phiên 2026-12-20 (rạng sáng) — Vá installer + cài đặt thành công

- Xác định **hai** mốc 900 s cùng giết lần cài chậm: `sock.settimeout(900)` trong UI và `timeout=900` của rsync trong helper.
- Bản vá (commit `4ee6d74`, `a08910c`): timeout theo tiến độ (idle 900 s + trần 3 h), **stream % thật** từ `rsync --info=progress2` (helper đọc `\r`, phát `stage=copy, percent=N` mỗi ~2 s, watchdog 4 h thay cap 900 s), progress bar theo đúng 8 stage của backend, thông báo lỗi trung thực (đĩa ghi dở KHÔNG boot được + hướng dẫn cài lại + log `/tmp/trueos-installer.log`), nút "Thử cài lại".
- Logic tách ra `installer-ui/installer_ui_logic.py` (không import GTK) để test được; builder đóng gói thêm file này.
- Test: **45 unittest PASS** (thêm 20 test UI/logic + 5 test socket + parser/streaming rsync; sửa 2 test cũ mock `run_checked` cho rsync).
- Build CI run **50517308050** success; ISO SHA-256 `fc6e400e…f246`; so byte-for-byte 3 file installer trong squashfs với source → **MATCH**.
- **Cài đặt thành công lần đầu dưới TCG**: 01:02 bấm cài → 01:23 "Cài đặt hoàn tất", đĩa 13 GiB (trước đây luôn chết ở 11.2 GiB với "timed out").
- Boot hệ thống đã cài: autologin `minhanh@trueos`, `trueos-store` **active**, Store render đủ; gõ `toan` → 5 phần mềm (U1 đúng trên bản cài).
- Ghi chú: Store bind loopback trong guest nên hostfwd 8091 không tới (đúng thiết kế). `rsync --info=progress2` cho % dao động → nên thêm `--no-inc-recursive`.
- Chi tiết: `D:\TrueEdu-ISO\acceptance-2026-12-18-retest\NOTES-installed-a08910c.md`, mục 24 của `FIX-2026-12-19.md`, và `GOAL-IDEAS-2026-12-20.md`.

## Phiên 2026-12-20 (sáng) — Installer: heartbeat, chặn ổ nhỏ, % ổn định

- **Heartbeat**: bước dài im lặng (`update-initramfs`, `grub-install`) trước đây không phát event nào. Thêm `ProgressBeacon` trong helper: mỗi 60 s gửi lại stage/message cuối kèm `heartbeat=true`; ghi socket được khoá để không xen kẽ. `serve_socket` cũng thoát êm khi listener đóng (không rò traceback).
- **Chặn ổ quá nhỏ trước khi ghi**: `target_size_error()` từ chối ổ < 20 GiB **trước** lệnh `sgdisk` đầu tiên, kèm thông điệp "chưa có dữ liệu nào bị xóa". Trước đây ổ nhỏ vẫn bị xoá rồi mới fail vì hết chỗ.
- **% không nhảy lùi**: rsync thêm `--no-inc-recursive` (trước đó `--info=progress2` co giãn mẫu số: 88% → 76% → 99% → 93%).
- Test: **56 unittest PASS** (thêm test beacon với đồng hồ giả, test socket thật xác nhận heartbeat tới client, test flow chứng minh không có lệnh phân vùng nào chạy trên ổ 8 GiB).
- Build CI run **50525439907** success (commit `6205be2`); kiểm gói cài đặt trong ISO bằng cách trích squashfs và so byte-for-byte với source.
- Ghi chú harness: `vncctl.py` **không gửi Shift** → không gõ được `_ : *` trong guest; đã ghi lại cách làm việc an toàn (Tab completion, tránh URL) trong `NOTES-vnc-harness-limits.md`. Vì vậy B2 (chuẩn hoá `file://`) **chưa kết luận được qua GUI**; `normalize_url()` đúng theo code inspection.

## Phiên 2026-12-20 (sáng, tiếp) — Chỉ báo "hoàn tất" khi hệ thống boot được

- Thêm **cổng kiểm tra khởi động** `boot_readiness_errors()` trong helper: trước khi trả `ok: True`, kiểm 5 thứ mà GRUB/kernel đọc khi boot — `/etc/os-release`, `/boot/initrd.img-<release>` (khác rỗng), `/boot/grub/grub.cfg` (khác rỗng), mục `TRUEOS_ROOT` trong `/etc/fstab`, và EFI loader dưới `/boot/efi/EFI`. Thiếu bất kỳ thứ nào → **raise** với danh sách thiếu và yêu cầu cài lại, thay vì báo thành công.
- Payload thành công có thêm `verified: [...]`; UI hiện "Đã kiểm tra: …" trong thông báo hoàn tất.
- Test: **62 unittest PASS**; fixture flow test bổ sung os-release + EFI loader (như grub-install thật để lại) và assert 5 mục verified; 6 test mới cho từng artefact thiếu.
- Build CI run **50525439907** trước đó đã xác nhận cơ chế đóng gói; vòng này build từ commit `d93ee04`.

## Phiên 2026-12-20 (sáng, tiếp 2) — Cảnh báo khả dụng + nút khởi động lại

- **Cảnh báo khả dụng** (`usability_warnings`, chỉ advisory, không chặn cài): store unit đã enable, tài khoản có trong `/etc/passwd`, `/home/<user>` tồn tại, và khi chọn autologin thì `lightdm.conf.d/99-trueos-installed.conf` phải trỏ đúng user. Payload trả `warnings=[...]`, UI hiện "Lưu ý: …".
- **Nút "Khởi động lại máy"** sau khi cài xong (thay cho "Đã cài xong" bị disable): chạy `systemctl reboot`; nếu polkit từ chối thì đọc mã trả về và hướng dẫn khởi động lại bằng menu, không treo ở "Đang khởi động lại…".
- Test: **67 unittest PASS** (5 test mới cho từng mục khả dụng thiếu + trường hợp tắt autologin); fixture flow test bổ sung store wants symlink, tài khoản và home, assert `warnings == []`.
- Build CI từ commit `7855fdb`.

## Phiên 2026-12-20 (sáng, tiếp 3) — B2 chuẩn hoá `file://` + xác định C1

- **B2**: `normalize_url` trong `iso-builder/assets/trueos-browser.py` giờ coi **mọi đường dẫn tuyệt đối** là yêu cầu file: không tồn tại cũng trả `file:///...` (WebKit báo "file not found") thay vì rơi về `http://opt/...` gây lỗi DNS khó hiểu. URI dựng bằng `urllib.parse.quote` vì trên nền không POSIX `Path("/opt/...").as_uri()` ném ValueError.
- Thêm `iso-builder/tests/test_browser_url.py` (**8 test**): file tuyệt đối/tương đối tồn tại, đường dẫn tuyệt đối thiếu, scheme giữ nguyên, host trần, input rỗng/khoảng trắng, fallback URL. `py_compile` OK.
- **C1 xác định**: builder cài `qalculate-gtk`; `trueos-calculator` chỉ fallback sang preview `#calc` khi thiếu native ⇒ icon "Máy tính" mở native, không còn mâu thuẫn nhãn. Ghi vào `GOAL-IDEAS-2026-12-20.md`.
- Thử B2 qua GUI trong guest: **không thực hiện được** — harness VNC không gửi Shift (không gõ được `_`) và bàn phím trong phiên này bị kẹt sau `alt-f4`/mất focus, `ctrl-alt-t` không mở terminal. Ghi nhận là giới hạn harness, đã bù bằng unit test ở trên.
- Build CI từ commit `ef4a79a`.

## Phiên 2026-12-20 (sáng, tiếp 4) — Sửa harness VNC để kiểm được UI thật

- `tools/vncctl.py` (harness ngoài repo) được **viết lại**: gõ được ký tự cần Shift
  (trước đây `_`→`-`, `:`→`;`, `*`→`8`), thêm lệnh `release` để gỡ modifier kẹt, hỗ trợ
  tổ hợp phím tổng quát, và `type_shifted` luôn nhả Shift trong `finally`.
- Kiểm chứng: gõ 219 ký tự có `"`, `(`, `)`, `_`, `/`, `;` vào TrueCode IDE và chạy
  thành công.
- Kỹ thuật mới: dùng **TrueCode IDE làm "shell"** trong guest (server chạy Python) để
  kiểm file đang cài khi terminal không mở được. Đã dùng để chạy `normalize_url` của
  `/opt/trueos/bin/trueos-browser.py` trên bản cài `d93ee04` (trước bản vá B2):
  kết quả `http://opt/x.html` — **negative control** đúng với lỗi cũ mà bản vá `ef4a79a`
  sửa; bản vá đã có 8 unit test và đã kiểm byte-for-byte trong ISO vòng 5.
- Ghi chú đầy đủ: `D:\TrueEdu-ISO\acceptance-2026-12-18-retest\NOTES-vnc-harness-limits.md`;
  bản `vncctl.py` đã sửa lưu tại `...\acceptance-2026-12-18-retest\tools\vncctl.py`.
- Không đổi mã sản phẩm trong vòng này (không cần build).

## Phiên 2026-12-20 (sáng, tiếp 5) — Browser: giữ scheme không có `//`

- Thử B1 bằng `data:` URL trong guest thì phát hiện lỗi thật: `normalize_url` chỉ nhận dạng
  scheme có `://`, nên `data:text/html,...` (và `mailto:`, `about:`, `javascript:`) bị coi là
  host và đổi thành `http://data:text/html,...` → cửa sổ báo "The URL can't be shown".
- Sửa: nhận dạng `^[a-zA-Z][a-zA-Z0-9+.\-]+:` (tối thiểu 2 ký tự để `C:` của Windows không
  bị hiểu là scheme) và trả nguyên URL; nhánh file cục bộ vẫn được xét trước nên `file://`
  không đổi hành vi.
- Test: `iso-builder/tests/test_browser_url.py` lên **9 test** (thêm data:/mailto:/about:/
  javascript:). `py_compile` OK.
- Ghi chú: giữ nguyên URL không đồng nghĩa WebKit cho chạy script trong `data:` — đó là
  chính sách của WebKit; lỗi đã sửa là ở tầng chuẩn hoá URL.
- Build CI từ commit `615034e`.

## Phiên 2026-12-20 (sáng, tiếp 6) — B1: pin bằng contract test

- Thử quan sát B1 (popup) trên bản cài `d93ee04`: viết trang test bằng TrueCode IDE rồi mở
  `file:///.../p.html`. Kết quả: file ghi vào `/tmp` **riêng của service** (`PrivateTmp=yes`)
  nên trình duyệt không thấy; khi chuyển sang `.runtime` thì chuỗi gõ dài bị hỏng ký tự
  (`-`→`€`, mất `<a`, `=`→`:`) — giới hạn harness, không phải lỗi sản phẩm.
- Bù lại: thêm `iso-builder/tests/test_browser_popup.py` — **6 contract test** pin B1 ở mức mã
  nguồn: setting `javascript-can-open-windows-automatically=True`, `webview.connect("create", on_create)`,
  `on_create` gọi `build_window(...)` và `return popup_webview`, `build_window` giữ cửa sổ
  trong `windows` (chống GC) và chấp nhận `url=None`. Tổng `iso-builder/tests` = **15 test PASS**.
- Ghi nhận hành vi (đúng bảo mật, cần biết khi dùng IDE làm shell): service chỉ ghi được trong
  `/opt/trueos/edu-store-web/.runtime`; `/tmp` là private tmpfs.
- Không đổi mã sản phẩm (test-only) → không cần build.

## Phiên 2026-12-20 (sáng, tiếp 7) — B1: popup mở nhưng TRỐNG

- Thử B1 trên bản cài `d93ee04` bằng cách mở preview (`/desktop#browser`) rồi click link
  `target="_blank"` ("Wikipedia tiếng Việt"): **một cửa sổ mới xuất hiện nhưng trống** —
  thanh địa chỉ rơi về placeholder, không nạp URL. Đây là lỗi thật của B1 (popup mở nhưng
  không có nội dung), không chỉ là "không mở".
- Sửa `on_create` trong `iso-builder/assets/trueos-browser.py`: lấy
  `navigation_action.get_request().get_uri()` và truyền vào `build_window(...)` để nạp URL;
  nếu không có request thì vẫn mở cửa sổ trống (không crash).
- Test: thêm contract test pin hành vi (`get_request()`/`get_uri()`/`build_window(..., uri, ...)`);
  `iso-builder/tests` = **16 test PASS**.
- Ghi chú thêm (đã thử): `.runtime` là 0700 và `/dev/shm` bị cô lập → IDE **không thể** đưa file
  sang phiên desktop; ghi ở `NOTES-vnc-harness-limits.md`.
- Build CI từ commit `acc222a` (cần ISO mới để thấy popup có nội dung).

## Phiên 2026-12-20 (sáng, tiếp 8) — Cài lại để kiểm B1: chặn bởi harness, guard xác nhận đúng

- Thử cài ISO `acc222a` (50550845168) để quan sát popup có nội dung. Trích kernel/initrd,
  tạo đĩa mới, boot installer: form hiện đúng.
- **Lỗi harness do chính tôi gây ra**: bản `vncctl.py` viết lại gõ chữ hoa bằng
  `shift + chữ thường` → guest nhận **chữ thường** (`ERASE` → `erase`) ⇒ installer từ chối.
  Đã sửa: chữ hoa dùng `client.keyPress(ch)` (keysym) như bản cũ; kiểm lại ô xác nhận hiện
  đúng `ERASE /dev/vda`.
- **Bằng chứng tích cực về sản phẩm**: guard xác nhận so khớp chính xác và từ chối đúng,
  kèm thông điệp "Chưa có dữ liệu nào bị ghi lên ổ đĩa…"; qcow2 vẫn **196 KiB** sau nhiều
  lần thử ⇒ thiết kế an toàn hoạt động như thiết kế.
- Vẫn chưa cài xong để kiểm B1 GUI: sau khi sửa chữ hoa, thao tác form/nút trong harness
  không ổn định (giá trị gửi đi vẫn bị coi là sai dù hiển thị đúng). Dừng, ghi nhận.
- Bài học + chi tiết: mục 5–7 của `NOTES-vnc-harness-limits.md`.
- Không đổi mã sản phẩm trong vòng này.

## Phiên 2026-12-20 (sáng, tiếp 9) — Cài lại thành công với bản mới nhất

- ISO `50550845168` (commit `acc222a`): cài trên đĩa mới → **"Cài đặt hoàn tất … Đã kiểm tra: os-release, initramfs, grub.cfg, fstab, efi-loader"**, **không có cảnh báo khả dụng** nào; qcow2 cuối 13.1 GiB.
- Kỹ thuật điền form đáng tin: **không click**, dùng `Tab` lần lượt qua các trường (bỏ qua 2 checkbox) rồi `Tab` tới nút cài + `Enter` — chạy đúng ngay lần đầu. Ghi vào `NOTES-vnc-harness-limits.md`.
- Boot bản cài: desktop + TrueOS Browser tự mở.
- B1 vẫn chưa quan sát lại: sau khi boot, màn hình về desktop trống và WebKit trên TCG quá chậm để mở preview trong thời gian một vòng. B1 đã có fix + 7 contract test + kiểm trong ISO.
- Đĩa `D:\TrueEdu-ISO\installer-test-acc222a.qcow2` (13.1 GiB) dùng lại được cho lần kiểm B1 sau, không cần cài lại.
- Chi tiết: mục 31 của `FIX-2026-12-19.md`.

## Phiên 2026-12-20 (sáng, tiếp 10) — B1 XÁC NHẬN bằng runtime

- Boot lại đĩa `installer-test-acc222a.qcow2` (ISO `50550845168`, commit `acc222a`), mở preview
  `http://127.0.0.1:8090/desktop#browser`, click link `target="_blank"` "Wikipedia tiếng Việt".
- Kết quả: **cửa sổ mới mở với `https://vi.wikipedia.org`** ("Đang tải…"), sau 25 s hiện
  **trang Wikipedia thật** (WIKIPEDIA, "Bách khoa toàn thư mở", tab Trang Chính/Thảo luận).
  ⇒ B1 đạt cả 3 yêu cầu: popup mở, URL được nạp (đúng bản vá `acc222a`), nội dung thật render.
- Ảnh: `r12-05.png` (popup + URL), `r12-06.png` (trang Wikipedia).
- Trạng thái audit: mọi mục đều có bằng chứng runtime/test/quyết định; **U2** (nhãn "36 nguyên tố")
  vẫn chỉ ở mức `node --check`.
- Chi tiết: mục 32 của `FIX-2026-12-19.md`.

## Phiên 2026-12-20 (sáng, tiếp 11) — U2 xác nhận + dấu hoàn tất

- **U2 xác nhận runtime**: mở `/desktop#chem` trên bản cài `acc222a` → tab "Bảng tuần hoàn" hiện
  đúng nhãn **"36 nguyên tố đầu (H → Kr)"** (`r13-06.png`). ⇒ **toàn bộ audit đã có bằng chứng.**
- Rà `disk_rows()`: đã loại đúng live medium (rm/ro, loop/sr/zram/ram, root source, mountpoints
  `/run/live`, `/cdrom`, `/media`, `/mnt`) — không có lỗ hổng chọn nhầm USB.
- **Cải tiến**: helper ghi `/etc/trueos-install-complete` (device/release/user/UTC) **sau** cổng
  khởi động; xoá dấu cũ ngay sau khi mount root ⇒ cài lại thất bại không thể trông như đã xong.
- Test: thêm assert marker trong flow test; **67 test PASS**; `bash -n` OK.
- Commit `4ea3378`; lần này không tải lại 6 GB (chỉ sửa 1 file đã đóng gói bằng dòng không đổi).
- Chi tiết: mục 33 của `FIX-2026-12-19.md`.

## Phiên 2026-12-20 (sáng, tiếp 12) — Redesign toàn bộ giao diện app

Áp dụng skill `design-taste-frontend` (hướng "directory — index beside a record"):

- `edu-store-web/public/styles/tokens.css`: thêm **thang chữ** (11/12/13/14/16/20/26/32), thang khoảng
  (4…48), `--ring` focus, `--dur/--ease`, và sửa `--ink-faint` để đạt AA
  (#8a919e trên #202226; #667085 trên trắng).
- `edu-store-web/public/styles/store.css`: thêm lớp thiết kế — nav có trạng thái
  `aria-current` rõ (nền nhạt + gạch nhấn + chữ đậm), ô tìm kiếm có focus ring, chip chọn
  theo `aria-pressed`, hero gọn (26px, bỏ eyebrow in hoa), card 1px viền + hover nhẹ,
  badge/nhãn về thang nhỏ, drawer rộng 460px, cart bar phẳng, `:focus-visible` cho mọi
  điều khiển, tôn trọng `prefers-reduced-motion`. Thêm "specificity pass" để thang chữ
  thắng các rule gốc (`.app-card .app-title`, `.sidebar .nav-btn`, …).
- `desktop-winlike/.../eduos_desktop_preview.html`: thêm block style thứ hai tinh chỉnh
  cửa sổ (38px titlebar, 14px radius), nút/ô nhập (38px, focus ring), status box, IDE,
  calculator (phím 42px, kết quả 30px), dock/phím tắt, and `.el` 13px; luôn có
  `prefers-reduced-motion`. Trang khởi động trong preview (BROWSER_START) bỏ gradient,
  đồng bộ cỡ chữ 13px và màu phẳng.
- `installer-ui/trueos-installer.css`: theme GTK3 cùng hệ màu (nền #17181b, bề mặt #202226,
  viền #2d3038, nhấn #2ca7f8), entry/combobox/button 38px radius 9, focus ring, progressbar
  bo tròn, warning amber có viền.

Kiểm chứng (Chromium headless, 1400×900 và 390×844):
- **Không tràn ngang** (overflowX = 0 ở cả 4 trạng thái Store và desktop), **không lỗi JS**.
- Store chỉ còn 5 cỡ chữ trên thang: 11 (badge/count), 12, 13, 14, 16, 26 — hết 12.5/15.
- Ảnh: `D:\TrueEdu-ISO\acceptance-2026-12-18-retest\redesign\` (store-dark, store-light,
  store-narrow, store-record, desktop).
- `node --check` JS preview OK; 67 unittest PASS; CSS cân bằng ngoặc.

## Phiên 2026-12-20 (sáng, tiếp 13) — QA tương phản: sửa 10 lỗi AA

Audit tương phản (Chromium headless, nền composite alpha, 11 probe Store + 10 probe desktop,
cả dark và light) tìm ra lỗi thật mà vòng thiết kế đầu bỏ sót:

| Lỗi | Đo được | Sửa |
|---|---|---|
| Trắng trên accent light | 3.76:1 | accent light → `#0060c9` (5.4:1) |
| Chữ accent trên accent-soft (light) | ~3.3:1 | cùng thay accent + `--accent-soft` mới |
| `.badge-success` light | 3.02:1 | `--ok` → `#0f7a41` |
| Chữ phụ thanh giỏ (nền tối ở cả 2 theme) | 2.64:1 | thêm token `--tray-soft: #b9c1cd` |
| `.btn.primary` desktop dark (trắng/nền #2ca7f8) | 2.2:1 | token `--on-accent` = `#04121f` (dark) / `#fff` (light) |
| `.chip`/`.calc-expr`/`.el .nm` desktop light | 3.24 / 4.35 / 4.39 | `--muted` light → `#57606d`, accent light đậm hơn |
| `.dock-item` | màu chữ mặc định đen | `#dock .dock-item { color: var(--ink) }` |

Kết quả: **44/44 probe đạt AA** (≥4.5:1 cho chữ thường, ≥3:1 cho chữ lớn) trên Store
dark/light và Desktop dark/light; vẫn **0 tràn ngang**, **0 lỗi JS**. Ảnh chụp làm mới trong
`redesign\`. Commit `b0e1b35`.

## Phiên 2026-12-20 (sáng, tiếp 14) — Kích thước điểm chạm + focus nhìn thấy

Đo mọi phần tử tương tác ở 3 khung nhìn (54 điều khiển ở Store, 14 ở desktop) và kiểm
tra việc focus có đổi thứ gì nhìn thấy được không:

| Bề mặt | Trước | Sau |
|---|---|---|
| Store 1400 | 0 điểm chạm nhỏ | 0 |
| Store 390 | **50/54** điều khiển < 40×40 (nav cao 34px) | **0** — nav/chip/nút ≥ 40px, cách nhau 4px |
| Desktop | nút cửa sổ là **13×13** | **28×28** (chấm 13px vẽ bằng `::before`, màu qua `--dot`) |
| Focus | — | 10 loại điều khiển Store + 3 loại desktop đều có chỉ báo nhìn thấy |

Chi tiết: nút điều khiển cửa sổ giữ nguyên hình thức chấm macOS nhưng vùng bấm 28px
(`position: relative` + `::before`), `background: transparent` cho `.win-btns .win-btn`;
mobile thêm media query `max-width: 720px` nâng nav/chip/btn/icon lên 40px.
Contrast vẫn 44/44 AA sau thay đổi. Commit `3124e27`.

## Phiên 2026-12-20 (sáng, tiếp 15) — Test hồi quy UI + #7 cảnh báo ổ chưa cài xong

- **Test hồi quy UI** (`iso-builder/tests/test_ui_contract.py`, 13 test): pin thang chữ trong
  `tokens.css`, các selector "specificity pass" (`.app-card .app-title`, `.sidebar .nav-btn`,
  `#cartbar .cart-info span`), `:focus-visible` cho `.btn/.chip/.nav-btn/.app-card`, block
  mobile 40px, nút cửa sổ 28×28 + `::before`, `--on-accent` cho cả 2 theme, màu dock,
  `prefers-reduced-motion`, hệ màu installer. Tổng `iso-builder/tests` = **38 test**.
- **#7** (`4a73cd4`): builder sinh `/usr/local/bin/trueos-install-check` + unit oneshot
  `trueos-install-check.service` (ConditionPathExists=!/etc/trueos-install-complete,
  Before=display-manager). Thiếu marker trên máy đã cài → in 2 dòng cảnh báo ra console, ghi
  journal tag `trueos-install`, tạo `/var/lib/trueos/install-incomplete`; **bỏ qua trên live
  media** (`/run/live`). 7 test (gồm `sh -n` script nhúng và `bash -n` builder, có resolve
  Git bash trên Windows để không bị skip).

## Phiên 2026-12-20 (sáng, tiếp 16) — #10 cài lại giữ /home

- UI: mục "3. Tùy chọn" có 2 lựa chọn — *Xoá toàn bộ ổ đĩa và cài mới* (mặc định) và
  *Giữ dữ liệu: chỉ cài lại hệ thống, giữ nguyên /home*. Nhãn mục 4, placeholder và nút cài
  đổi theo lựa chọn (xác nhận `REINSTALL /dev/...` thay vì `ERASE /dev/...`), ô xác nhận tự xoá.
- Helper: `keep_data` trong request; nhánh giữ dữ liệu **không** `sgdisk`, **không** `mkfs.ext4`;
  chỉ tạo lại ESP; rsync thêm `--exclude=/home/` (rsync không xoá đường dẫn bị loại trừ nên
  `/home` sống sót trong khi mọi thư mục hệ thống được thay bằng ảnh).
- Hàm thuần để test: `copy_excludes(keep_data)`, `keep_data_problem(root)` (từ chối khi
  không phải TrueOS hoặc không có /home). Xác nhận phụ thuộc chế độ.
- Test: **71 test PASS**, gồm một test luồng đầy đủ (mock) khẳng định không `sgdisk`,
  không `mkfs.ext4`, có `mkfs.vfat`, rsync có `--exclude=/home/`, marker vẫn được ghi và
  file trong `/home` còn nguyên.
- **Chưa kiểm trên máy thật** — cần một lần cài + cài lại thật (dự kiến ~70 phút).

## Phiên 2026-12-20 (sáng, tiếp 17) — Chỉ đạo thiết kế từ model ngoài + #10 thử thật THẤT BẠI

### Thiết kế (theo chỉ đạo của model `gpt-6.1-sol` qua endpoint người dùng cung cấp)
- Nhận xét chính: nhiều vùng cùng tranh sự chú ý, badge/pill mang "gu AI chung chung".
- Đã áp dụng P0: **ba mức bán kính** (8 điều khiển / 12 panel), **badge thành dòng chữ 12px**
  (bỏ pill), **chip/nút bỏ 999px**, **bộ chọn nhanh thành thanh công cụ phẳng**, **drawer 460→360px**,
  **nút điều khiển cửa sổ trung tính (– □ ×) đặt bên phải** thay chấm màu macOS, cửa sổ đang dùng
  có viền accent qua `:focus-within`.
- Audit lại: **44/44 AA**, 0 điểm chạm nhỏ, 0 focus thiếu. Commit `869240b`.

### #10 — thử trên máy thật: THẤT BẠI
- Cài #1 (ISO 50564840309) thành công, gate PASS. Tạo `~/Documents/baitap.odt` bằng LibreOffice.
- Cài lại chế độ **Giữ dữ liệu** (ISO 50567661603): UI đổi đúng (`REINSTALL /dev/vda`,
  nút "Cài lại, giữ dữ liệu"), bắt đầu chạy, **đĩa không tăng dung lượng** (đúng: không định dạng lại).
- **Sau ~9 phút: thất bại ở bước rsync.** Thông báo chỉ in argv, không có stderr ⇒ không biết nguyên nhân.
- Hệ quả: root bị ghi dở, máy **không boot được** (SeaBIOS) — đúng bản chất "reinstall chưa xong".
- Đã sửa hai lỗi thông báo (commit `82fa9ee`, 75 test): (1) lỗi rsync giờ kèm 3 dòng stderr cuối;
  (2) `failure_message(keep_data=...)` không còn nói "ổ đĩa đã bị xóa" khi thực ra chỉ cài lại.
- Việc còn lại: build `50575890808` → cài lại để **đọc stderr thật** rồi sửa nguyên nhân.

## Phiên 2026-12-20 (trưa, tiếp 18) — Tìm ra nguyên nhân #10 bằng thực nghiệm

- Thêm phòng thủ: `e2fsck -p` trước khi mount ổ cũ + `mount_is_read_only()` (một lần tắt máy
  giữa chừng làm ext4 dirty → mount read-only → ghi thất bại). 3 test.
- Sửa lỗi test trên Windows: `str(Path("/mnt/x"))` là `\mnt\x` → dùng `PurePosixPath`.
- **Thử lại trên máy thật** với ISO có báo lỗi stderr (cài #1 mới + tạo `baitap.txt` trong
  `/home/minhanh` bằng terminal), chọn *Giữ dữ liệu* + `REINSTALL /dev/vda`:
  - Lần này giao diện **nói rõ nguyên nhân**: ``rsync mã 23: cannot delete non-empty
    directory: var/lib/deepin/developer-mode``.
  - Và thông báo mới đúng: "Ổ đĩa đã KHÔNG bị định dạng lại và /home vẫn còn nguyên…".
  - Đồng thời xác nhận **fix cửa sổ** hoạt động: ở 800×600 nút "Cài lại, giữ dữ liệu" đã hiện.
- **Sửa**: thêm `--force` cho rsync ở chế độ giữ dữ liệu (`keep_data_flags()`), vì `--delete`
  không xoá được thư mục còn phần tử nó không xử lý. **80 test PASS**. Commit `b9285d5`.
- Chưa kiểm lại end-to-end (cần build + cài lại ~1 giờ).

## Phiên 2026-12-20 (chiều, tiếp 19) — #10: `--force` KHÔNG đủ, thử lần 3 vẫn lỗi

- Cài #1 mới, tạo `baitap.txt` trong `/home/minhanh` bằng terminal.
- Cài lại giữ dữ liệu với ISO có `--force`: **vẫn lỗi y hệt**
  ``cannot delete non-empty directory: var/lib/deepin/developer-mode``.
  ⇒ `--force` không giải quyết: bản thân thư mục **không xoá được** (có mount con
  hoặc entry mang cờ immutable).
- Thử soi trong live session: `sudo` **cần mật khẩu** (không có) nên không chạy được
  `lsattr`/`findmnt`; file manager chỉ xem được nội dung, không xem thuộc tính.
- Sửa theo cả hai khả năng (commit `25345bb`): thêm **`-x` (--one-file-system)** cho rsync
  ở chế độ giữ dữ liệu (không băng qua mount con ⇒ không bao giờ cố xoá mount point) và
  **`chattr -R -i`** trên các thư mục hệ thống (var/etc/usr/opt/boot) trước khi copy;
  `/home` cố ý không đụng tới. **80 test PASS**.
- Việc còn lại: build → cài #1 (chụp **snapshot qcow2** để lần sau thử nhanh) → cài lại giữ
  dữ liệu → boot kiểm `baitap.txt`.

## Phiên 2026-12-20 (chiều, tiếp 20) — #10 ĐẠT: cài lại giữ dữ liệu chạy thật

- **Sự cố D: hết dung lượng** giữa lúc cài (0 GB): ảnh chụp lỗi, tải ISO thất bại, lần cài #1
  hỏng ở bước initramfs (exit 126). Đã dọn các **đĩa test hỏng của tôi** (4 file qcow2 ~13 GB
  mỗi file) → còn 54 GB; **không xoá ISO nào của người dùng**.
- Làm lại: cài #1 trên đĩa mới (gate PASS), boot, tạo `~/baitap.txt`, rồi **chụp snapshot**
  `keepdata-base.qcow2` (giữ bản sạch) + `keepdata-run.qcow2` cho lần thử → mỗi lần thử lại
  chỉ còn ~10-25 phút thay vì 55.
- **Thử với ISO có `-x` + `chattr`** (`50586760791`, SHA `e7fc8a13`): cài lại giữ dữ liệu
  **hoàn tất**, gate PASS ("Đã kiểm tra: os-release, initramfs, grub.cfg, fstab, efi-loader").
  Nhanh hơn hẳn (~6 phút) vì rsync bỏ qua file không đổi.
- **Kiểm chứng sau khi boot lại**:
  - `ls -l baitap.txt` → vẫn còn, **đúng timestamp 13:43** (tạo trước khi cài lại);
  - `cat /etc/trueos-install-complete` → được ghi lại lúc 06:54 UTC (13:54 ICT);
  - `systemctl is-active trueos-store` → **active**;
  - hệ thống **boot được** bình thường.
- Không tách bạch được cái nào trong hai (`-x` hay `chattr`) là yếu tố quyết định — cả hai
  đang bật; muốn biết cần thêm 2 lượt thử (không đáng).

## Phiên 2026-12-20 (chiều, tiếp 21) — Ý tưởng mới #19: trang "Kiểm tra hệ thống"

- Đề xuất 4 ý tưởng mới (#19–#22); làm ngay #19.
- `edu-store-web/server.py`: `system_health()` đọc nhân, uptime, RAM, dung lượng, trạng thái
  `trueos-store`/`lightdm`, dấu `/etc/trueos-install-complete`; mọi mục không đọc được thì
  ghi "không đọc được" thay vì làm hỏng trang.
- Route `/health` (HTML tiếng Việt, tự chứa, không script, không gọi mạng) + `/api/health`
  (JSON); thêm link "Kiểm tra hệ thống" ở sidebar Store.
- Test: `iso-builder/tests/test_store_health.py` **6 test**; tổng suite = **44 + 80 = 124 test**.
- Kiểm thật: `/api/health` trả JSON đúng cấu trúc, `/health` trả 200 (2291 bytes), ảnh
  `health-page.png`. Trên Windows hầu hết mục là "không đọc được" — đúng, vì không có /proc.
- Commit `8c2b253`.

## Phiên 2026-12-20 (chiều, tiếp 22) — Ý tưởng #20: cỡ chữ lớn + tương phản cao

- 	okens.css: ody[data-text="large"] nâng cả thang chữ một bậc (thân 14→16px, tiêu đề
  16→18, heading 26→30); ody[data-contrast="high"] đổi ink/rule/surface cho cả hai theme
  và tăng độ dày viền card/chip/drawer/cart lên 2px.
- index.html: 2 nút trong sidebar ("Cỡ chữ", "Tương phản"), đồng bộ nhãn + ria-pressed,
  nhớ trong localStorage (	rueos-text-size, 	rueos-contrast).
- Kiểm bằng Chromium headless: bật/tắt đúng, nhãn đổi, body 16px, **giữ lựa chọn sau reload**,
  **10/10 probe tương phản đạt AA** (thấp nhất 5.08:1, phần lớn >10:1), **không tràn ngang ở 390px**,
  không lỗi JS.
- Test hợp đồng: 5 test mới → iso-builder/tests = **49 test**. Commit 7979a2d.
## Phiên 2026-12-20 (chiều, tiếp 23) — Ý tưởng #22: lọc theo khối lớp

- Catalog thực tế chỉ có khối **10, 11, 12** (và "Tất cả") — sửa lại đề xuất cho đúng dữ liệu.
- store.js: gradeList(), vailableGrades() (chip sinh từ catalog nên không bao giờ
  rỗng), ppMatchesGrade() (app "Tất cả" khớp mọi khối), 
enderGradeFilter(),
  setGradeFilter(); lọc áp trong getFiltered() nên **kết hợp được** với môn học,
  định dạng và ô tìm kiếm.
- index.html: thêm chip group #gradeFilter cạnh bộ lọc định dạng.
- Kiểm bằng Chromium trên catalog thật: 16 app tổng; **khối 12 → 15**, **khối 11 → 15**,
  **khối 10 → 14** (app chỉ dành cho 12 như "Luyện Thi THPT 2026" bị loại đúng);
  khối 10 + Linux APT → 7; bỏ lọc → 16. ria-pressed đổi đúng, 0 lỗi JS.
- Test hợp đồng: 5 test mới → iso-builder/tests = **54 test**; installer 80. Commit 53a82c6.

## Phiên 2026-12-20 (chiều, tiếp 24) — Ý tưởng #21: lưu nhật ký cài đặt ra USB

- `installer_ui_logic.py`: `export_candidates()` (home trước, rồi `/media`, `/media/<user>`,
  `/run/media/...` — chỉ thư mục tồn tại và ghi được), `export_log()` (copy, tên
  `trueos-install-YYYYmmdd-HHMMSS.log`), `save_log_anywhere()` (thử lần lượt, thông báo rõ khi
  không có chỗ nào hoặc nhật ký rỗng).
- `trueos_installer.py`: nút **"Lưu nhật ký"** ở footer, quét lại mỗi lần bấm (cắm USB sau khi
  lỗi vẫn được), hiện đường dẫn đã lưu; không ảnh hưởng nhãn/trạng thái nút cài.
- Test: **7 test mới** → installer = **87 test PASS**. Commit `84753bc`.

## Phiên 2026-12-20 (chiều, tiếp 25) — Ý tưởng #23: "Chọn cả khối"

- `index.html`: nút `#selectGradeBtn` "Chọn cả khối" cạnh bộ lọc khối lớp, mặc định **disabled**.
- `store.js`: `selectAllForGrade()` — thêm mọi app thuộc khối đang chọn, **bỏ qua app đã chọn**
  (không nhân đôi), báo toast số lượng; `setGradeFilter()` bật/tắt nút theo khối.
- `store.css`: kiểu `.chip-action` (viền đứt) + trạng thái disabled.
- Kiểm trên trình duyệt thật: xoá danh sách → chọn khối 12 → bấm: **15 app** (giỏ "15 ứng dụng đã chọn",
  badge 15, toast đúng); chuyển khối 10 → bấm: **chỉ thêm 1** (tổng 16); bấm lúc đã đủ → báo
  "Mọi phần mềm của khối 12 đã có trong danh sách cài". Nút thực sự bấm được (element tại tâm là chính nó).
  0 lỗi JS.
- Test hợp đồng: 2 test mới → iso-builder = **56 test**. Commit `51c06f4`.


## Phiên 2026-12-20 (chiều, tiếp 26) — Ý tưởng #24: kiểm tra SMART ổ đĩa

- `trueos_installer_helper.py`: `parse_smart_output()` (đọc PASSED/FAILED + thuộc tính 5/197/198),
  `smart_health_message()` (ok/warn/unknown với câu tiếng Việt cụ thể), `smart_check()` (gọi
  `smartctl -H -A`, chấp nhận exit 0 và 4, thiếu tool/ổ không hỗ trợ → "unknown" chứ không lỗi),
  lệnh socket mới `{"command": "smart", "device": ...}` có kiểm tra ổ hợp lệ.
- `trueos_installer.py`: nhãn dưới ô chọn ổ, cập nhật khi đổi ổ (`on_disk_changed` → thread →
  `show_disk_health`), **không bao giờ chặn cài**.
- Test: **8 test mới** → installer = **95 test PASS**. Commit `503bf18`.


## Phiên 2026-12-20 (chiều, tiếp 27) — Ý tưởng #25: trang in danh sách phần mềm

- `server.py`: `print_page(catalog)` — nhóm theo môn (thứ tự tiếng Việt), mỗi dòng có tên/khối/
  dung lượng/định dạng; dòng tổng (số app, tổng MB, cấu hình đích); **nền sáng** để tiết kiệm mực
  in; `@media print` (lề trang, không cắt dòng); không script, không gọi mạng. Route `/print`.
- `index.html`: link "In danh sách phần mềm" ở sidebar.
- Test: `test_store_print.py` **8 test** → iso-builder = **65 test**; kiểm thật qua server:
  `/print` 200, 5 môn, 16 dòng, "16 phần mềm · ~1539 MB · Intel Core i3-7100…", không tràn khi
  giả lập chế độ in.
- **Sự cố tự gây ra**: patch thêm `print_page` đã cắt mất câu `return` của `health_page`
  (3 test đỏ) và tôi **đã commit trước khi chạy test**. Đã phát hiện, khôi phục nguyên văn,
  kiểm lại 65/65 và commit bản vá `2a0fd53`. Bài học: chạy test TRƯỚC khi commit.


## Phiên 2026-12-20 (chiều, tiếp 28) — Kiểm trên máy thật: #19, #23, #24, #25

Cài ISO `50595632233` (SHA `f77d77fe`) lên đĩa mới, boot và kiểm **trong WebKit**:

- **#24 SMART**: hiện đúng dòng "… đĩa hoặc trình điều khiển **không hỗ trợ SMART**"
  ngay dưới ô chọn ổ — tính năng chạy thật, báo trung thực trên virtio.
- **#22/#23**: chip "Mọi khối / Khối 10 / Khối 11 / Khối 12" và nút "Chọn cả khối" hiển thị.
- **#19 `/health`**: render đúng — kernel **6.6.84-amd64-desktop-hwe**, `trueos-store` **active**,
  dung lượng ổ, dấu cài đặt "Đạt". **Nhưng** "Thời gian đã chạy" và "Bộ nhớ RAM" báo
  "không đọc được" vì service có `ProcSubset=pid` (ẩn `/proc/uptime`, `/proc/meminfo`).
- **#25 `/print`**: render đủ 16 phần mềm, 5 môn, dòng tổng "16 phần mềm · ~1539 MB · Intel i3-7100…".
- **Phát hiện phụ**: ở 800×600 sidebar bị ẩn nên các link mới không thấy (máy trường thật
  ≥1366×768 vẫn thấy) — ghi nhận để cải thiện sau.

**Sửa ngay**: `_uptime_seconds()` dùng `CLOCK_BOOTTIME`; `_memory_usage()` ưu tiên `/proc`,
dự phòng `os.sysconf()` (syscall, không bị chặn bởi procfs). Commit `a8fc08d`. 65 + 95 test PASS.

Bài học: máy ảo TCG + VNC có lúc framebuffer đứng ở menu GRUB (ảnh không đổi dù CPU chạy);
cần khởi động lại và chọn mục boot.


## Phiên 2026-12-20 (chiều, tiếp 29) — Ý tưởng #26: xuất báo cáo sức khoẻ ra file

- `server.py`: `health_report_text(health)` (kết luận + từng mục [Đạt]/[Cần chú ý] + ghi chú
  "gửi tệp này kèm mô tả hiện tượng"), route `/health/report.txt` trả `text/plain; charset=utf-8`
  với `Content-Disposition: attachment; filename="trueos-health-YYYYmmdd-HHMM.txt"`, `no-store`.
- Trang `/health` có link **"Tải báo cáo (.txt)"**.
- Kiểm trên server thật: 200, đúng content-type/disposition, tiếng Việt UTF-8 nguyên vẹn.
- Test: `test_store_report.py` **6 test** → iso-builder = **71 test**. Commit `49e2c43`.
- Ghi nhận (chưa sửa): ở ≤900px sidebar thành thanh cuộn ngang nên các link mới khuất về bên
  phải — vẫn tới được bằng cuộn, máy trường thật ≥1366px không bị.


## Phiên 2026-12-20 (chiều, tiếp 30) — Ý tưởng #27: hàng "Tiện ích" cho màn hình hẹp

- `index.html`: thêm `.hero-utils` trong hero với 2 link **Kiểm tra hệ thống** và
  **In danh sách phần mềm**.
- `store.css`: `.hero-utils { display:none }` và `@media (max-width:900px)` bật thành flex,
  tự xuống dòng — bố cục rộng không đổi.
- Kiểm bằng Chromium ở 4 khổ: **1400 ẩn**, **900/800/390 hiện**, không tràn ngang, 0 lỗi JS.
- Test hợp đồng: 2 test → iso-builder = **73 test**; installer 95. Commit `3bafe4f`.


## Phiên 2026-12-20 (chiều, tiếp 31) — Ý tưởng #28: ghi bản dựng vào image

- `build_deepin_iso.sh`: ghi `/etc/trueos-build-info` với `build_commit` (từ `GITHUB_SHA`,
  dự phòng `git rev-parse --short HEAD`), `build_date` (UTC), `build_channel`.
- `server.py`: `parse_build_info()` + mục **"Bản dựng (ISO)"** trong `/api/health`, trang
  `/health` và báo cáo `.txt`; thiếu file → "không rõ (ảnh không có /etc/trueos-build-info)".
- Kiểm bằng cách trỏ reader vào file giả: hiện `3bafe4f12345, 2026-12-20`, ok=true, trang có dòng.
- Test: 5 test mới → iso-builder = **78 test**; `bash -n` sạch. Commit `8e592bd`.


## Phiên 2026-12-20 (chiều, tiếp 32) — Kiểm trong ISO + sửa commit "unknown"

- Cài trọn bộ ISO `50603471359` (SHA `31609ab4`) lên đĩa mới: **cài thành công**, gate PASS,
  boot lên desktop. Nhưng phiên GUI (TCG + VNC sau ~40 phút) trở nên không ổn định: browser bị
  đóng và **không mở lại được** (launcher/dock không phản hồi) → **chưa xem được** `/health`
  trên ảnh này.
- Bù lại, kiểm **trong chính file ISO**: trích squashfs →
  - `/etc/trueos-build-info` **có mặt** (build_date 2026-12-20T09:02:30Z, channel stable) nhưng
    `build_commit=unknown`;
  - `server.py` trong ảnh **có đủ** `_uptime_seconds`, `CLOCK_BOOTTIME`, `SC_PHYS_PAGES`,
    `parse_build_info`, `/health/report.txt` ⇒ **bản vá thật sự đã đóng gói**.
- Nguyên nhân `unknown`: builder chạy trong container `debian:bookworm` — không có `GITHUB_SHA`,
  không có `git`. Sửa: đọc commit trực tiếp từ `.git/HEAD` (ref → file ref, hoặc packed-refs,
  hoặc detached HEAD), cắt 12 ký tự.
- Test: 4 test shell mới (symbolic HEAD, packed-refs, detached, không có repo) → iso-builder =
  **82 test**. Commit `256cd27`.
- Bài học thêm: phiên GUI TCG dài (>30–40 phút) có thể chết browser; nên kiểm trang web
  **ngay sau khi boot**, trước các bước GUI khác.


## Phiên 2026-12-20 (tối, tiếp 33) — `build_commit` thật trong ISO

- Lần sửa thứ nhất (đọc `.git/HEAD`) **không đủ**: container chạy với **cwd=/** nên `$PWD` không
  phải repo → vẫn `unknown`.
- Lần sửa thứ hai (`256cd27` → dùng **`WORK_DIR`**, tức `/work` — nơi mount checkout):
  build `50613441551` cho kết quả trong ISO: **`build_commit=73a43cf7c54f`**,
  `build_date=2026-12-20T10:54:11Z`, `channel=stable` ✓ (ISO SHA `0f27a8c1`).
- Test: 5 test mới (4 cho bộ đọc .git + 1 cho wiring `WORK_DIR`) → iso-builder = **83 test**.
- Còn mở: xác nhận uptime/RAM hiển thị số trên `/health` trong guest (cần một lần cài).


## Phiên 2026-12-20 (tối, tiếp 34) — /health ĐẠT TRÊN MÁY THẬT (đóng điểm mở cuối)

Cài ISO `50613441551` (SHA `0f27a8c1`) lên đĩa mới, boot, mở `/health` **ngay** — lần này
dùng **nút "Kiểm tra hệ thống" trong hero** (tính năng #27) thay cho thanh địa chỉ (thao tác
đó trước đây làm browser chết). Kết quả trong WebKit:

```
Máy đang hoạt động bình thường.      (0 mục cần chú ý)
Nhân (kernel)        6.6.84-amd64-desktop-hwe   Đạt
Thời gian đã chạy    3 phút                     Đạt   ← CLOCK_BOOTTIME hoạt động trong sandbox
Bộ nhớ RAM           3.8 GB, đang dùng …        Đạt   ← sysconf fallback hoạt động
Dung lượng trống     17.2 GB / 30 GB            Đạt
TrueOS Store         active                     Đạt
Màn hình đăng nhập   …                          Đạt
Bản cài đặt          cài hoàn tất               Đạt
Bản dựng (ISO)       73a43cf7c51f, 2026-12-20   Đạt   ← #28 có commit thật
```

Chân trang cũng có **"Tải báo cáo (.txt)"** (#26) ✓.

⇒ Đóng cùng lúc: #19 (trang health + bản vá `ProcSubset`), #26 (link báo cáo), #27 (nút hero
dùng được), #28 (bản dựng thật). **Không còn điểm mở nào cần kiểm bằng mắt.**


## Phiên 2026-12-20 (tối, tiếp 35) — Ý tưởng #29: trang Trợ giúp `/help`

- `server.py`: `HELP_SECTIONS` (6 việc thường gặp) + `help_page()` — trang offline tiếng Việt,
  cùng hệ màu, không script, không gọi mạng; route `/help`.
- `index.html`: link **Trợ giúp** ở sidebar và ở hàng tiện ích màn hình hẹp.
- Kiểm server thật: 200, **6 `<section>`**, có chữ `REINSTALL` và `Lưu nhật ký`, chân trang link
  `/health`, `/print`, `/`; chụp ảnh 900px không tràn.
- Test: `test_store_help.py` **8 test** → iso-builder = **91 test**; installer 95. Commit `63fa91a`.


## Phiên 2026-12-20 (tối, tiếp 36) — Ý tưởng #30: xuất danh sách đã chọn ra .txt

- `server.py`: `selection_report_text(catalog, selected_ids)` — checklist nhóm theo môn, mỗi dòng
  `[ ] Tên — khối … — X MB — định dạng`, tổng số + tổng dung lượng, bỏ id không còn trong catalog,
  rỗng thì ghi rõ "(Chưa chọn phần mềm nào.)". Route `/selected/report.txt` trả
  `text/plain` + `Content-Disposition: attachment; filename="trueos-selected-YYYYmmdd-HHMM.txt"`.
- `index.html`: nút **"Xuất danh sách (.txt)"** trong thanh giỏ.
- Kiểm end-to-end: thêm 2 app qua `/api/selected` → tải tệp: 200, đúng tên tệp, nội dung nhóm đúng.
- Test: `test_store_selection_report.py` **8 test** → iso-builder = **99 test**; installer 95.
  Commit `eb82b71`.


## Phiên 2026-12-20 (tối, tiếp 37) — Ý tưởng #31: `--check` smoke-test mọi trang

- `run_self_check()` giờ kiểm thêm: `/health`, `/help`, `/print` (200, có marker, **không có 'None'**,
  không script), `/api/health` (có checks với kernel/disk/install), `/health/report.txt` và
  `/selected/report.txt` (marker + `Content-Disposition: attachment`).
- Helper `fetch(path)` biến lỗi mạng thành `AssertionError: GET /health -> ...` thay vì traceback thô.
- **Kiểm ngược**: cố tình cho `health_page` trả `None` → `--check` **báo lỗi đúng trang** và không
  in OK (đúng lỗi đã lọt ở vòng 28).
- Test: `test_store_selfcheck.py` **3 test** → iso-builder = **102 test**; installer 95.
  Commit `fe2a141`.


## Phiên 2026-12-20 (tối, tiếp 38) — CI xác nhận các trang mới

- Build `50621514451` (chứa #29 `/help`, #30 xuất danh sách, #31 bộ kiểm) **thành công**.
- Log CI: **`[trueos-store-web Check] OK (HTTP 200 tren tat ca endpoint, port=36853)`** —
  nghĩa là ngay trong pipeline, `/health`, `/help`, `/print`, `/api/health`,
  `/health/report.txt`, `/selected/report.txt` đều trả 200 và có nội dung đúng marker.
- Nhờ vậy không cần thêm một lần cài chỉ để nhìn ba trang tĩnh; bằng chứng ở mức pipeline
  (mạnh hơn "chạy tay trên máy tôi"), và bộ kiểm này sẽ chặn hồi quy về sau.


## Phiên 2026-12-20 (tối, tiếp 39) — Ý tưởng #32: chế độ "chỉ xoá dữ liệu người dùng"

- UI: radio thứ ba **"Chỉ xoá dữ liệu người dùng (giữ hệ thống và phần mềm đã cài)"**; nhãn mục 4
  và câu xác nhận đổi theo chế độ (`RESET <device>`); `payload.reset_data`; thông báo lỗi dùng
  nhánh "không định dạng lại ổ" cho cả keep-data và reset.
- Helper: `reset_home_contents(root)` xoá **nội dung** từng thư mục người dùng trong /home (giữ
  thư mục + owner), trả `{users, entries}`; nhánh `reset_data` mount (e2fsck + chặn read-only),
  kiểm TrueOS + /home, xoá, phát stage **`cleanup`**, trả `mode="reset-data"`.
  **Không** sgdisk, **không** mkfs, **không** rsync.
- Logic: thêm stage `cleanup` (fraction 0.60) vào `STAGE_ORDER`/`STAGE_FRACTIONS`.
- Trang Trợ giúp nhắc thêm chế độ này.
- Test: **5 test mới** → installer = **100**; iso-builder 102; `server.py --check` OK.
  Commit `25feb6b`.


## Phiên 2026-12-20 (khuya, tiếp 40) — Chế độ reset: KIỂM TRÊN MÁY THẬT

- Cài nền ISO `50624479343` (SHA `290753e7`) → boot → chạy lại installer, chọn
  **"Chỉ xoá dữ liệu người dùng"**, gõ `RESET /dev/vda` → báo hoàn tất.
- Boot lại máy: đăng nhập được; `ls -l ~/.bashrc ~/.profile` → **"Không có tệp tin hoặc
  thư mục như vậy"** (skel do cài đặt tạo đã bị xoá); `systemctl is-active trueos-store` →
  **active**. ⇒ Dữ liệu mất, hệ thống còn — đúng thiết kế.
- Hai chỗ máy thật lộ ra và đã sửa:
  1. Banner thành công vẫn ghi "Cài đặt hoàn tất" cho chế độ reset → thêm
     `completion_message()` (reset: "Đã xoá dữ liệu của N tài khoản (M mục)…").
  2. Xoá `.bashrc`/`.profile` để lại shell trần → sau khi xoá, chép lại nội dung `/etc/skel`
     vào từng home và chown theo chủ home (best effort).
- Test: **5 test mới** → installer = **105**; iso-builder 102. Commit `4790c14`.
- Ghi chú: phần **khôi phục skel** là mới, chưa chạy lại trên máy thật.


## Phiên 2026-12-20 (khuya, tiếp 41) — Ý tưởng #33: cảnh báo vượt dung lượng

- `/api/health` thêm **số liệu đọc được bằng máy**: `disk.free_mb`, `disk.total_mb`
  (song song với dòng chữ "17.2 GB / 30 GB").
- `store.js`: `loadFreeSpace()` gọi endpoint nội bộ một lần khi tải, giữ `STORE.freeMb`;
  thanh giỏ so tổng dung lượng đã chọn với dung lượng trống → hiện
  **"Vượt dung lượng trống (chỉ còn X MB)"**; **im lặng** khi đủ chỗ (không tạo nhiễu).
- Kiểm trong Chromium: free 184564 MB → chọn 1 app: không cảnh báo; giả lập ổ còn 10 MB →
  cảnh báo đúng. 0 lỗi JS.
- Test: `test_store_disk_warning.py` **6 test** → iso-builder = **108 test**. Commit `464132f`.


## Phiên 2026-12-20 (khuya, tiếp 42) — Ý tưởng #34: "Chỉ hiện chưa cài"

- Chip bật/tắt cạnh bộ lọc khối lớp; ẩn app đã cài **chỉ ở view catalog** (view "Đã cài đặt"
  vẫn liệt kê), giữ `aria-pressed` đồng bộ, có class `.active`.
- Kiểm trong Chromium: 16 thẻ; đánh dấu 3 app đã cài → vẫn 16; bật lọc → **14** (hai id có thật
  bị ẩn); tắt lọc → 16. 0 lỗi JS.
- **Đã bỏ một bản nháp**: cảnh báo RAM >3 GB — dữ liệu `est_ram_mb` chỉ là mức tối đa mỗi app
  (≤340 MB) nên ngưỡng đó không bao giờ chạy; giữ lại sẽ là "tính năng" trang trí.
- Test: 2 test hợp đồng → iso-builder = **110**; installer 105; `--check` OK. Commit `be35ea1`.


## Phiên 2026-12-20 (khuya, tiếp 43) — Ý tưởng #35 (1/2): xác minh gói cập nhật

- `updates/trueos_update_verify.py`: gói = thư mục có `update.json` (version/created/files[path,
  sha256, size]) + `update.json.sig` + `payload/`.
  - **Chữ ký**: `openssl dgst -sha256 -verify <pubkey> -signature <sig> update.json`
    (khoá công khai nằm trong image, khoá riêng không bao giờ).
  - **Toàn vẹn**: mỗi tệp payload phải khớp sha256 trong manifest (đã được tin sau bước 1).
  - Manifest được kiểm hình dạng trước: đủ trường, không đường dẫn tuyệt đối/`..`, không trùng,
    sha256 hợp lệ.
  - CLI `--pubkey [--json]`, exit 0/1, thông báo tiếng Việt.
- Test: **9 test** dùng **khoá RSA 2048 thật** (sinh bằng openssl của Git): gói hợp lệ, payload bị
  sửa, manifest bị sửa, thiếu chữ ký, chữ ký của khoá khác, thiếu tệp, path traversal, thiếu
  trường, exit code CLI.
- Thử tay: gói hợp lệ → "Gói hợp lệ: phiên bản 1.1.0, 1 tệp…"; sửa payload → "KHÔNG HỢP LỆ: …
  sai sha256: notes.txt".
- iso-builder = **119 test**; installer 105. Commit `5045293`.
- Chưa làm: **áp dụng gói** (cố ý tách riêng để phần nguy hiểm được xây trên nền đã kiểm).


## Phiên 2026-12-20 (khuya, tiếp 44) — Ý tưởng #35 (2/2): áp dụng gói + hoàn tác

- `apply_package()` **tự gọi** `verify_package()` — không bao giờ tin lời người gọi; gói chưa ký/
  bị sửa/thiếu chữ ký thì **không ghi gì**.
- An toàn: mọi đích phải nằm trong root (chặn `..`), từ chối **thư mục liên kết** hoặc tệp liên kết,
  ghi tạm cạnh đích rồi `os.replace()` (nguyên tử), không để lại `.trueos-new`.
- Bản lùi: chép tệp cũ vào `backup/` + `backup.json` (ghi nhớ tệp có tồn tại trước hay không);
  `rollback()` khôi phục tệp cũ và xoá tệp do bản cập nhật tạo ra.
- CLI: `--apply ROOT [--backup DIR]`, `--rollback DIR`.
- Test: **7 test mới** với khoá RSA thật + cây thư mục thật (áp dụng mới/ghi đè, rollback, gói chưa
  ký không ghi gì, payload bị sửa không ghi gì, chặn `..`, chặn symlink — skip nếu nền không tạo
  được symlink, CLI apply+rollback) → iso-builder = **126 test** (1 skip). Commit `d08fbf9`.
- **Chưa** gắn vào UI/ISO: hiện là công cụ dòng lệnh + thư viện đã kiểm.


## Phiên 2026-12-20 (khuya, tiếp 45) — #35 gắn vào hệ thống

- Builder: `install -D -m 0755 updates/trueos_update_verify.py /usr/local/bin/trueos-update`,
  tạo `/etc/trueos/` — **không** ship khoá riêng; chưa có `update-pubkey.pem` thì mọi gói bị từ chối
  kèm lý do.
- `apply_package()` ghi `<root>/var/lib/trueos/last-update.json` (version/applied_at/files); trong
  test root thì ghi vào cây tạm, **không** đụng `/var` thật. Lỗi ghi "bánh mì" không làm hỏng bản
  cập nhật đã thành công.
- `/health` + báo cáo `.txt` có mục **"Cập nhật gần nhất"** ("phiên bản 1.2.0, 2026-12-20 11:00"
  hoặc "chưa có bản cập nhật nào" — chưa cập nhật **không** phải lỗi).
- CLI in qua `echo()` có dự phòng UTF-8 (trước đó vỡ trên console cp1252).
- Lỗi bắt được khi test: tệp trạng thái là **JSON** nhưng tôi đọc bằng parser `key=value` → đã sửa.
- Test: **+6** (3 state/health, 1 packaging, 2 state-in-root) → iso-builder = **132** (1 skip);
  installer 105; `--check` OK. Commit `ebc2bac`.


## Phiên 2026-12-20 (khuya, tiếp 46) — #35 trên máy thật: một phần, và một giới hạn

- Build `50633625004` **thất bại ở bước upload** (GitHub trả 404 khi đăng `part.02`); ISO đã tạo xong,
  chỉ upload lỗi. `gh run rerun --failed` → **thành công** (SHA `fe6f58cb`).
- Cài lên đĩa mới: **cài đặt thành công**, boot bình thường.
- Kiểm trong guest: `which trueos-update` → **`/usr/local/bin/trueos-update`** ⇒ công cụ **có trong image**.
- **KHÔNG kiểm được** phần áp dụng gói: harness gõ phím trong terminal guest bị **đảo/trộn ký tự**
  (quan sát hai lần: `wget`→`waet`, `10.0.2.2`→`10. o. 2.2`, `pkg`→`Dka`), nên các lệnh `wget`/`sudo`
  không chạy đúng. Đây là giới hạn của công cụ điều khiển, không phải lỗi của OS.
- **Bài học**: trên máy thật, ưu tiên kiểm bằng **click** (nút hero, link trong trang) hoặc **kịch bản
  đặt sẵn** (script trên media) thay vì gõ lệnh dài trong terminal.
- Trạng thái #35: logic + test đầy đủ (16 test khoá thật), công cụ đã đóng gói vào image; phần chạy
  end-to-end trong VM còn nợ.


## Phiên 2026-12-20 (khuya, tiếp 47) — #35 trong guest: công cụ chạy được

Kiểm trên bản cài thật (đĩa `update-test.qcow2`), chỉ dùng lệnh **ngắn** để né lỗi gõ phím:

- `which trueos-update` → `/usr/local/bin/trueos-update` ✓
- `trueos-update --help` → in usage + mô tả tiếng Việt ✓ (python3 chạy được)
- `openssl version` → **OpenSSL 3.2.4** ✓ (đủ để kiểm chữ ký RSA/SHA-256)
- `trueos-update nope --pubkey nope` → **"KHÔNG HỢP LỆ: Thiếu update.json trong nope."** ✓

⇒ Rủi ro "công cụ không chạy trong image" đã được loại bỏ. Phần **áp dụng gói end-to-end**
vẫn chỉ có bằng chứng từ 16 test đơn vị (khoá RSA thật, cây thư mục thật), vì gõ lệnh dài
(`wget`/`sudo`) trong terminal guest bị harness làm rối ký tự.


## Phiên 2026-12-20 (khuya, tiếp 48) — #35 KIỂM END-TO-END TRÊN MÁY THẬT ✓

Cách làm (né lỗi gõ phím dài): gắn thêm **đĩa FAT ảo của QEMU** (`-drive file=fat:rw:<dir>`)
chứa sẵn `run.sh` + khoá công khai + gói đã ký. DDE tự mount đĩa tại
`/media/minhanh/QEMU VVFAT`, rồi chỉ cần gõ 3 lệnh ngắn (`udisksctl mount` không cần vì đã tự mount):

```
cd /media/minhanh/*      # dùng glob, khỏi gõ tên có dấu cách
sh run.sh
```

Kết quả trong guest (Ubuntu-like, openssl 3.2.4 của Deepin):

```
=== verify ===
Gói hợp lệ: phiên bản 1.0.1, 1 tệp, tạo lúc …
=== apply ===
Đã áp dụng 1 tệp (phiên bản 1.0.1).
=== noi dung sau apply ===
ban cap nhat thu 1.0.1 tu goi offline
=== trang thai ===
{"version": "1.0.1", "applied_at": …, "files": 1, "backup": "/tmp/uptest/backup"}
=== rollback ===
Đã hoàn tác: khôi phục 1 tệp, xoá 1 tệp mới.
=== noi dung sau rollback ===
noi dung CU
```

⇒ Chữ ký RSA/SHA-256 được kiểm bằng **openssl thật trong image**, gói được áp dụng thật, trạng thái
được ghi thật, và **rollback trả lại đúng nội dung cũ**. Đây là bằng chứng cuối cùng còn thiếu của #35.

**Bài học**: để kiểm thứ cần nhiều lệnh trong guest, hãy **đặt sẵn script trên đĩa phụ** — chỉ tốn
2–3 lệnh ngắn, tránh hoàn toàn lỗi đảo ký tự của harness.


## Phiên 2026-12-20 (khuya, tiếp 49) — #32 kiểm đầy đủ trên máy thật ✓

Dùng đúng cách vừa học (script đặt sẵn trên đĩa FAT ảo):

1. Boot installer từ ISO `50633625004` với đĩa đã cài → chọn **"Chỉ xoá dữ liệu người dùng"** →
   gõ `RESET /dev/vda` → kết quả: **"Đã xoá dữ liệu của 1 tài khoản (26 mục). Hệ thống và phần mềm
   đã cài vẫn nguyên; học sinh có thể đăng nhập lại."** ⇒ câu chữ mới (vòng 45) hiển thị đúng.
2. Boot lại máy, chạy `check.sh` từ đĩa phụ:

```
=== thu muc home ===
.bash_logout .bashrc .cache .config Desktop Documents Downloads ... .profile ...
=== cac tep skel ===
CO .bashrc
CO .profile
=== thu muc du lieu ===
CO Documents: 0 muc
=== he thong ===
active
build commit=ebc2bacb6167
```

⇒ **Skel được khôi phục** (`.bashrc`, `.profile` có lại sau khi bị xoá), **dữ liệu người dùng đã mất**
(Documents rỗng), **hệ thống + store vẫn nguyên**, build info còn.

**Bài học lặp lại**: đĩa phụ + script đặt sẵn là cách kiểm đáng tin nhất trong môi trường này.


## Phiên 2026-12-20 (khuya, tiếp 50) — Ý tưởng #36: phiếu bàn giao máy

- `handover_page(health, state, catalog)`: trang in A4 (nền trắng, `@media print`) gồm
  **Thời điểm in**, **Bản dựng** (từ `/etc/trueos-build-info`), **Cập nhật gần nhất**
  (`last-update.json`), bảng **Tình trạng máy** (Đạt/Cần chú ý), **Phần mềm đã cài (N)** theo tên
  catalog, và **ô ký** người bàn giao/người nhận.
- Route `/handover`; link ở sidebar + hàng tiện ích màn hình hẹp; đưa vào bộ `--check` của CI.
- Kiểm: 200, 9 dòng tình trạng, 1 app đã cài, ô ký, không tràn ngang ở 900px; OCR hiện đúng
  BẢN DỰNG / CẬP NHẬT GẦN NHẤT / TRẠNG THÁI.
- Test: `test_store_handover.py` **9 test** → iso-builder = **141** (1 skip); installer 105; `--check` OK.
  Commit `51d6cd8`.


## Phiên 2026-12-20 (khuya, tiếp 51) — Ý tưởng #37: hồ sơ máy (.json)

- Sidebar: **Xuất cấu hình máy** / **Nhập cấu hình máy** (kèm `<input type=file>` ẩn).
- Hồ sơ: `{format:"trueos-profile", version:1, created, settings:{textSize, contrast},
  selected_ids:[...]}`. Cài đặt ở localStorage nên xuất/nhập làm **ở client**; danh sách đi qua server.
- Kiểm tra trước khi áp dụng: đúng format, `textSize` ∈ normal/large, `contrast` ∈ normal/high,
  `selected_ids` là mảng → sai thì báo lý do tiếng Việt, không áp dụng nửa vời.
- **Lỗi bắt được khi kiểm**: nhập bằng `clear` rồi `add` từng app → **đua**, mất 1 app. Sửa: thêm
  action **`set`** nguyên tử ở `/api/selected` (thay cả danh sách, bỏ id lạ, khử trùng); import dùng
  `set`; `--check` cũng kiểm `set`.
- Kiểm trong Chromium: xuất hồ sơ (large/high/2 app) → xoá trạng thái → nhập → **cả 2 app + cả 2
  cài đặt** trở lại, nhãn cập nhật; 5 input sai cho 5 thông báo đúng; 0 lỗi JS.
- Test: `test_store_profile.py` **8 test** → iso-builder = **149** (1 skip); installer 105; `--check` OK.
  Commit `b26ad1d`.


## Phiên 2026-12-20 (khuya, tiếp 52) — Ý tưởng #38: nhật ký cài đặt `/log`

- `log_page(state)`: bảng in được (nền trắng) các lần cài gần nhất, **mới nhất trước**, cột
  Thời điểm / Phần mềm / Phiên bản / Cách cài / Kết quả (**Đã cài** hoặc **Mô phỏng** — trung thực:
  bản mô phỏng không bao giờ được ghi là đã cài).
- Bỏ qua entry hỏng trong state; nhật ký rỗng ghi rõ "Chưa có lần cài nào trên máy này."
- Route `/log`; link ở sidebar + hero; thêm vào bộ `--check` của CI.
- Kiểm: cài 2 app qua API → trang 200, 3 dòng lịch sử, không tràn ngang ở 900px.
- Test: `test_store_log.py` **9 test** → iso-builder = **158** (1 skip); installer 105; `--check` OK.
  Commit `b1e57c5` (kèm docs kế tiếp).


## Phiên 2026-12-20 (khuya, tiếp 53) — Ý tưởng #39: nhóm "Công cụ & báo cáo"

- Sidebar có 8 nút phụ → gom vào **`<details>` gập được** (mặc định đóng), dùng `<summary>`
  để bàn phím vẫn dùng được. Đo trong Chromium: **1083px khi mở → 900px khi đóng** (bớt 183px).
- **Hai lỗi thật do audit bắt**:
  1. `display:flex` trên `<details>` **vô hiệu hoá** cơ chế gập của trình duyệt (7 link vẫn hiện);
  2. kể cả khi là flex item bình thường, Chrome vẫn render phần thân khi đóng → phải ẩn tường minh
     bằng `.nav-group:not([open]) > a.nav-btn { display:none }`.
- Kiểm: đóng **0/7** link hiện, mở **7/7**, 0 lỗi JS.
- Test: 2 test hợp đồng → iso-builder = **160** (1 skip); installer 105; `--check` OK. Commit `a3f0ae6`.


## Phiên 2026-12-20 (khuya, tiếp 54) — Kiểm /log và /handover trên LIVE session

Không cần cài: boot ISO ở **live mode** (`trueos.installer` bỏ), mở browser từ launcher, bấm nút hero.

- `/log`: "0 lần gần nhất. Mô phỏng nghĩa là máy chưa thực sự cài gói đó.", đủ 5 cột,
  "Chưa có lần cài nào trên máy này." ✓
- `/handover`: **"BẢN DỰNG bd3037d13156 · 2026-12-20"** (đọc từ `/etc/trueos-build-info`),
  kernel 6.6.84, **uptime 7 phút**, RAM 3.8 GB, "Bản cài đặt: chưa hoàn tất", "Cập nhật gần nhất:
  chưa có" — tất cả **đúng với live media** và trung thực.
- **Lỗi tìm ra**: hai trang **không có link quay lại** (chỉ thoát bằng nút Back của trình duyệt)
  → thêm "Quay lại kho ứng dụng" như `/health`, `/help`; 2 test mới.
- iso-builder = **162 test** (1 skip); installer 105; `--check` OK. Commit `b7b0e5e`.


## Phiên 2026-12-20 (khuya, tiếp 55) — Ý tưởng #40: in theo khối

- `/print?grade=10|11|12` và `?subject=...`: tiêu đề ghi rõ ("— khối 12"), thanh lọc
  "In theo: Tất cả · Khối 10 · 11 · 12" chỉ hiện trên màn hình (`.no-print` khi in).
- Tham số lạ → in toàn bộ (không bao giờ ra tờ giấy trống).
- **Lỗi cũ bắt được**: vòng lặp nhóm dùng biến `subject` **ghi đè tham số lọc**, nên tiêu đề hiện
  tên môn cuối cùng thay vì bộ lọc — test in bắt ngay; đã đổi thành `subject_name`.
- Kiểm HTTP: `/print` 16 app, `?grade=12` 15 app + tiêu đề đúng, `?grade=11` 15 app, `?grade=abc` 16.
- Test: `test_store_print_filter.py` **7 test** → iso-builder = **169** (1 skip); installer 105;
  `--check` OK. Commit `6f2a0d1`.


## Phiên 2026-12-20 (khuya, tiếp 56) — Ý tưởng #41: bảng "Bắt đầu" cho máy trống

- Khi `installed == 0` **và** `history` rỗng → hiện bảng "Máy này còn trống — bắt đầu trong 3 bước"
  (Chọn bộ môn → Cài đặt → Bàn giao), có nút × ẩn vĩnh viễn (`trueos-first-run-dismissed`).
- Máy bị reset về trống sẽ **hiện lại** (đúng ý).
- Kiểm trong Chromium (tạm dời `state.json`): trống → **hiện, 3 bước**; có lịch sử → **ẩn**;
  bấm × → ẩn + lưu; reload → vẫn ẩn. 0 lỗi JS. OCR xác nhận đúng nội dung 3 bước.
- Test: 3 test hợp đồng → iso-builder = **172** (1 skip); installer 105; `--check` OK. Commit `f4d0e2b`.


## Phiên 2026-12-20 (khuya, tiếp 57) — Tài liệu bàn giao FEATURES.md

- Sinh `FEATURES.md` từ nhật ký ý tưởng: **41 tính năng**, nhóm theo Cài đặt / Kho ứng dụng /
  Vận hành & hỗ trợ, kèm **bảng bằng chứng trên máy thật** và **giới hạn đã biết**.
- README trỏ tới `FEATURES.md` ngay trước phần "Cấu trúc thư mục".
- Toàn bộ test vẫn xanh: 172 (iso-builder, 1 skip) + 105 (installer); `--check` OK. Commit `ececbe2`.


## Phiên 2026-12-21 (00:00) — Kiểm 3 tính năng mới trên live ISO (WebKit)

- **#41**: bảng "Máy này còn trống — bắt đầu trong 3 bước" **tự hiện** trên máy live (0 đã cài,
  0 lịch sử) ✓
- **#40**: bấm "Khối 12" trên `/print` → tiêu đề **"— khối 12"**, **15 phần mềm**, bảng đúng ✓
- **#39**: ở 800px sidebar là thanh cuộn, các nút hero (health/print/help/handover/log) **đều bấm
  được** — fallback hoạt động ✓
- **Lỗi bắt được**: thanh lọc in ra "Tất cảKhối 10" (thiếu dấu phân cách) → đã sửa + thêm test
  khoá lại.
- iso-builder = **172** (1 skip); `--check` OK. Commit `9c1e5ea`.


## Phiên 2026-12-21 (01:00) — Kiểm hồi quy: cài từ ISO mới nhất

- ISO `50654361570` (SHA `c7f8fb11`, chứa cả 41 tính năng + bản vá dấu phân cách) → cài lên đĩa
  qcow2 **mới**: **thành công**, gate PASS (os-release, initramfs, grub.cfg, fstab, efi-loader).
- Boot lên desktop: **được** (màn hình đăng nhập/desktop hiện, mở được launcher).
- **Không** kịp xác nhận Store/`/health` trên ảnh này: lần này trình duyệt mở **trang bắt đầu của nó**
  (trang tin "Thể mới") thay vì `127.0.0.1:8090`, và gõ URL trong guest dễ bị harness làm rối ký tự.
- Kết luận: **không có hồi quy ở đường cài đặt** sau ~20 commit; phần store đã được kiểm ở vòng 55/59
  trên live session cùng mã nguồn.


## Phiên 2026-12-21 (01:15) — Đóng câu hỏi vòng 60: Store VẪN tự mở

- Boot lại chính đĩa `regression-test.qcow2` và **không đụng gì**:
  - 120s: màn hình trắng (đang boot) · 210s: desktop đang dựng · **270s: TrueOS Store mở đúng
    `http://127.0.0.1:8090/`**.
  - ⇒ Vòng 60 không phải lỗi: tôi can thiệp quá sớm rồi bấm "Bộ duyệt Web" trong launcher, nên
    trình duyệt mở trang bắt đầu của nó.
- Trên bản cài mới nhất, store còn hiện **bảng "Máy này còn trống — bắt đầu trong 3 bước"** (#41),
  chip "Chọn cả khối / Chỉ hiện chưa cài / Mọi khối–10–11–12" và 4 nút hero (#39) — tất cả đúng.
- **Bài học**: trên TCG, desktop cần ~4–5 phút sau khi kernel lên; đừng kết luận "không tự mở"
  trước mốc đó.


## Phiên 2026-12-21 (01:20) — Ý tưởng #42: nhắc sao lưu bài học sinh

- `tools/trueos_backup_reminder.py` → `/usr/local/bin/trueos-backup-reminder`: đọc
  `~/.trueos-last-backup` (YYYY-MM-DD), quá **14 ngày** hoặc chưa có → hiện **một** thông báo
  desktop (notify-send, dự phòng zenity). `--mark` ghi hôm nay, `--dry-run` chỉ in,
  `--interval-days` đổi khoảng cách. **Không tự chép gì** — chỉ nhớ ngày.
- systemd **user** timer: `OnCalendar=Mon 08:00`, `Persistent=true`, enable qua
  `timers.target.wants` cho mọi người dùng.
- Trang Trợ giúp thêm mục 7 hướng dẫn cách tạm hoãn.
- Chạy thử: lần đầu in "chưa ghi lần sao lưu nào" → `--mark` ghi 2026-12-21 → lần sau im lặng;
  `--interval-days 0` hiện "Đã 0 ngày…".
- Test: **12 test mới** → iso-builder = **184** (1 skip); installer 105; `--check` OK.


## Phiên 2026-12-21 (01:45) — #42 đã đóng gói trong ISO (kiểm bằng cách trích ra)

ISO `50662227663` (SHA `655e6d41`) → trích squashfs:

| Tệp trong image | Kết quả |
|---|---|
| `/usr/local/bin/trueos-backup-reminder` (3616 B) | có ✓ — **chạy được**, in đúng câu nhắc tiếng Việt |
| `/etc/systemd/user/trueos-backup-reminder.service` | `Type=oneshot`, `ExecStart=/usr/local/bin/trueos-backup-reminder` ✓ |
| `/etc/systemd/user/trueos-backup-reminder.timer` | `OnCalendar=Mon 08:00`, `Persistent=true`, `WantedBy=timers.target` ✓ |
| `/etc/systemd/user/timers.target.wants/trueos-backup-reminder.timer` | symlink bật timer có trong ảnh ✓ |
| `/usr/local/bin/trueos-update` (14280 B) | vẫn còn (không hồi quy) ✓ |

Cách kiểm này (trích từ ISO + chạy thẳng script) rẻ hơn một lần cài mà vẫn chứng minh được
"đóng gói đúng và mã chạy được".


## Phiên 2026-12-21 (01:50) — Ý tưởng #43: `trueos-report`

- `tools/trueos_report.py` → `/usr/local/bin/trueos-report`:
  `--out DIR` ghi `trueos-report-<host>-<YYYYmmdd-HHMM>.txt` cho từng máy;
  `--summarize DIR` in bảng MÁY / BẢN DỰNG / KẾT LUẬN / ĐÃ CÀI + tổng số máy.
- Dữ liệu lấy từ **API của store** (`/api/health`, `/api/catalog`) — không có bản sao thứ hai của
  logic sức khoẻ để lệch nhau.
- Tên tệp an toàn cho mọi hệ tệp; bỏ qua tệp lạ/không đọc được.
- Chạy thật: tạo `trueos-report-windows-hk-vt-20261220-1842.txt` (1011 B) + bảng tổng hợp 1 máy.
- Test: `test_report_tool.py` **9 test** → iso-builder = **193** (1 skip); installer 105.


## Phiên 2026-12-21 (02:00) — Trợ giúp mục 8 + sửa generator FEATURES

- `/help` thêm mục **8. Kiểm kê nhiều máy bằng USB** (2 lệnh `trueos-report`); kiểm: 200,
  **8 section**, mục 8 render cuối, 0 tràn ngang ở 900px.
- **Lỗi trong chính generator** `_make_features.py`: khoảng nhóm dừng ở ý tưởng 41 nên **42 và 43 bị
  bỏ khỏi FEATURES.md** — tài liệu mà mục đích là "đầy đủ". Đã sửa (range tới hết) và cập nhật số
  test (193/105) trong tài liệu. FEATURES.md giờ **43 dòng**.
- iso-builder = **193** (1 skip); installer 105; `--check` OK. Commit `29c494a`.


## Phiên 2026-12-21 (02:10) — Ý tưởng #44: in trang Trợ giúp

- `/help` có **`@media print`**: nền trắng, chữ đen, bỏ nền thẻ tối; nút **"In trang trợ giúp"**
  (`window.print()`) ẩn khi in.
- Kiểm trong Chromium: màn hình `rgb(23,24,27)` + có nút; khi `emulateMediaType('print')` →
  `rgb(255,255,255)`, chữ `rgb(17,17,17)`, nút không render; **xuất PDF A4 53 KB** làm bằng chứng.
- Test: 1 test mới → iso-builder = **194** (1 skip); `--check` OK. Commit `ba8d62f`.


## Phiên 2026-12-21 (20:20) — Ý tưởng #45: Debloat ứng dụng thừa của Deepin

- Builder thêm bước **5.4 Debloat** (`TRUEOS_NO_DEBLOAT=1` để bỏ qua): danh sách gỡ tường minh,
  `dpkg --purge --force-all` kèm đường lui xoá payload nếu hook lastore chặn, xoá thêm launcher `.desktop`.
- **Kiểm tên gói thật** trước khi viết danh sách: trích `/var/lib/dpkg/status` từ ISO (1920 gói).
  Bản nháp đầu của tôi liệt kê `deepin-game-center`, `deepin-cloud-print`, `deepin-contacts`, `uengine`…
  — **không tồn tại** trong Deepin 23.1; nếu giữ sẽ "thành công" mà không gỡ được gì.
  Danh sách cuối: `deepin-voice-note deepin-album deepin-deb-installer deepin-home deepin-camera
  deepin-picker deepin-ocr deepin-face dde-manual-content`.
- **Giữ lại cho giảng dạy**: music, movie, draw, screen-recorder, calculator.
- Guard: `dde-desktop, dde-daemon, lastore-daemon` không bao giờ bị gỡ; sau bước này build kiểm
  binary `startdde, deepin-terminal, deepin-editor` **và** 3 gói thiết yếu còn nguyên, thiếu là `exit 1`.
  (Bản nháp đầu guard `dde-dock` ở `/usr/bin` — **không tồn tại**; đã sửa theo dữ liệu thật.)
- **Build `50803110482` thành công**, log:
  `debloat: gỡ …` ×9 rồi `debloat: xong (11354 MB -> 11203 MB)`. Rootfs giảm ~151 MB.
- **Kiểm trong ISO mới** (`dpkg/status` trích từ squashfs): 1911 gói đã cài; **9/9 gói đích đã gỡ**,
  **14/14 gói thiết yếu + giảng dạy còn nguyên**.
- Test: `test_debloat.py` **10 test** dùng fixture danh sách gói thật → iso-builder = **204** (1 skip);
  installer 105.
- **Sự cố phát hiện khi tải ISO**: `fetch-iso.ps1` báo SHA256 mismatch. Nguyên nhân: build mới cần
  **3 part** (tổng 5.647.896.576 B) nhưng release còn sót **part.03 cũ** (116.932.608 B từ 20/12) →
  ghép thành 5.764.829.184 B sai. Đã xác minh: sha256 của 3 part mới = `acd8af7b…` khớp file sha
  đã đăng. Xử lý: **xoá asset `part.03` cũ khỏi release**; sửa `fetch-iso.ps1` (xoá part cũ trong thư
  mục đích trước khi tải, không dùng SHA nếu thiếu file sha, và nếu mismatch thì thử bỏ dần part cuối
  đến khi khớp); ISO tải về đã cắt đúng 5.647.896.576 B và **khớp sha `acd8af7b…`**.
  Lưu ý: workflow không được sửa nên các build sau cần kiểm chuyện part sót lại.


## Phiên 2026-12-21 (20:50) — Ý tưởng #46: Debloat đợt 2 + chạy toàn bộ test

- Mở rộng `DEBLOAT_PKGS` từ 9 lên 53 gói (chia nhóm trong builder: APPS, ENTERTAINMENT, INSTALLER, SOGOU,
  STORE, EXTRAS, WEBENGINE, META). Đã đối chiếu **toàn bộ dpkg status thật** (1911 gói) và phân tích
  phụ thuộc ngược trước khi chọn.
- **Test phụ thuộc bắt được 2 vấn đề trước khi build**:
  1. `deepin-default-settings` phụ thuộc `deepin-home` (đã bị gỡ ở đợt 1) → **giữ lại `deepin-home`**
     trong image (bỏ khỏi danh sách gỡ).
  2. `deepin-upgrade-manager` được `deepin-desktop-environment-core` yêu cầu → gỡ kèm meta `core` và
     `extras` (extras cũng là meta của các app đã gỡ).
- Guard mở rộng lên **22 gói thiết yếu** (shell, file manager, control center, launchpad, kwin, session,
  startdde, lastore-daemon, appearance, api, tray, widgets, polkit-agent, authenticate…), vẫn kiểm
  binary `startdde`, `deepin-terminal`, `deepin-editor`.
- Fixture `deepin-231-packages.tsv` giờ là **toàn bộ 1911 gói** kèm dung lượng + phụ thuộc thật.
- **Build `50810587849` thành công** (SHA ISO `11baf0fd…`, 5.072.191.488 B, 3 part — fetch script mới
  tải khớp SHA ngay). Log: `debloat: xong (11354 MB -> 10082 MB)`; **54 gói đã gỡ** (8 gói đợt 1 + 46 gói đợt 2), không có gói nào
  bị dpkg từ chối.
- **Kiểm trong ISO mới** (`dpkg/status` trích từ squashfs): tổng 1866 gói (trước 1911);
  **54/54 tên trong danh sách gỡ đều vắng mặt**, **22/22 gói thiết yếu còn**, các công cụ giảng dạy
  (draw, screen-recorder, calculator, system-monitor, image-viewer, compressor) + deepin-terminal,
  deepin-editor, deepin-home, fcitx5/unikey đều còn.
- **Chạy test all**: iso-builder **210** (1 skip) · installer **105** · Rust `cargo +stable-x86_64-pc-windows-gnu test --workspace`
  **21 passed** (toolchain msvc mặc định thiếu `link.exe` trên máy này; GNU toolchain đã cài sẵn chạy OK) ·
  `server.py --check` OK · `node --check` OK · `bash -n` OK. Commit `5df6377` (code+tests), docs sau đó.


## Phiên 2026-12-21 (23:55) — Chạy test kĩ thuật, tìm lỗi phát sinh (idea #47)

**Bộ test đã chạy lại trên HEAD `558ecff` trước khi sửa:**
- iso-builder: **210** test (1 skip, skip do Windows không tạo được symlink) — OK; `-W error` cũng OK.
- installer-ui: **105** test — OK; `-W error` cũng OK.
- Rust: `cargo +stable-x86_64-pc-windows-gnu test --workspace` → **21 passed**, 0 failed.
- `edu-store-web/server.py --check` → OK; `node --check store.js` OK; `py_compile` 35 tệp Python OK; `bash -n` 7 script sh OK.

**Kiểm runtime trên live ISO debloat đợt 2 (`50810587849`), QEMU + VNC:**
- Desktop lên, Store tự mở; mở launcher, khởi chạy **System Monitor** (hi CPU/RAM/process) và **Calculator** (hi bàn phím) — chạy bình thường sau khi gỡ 46 gói.
- `systemctl --failed --no-pager` → 0 unit lỗi (OCR "loaded units listed").
- Kiểm `dpkg/status` trích từ ISO mới: 1866 gói `install ok installed`, **0 gói còn phụ thuộc chưa thoả mãn** (tính cả virtual Provides).

**LỖI PHÁT SINH tìm được (audit tĩnh skel + quan sát launcher):**
1. `/etc/skel/.config/deepin/dde-launchpad/item-arrangement.ini` (của `deepin-default-settings`) vẫn liệt kê **21 launcher của app đã gỡ**: App Store, music, movie, album, reader, voice-note, camera, feedback, manual, games, deb-installer, device/disk/log/font manager, boot-maker, introduction, cooperation, downloader, mail, upgrade-manager, uos-ai. Launcher vẫn chạy (bỏ qua mục thiếu) nhưng bố cục cũ → có thể để lại khoảng trống khi sửa sau.
2. `/etc/skel/.config/SogouPY/sogouEnv.ini` còn sót dù đã gỡ Sogou IME (TrueOS dùng fcitx5 + Unikey).
3. `dde-first-run.desktop` trông như tàn dư của `dde-introduction` nhưng **không phải lỗi**: `/usr/libexec/dde-first-run` thuộc `deepin-default-settings` (còn cài) — giữ lại.
4. Pattern `rm -f` của builder còn chứa `deepin-home` dù gói này được giữ — đã bỏ để không xoá nhầm launcher của app còn dùng.

**Đã sửa:**
- Thêm `iso-builder/assets/clean_launcher_arrangement.py`: lọc đúng các desktop ID đã gỡ khỏi các dòng `pageItems`, giữ nguyên thứ tự và mọi dòng khác, idempotent.
- Builder gọi script sau khi purge và `rm -rf "$ROOTFS/etc/skel/.config/SogouPY"`.
- Tests: `test_debloat_leftovers.py` **9 test** (fixture thật đúng là bẩn, gỡ 21 mục, giữ 12 app hợp lệ đúng thứ tự, dòng khác không đổi, idempotent, clean_file, thiếu file không lỗi, wiring builder, pattern không chứa deepin-home). Tổng iso-builder = **219** test (1 skip).

**Kiểm trong ISO mới `50843771751` (SHA `01829d54…`, 5.072.191.488 B):**
- Log CI: `launcher arrangement: removed 21 stale entries from item-arrangement.ini`; `debloat: xong (11353 MB -> 10082 MB)`.
- Trích từ ISO: `item-arrangement.ini` còn **971 bytes** (trước 1498); 0/25 ID đã gỡ còn sót; 12/12 ID giữ lại còn đủ; `SogouPY` không còn; 1866 gói; `deepin-home` còn.
- Boot live ISO mới: Store tự mở; mở launcher thấy app; ảnh `audit-final-boot.png`, `audit-final-launcher.png`; VM demo đang chạy ISO này (tunnel 200).

**Phát hiện thêm (chưa sửa, ghi để làm tiếp):**
- Deepin còn cài sẵn 3 app **Linglong** ngoài dpkg: `deepin-mail`, `dde-calendar`, `org.deepin.browser` với 6 layer trong `/var/lib/linglong/layers` (~2.9 GB uncompressed: browser 310 MB, mail 53 MB, calendar 13 MB, runtime webengine 881 MB, runtime dtk 616 MB, base 1013 MB). Launcher vẫn hiện **Mail / Lịch / Bộ duyệt Web** (Linglong) dù đã gỡ App Store/Debian apps. Muốn debloat tiếp cần test kỹ vì đây là định dạng app riêng Linglong; không nằm trong lần sửa này.
- Các hạng mục lớn khác chưa đụng: ~8 bộ theme Deepin (~400 MB), kernel 6.12.20 + headers (~490 MB), wallpapers non-free 45 MB.
