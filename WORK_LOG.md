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
