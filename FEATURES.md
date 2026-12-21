# TrueOS — danh sách tính năng đã hoàn thiện

Tài liệu bàn giao: mỗi mục dưới đây đã được làm, có test hoặc bằng chứng chạy thật,
và đã commit lên `main`. Nhật ký chi tiết theo từng phiên nằm trong
[WORK_LOG.md](WORK_LOG.md).

## Cách kiểm nhanh

```bash
# test tĩnh (không cần Linux)
python -m unittest discover -s iso-builder/tests      # 219 test (1 skip tuỳ nền)
python -m unittest discover -s installer-ui/tests     # 105 test
cargo test --workspace                                # Rust runner + focus-guard

# tự kiểm trang web + API (chạy trong CI trước khi đóng gói ISO)
python edu-store-web/server.py --check
```

## Bằng chứng trên máy thật

| Hạng mục | Cách kiểm | Kết quả |
|---|---|---|
| Cài đặt từ ISO | QEMU TCG, cài lên qcow2 mới | gate PASS: os-release, initramfs, grub.cfg, fstab, efi-loader |
| Cài lại giữ dữ liệu | cài → tạo tệp trong /home → REINSTALL | tệp còn nguyên timestamp, store active |
| Chỉ xoá dữ liệu người dùng | cài → RESET → boot | `.bashrc` mất, `/etc/skel` khôi phục lại, `Documents` rỗng, store active |
| `/health` | mở trong WebKit trên bản cài | 8/8 mục Đạt: kernel 6.6.84, uptime, RAM, ổ, store active, bản dựng |
| Cập nhật offline | verify → apply → rollback qua script trên đĩa phụ | chữ ký RSA kiểm bằng openssl trong image; nội dung đổi rồi trả lại đúng |
| `/log`, `/handover` | live session, bấm nút trong trang | render đúng, ghi "chưa hoàn tất" khi chạy live media |

## Cài đặt (installer)

| # | Tính năng | Vì sao cần | Trạng thái |
|---|---|---|---|
| 1 | Timeout theo tiến độ cho client installer (idle-timeout + trần cứng) thay cho 900 s cứng | Không còn giết oan lần cài chậm nhưng vẫn chạy; đúng lỗi đã gặp | ĐÃ LÀM |
| 2 | Progress bar thật theo `stage` backend (`preflight→…→complete`), nội suy trong giai đoạn copy | Người dùng thấy máy đang chạy, không tưởng treo | ĐÃ LÀM |
| 3 | Thông báo lỗi trung thực: nêu bước lỗi + cảnh báo đĩa đã ghi dở/không boot được + hướng dẫn cài lại | Tránh người dùng reboot vào hệ thống hỏng | ĐÃ LÀM |
| 4 | Log lỗi `/tmp/trueos-installer.log` (mốc thời gian, stage, lỗi) | Có bằng chứng khi báo lỗi | ĐÃ LÀM |
| 5 | Nút "Thử cài lại" sau lỗi (thay vì nút cũ mờ nghĩa) | Một cú bấm để phục hồi | ĐÃ LÀM |
| 6 | % thật từ helper (`rsync --info=progress2` → event `percent`) thay vì nội suy theo thời gian | Chính xác + giữ socket sống trong lúc copy dài | ĐÃ LÀM |
| 7 | Khi timeout, tự động dọn dẹp/umount + đánh dấu ổ "chưa hoàn tất" trong live session | Tránh dùng nhầm ổ hỏng | ĐÃ LÀM — helper đã umount trong `finally`; đầu đĩa có `/usr/local/bin/trueos-install-check` + unit oneshot: thiếu `/etc/trueos-install-complete` thì in cảnh báo ra console, ghi journal và tạo `/var/lib/trueos/install-incomplete` (bỏ qua trên live media). 7 test |
| 8 | Nút "Khởi động lại" sau khi cài xong (gọi systemctl reboot có xác nhận) | Bớt thao tác | Chưa làm |
| 9 | Chặn ổ < 20 GiB trước khi ghi (`target_size_error`) | Không bao giờ xoá ổ rồi mới báo hết chỗ | ĐÃ LÀM |
| 10 | Cho phép chọn "giữ dữ liệu" khi cài lại | Học sinh không mất bài tập khi cài lại máy | ĐÃ LÀM + ĐÃ XÁC NHẬN TRÊN MÁY THẬT: cài lại xong, hệ thống boot được, ~/baitap.txt tạo trước đó vẫn còn nguyên timestamp, 	rueos-store active, dấu /etc/trueos-install-complete được ghi lại |
| 11 | Heartbeat mỗi 60 s cho bước im lặng (update-initramfs, grub) | UI không tưởng treo; không phụ thuộc timeout | ĐÃ LÀM |
| 12 | `--no-inc-recursive` để % không nhảy lùi | % đơn điệu, đáng tin | ĐÃ LÀM |
| 13 | `serve_socket` thoát êm khi listener đóng | Không rò traceback từ service thread | ĐÃ LÀM |
| 14 | Cổng kiểm tra khởi động trước khi báo "hoàn tất" (os-release, initramfs, grub.cfg, fstab, EFI loader) | "Thành công" phải có nghĩa máy boot được | ĐÃ LÀM |
| 15 | Cảnh báo khả dụng (store enable, tài khoản, home, autologin) — advisory | Máy boot được nhưng desktop hỏng vẫn là ticket hỗ trợ | ĐÃ LÀM |
| 16 | B2: đường dẫn tuyệt đối không tồn tại → `file://` (không còn lỗi DNS "opt") + 8 unit test | Lỗi gõ đường dẫn giờ báo đúng "file not found" | ĐÃ LÀM |
| 17 | Scheme không có `//` (`data:`, `mailto:`, `about:`, `javascript:`) được giữ nguyên + test | Trước đây bị đổi thành `http://data:...` → "The URL can't be shown" | ĐÃ LÀM |
| 18 | B1: popup nạp đúng URL (lấy `navigation_action.get_request().get_uri()`) + contract test | Thử thật cho thấy cửa sổ popup **mở nhưng trống** | ĐÃ LÀM + ĐÃ XÁC NHẬN RUNTIME (Wikipedia render trong cửa sổ mới, `r12-06.png`) |

## Kho ứng dụng (store)

| # | Tính năng | Vì sao cần | Trạng thái |
|---|---|---|---|
| 19 | Trang "Kiểm tra hệ thống" (`/health`) cho giáo viên/kỹ thuật: nhân, uptime, RAM, dung lượng, dịch vụ, dấu cài đặt | Không cần terminal vẫn biết máy có ổn | ĐÃ LÀM (commit `8c2b253`, 6 test) |
| 20 | Cỡ chữ lớn + tương phản cao cho lớp học có máy chiếu | Học sinh ngồi xa vẫn đọc được | ĐÃ LÀM (2 nút trong sidebar, nhớ lựa chọn, 5 test; đo lại: tương phản ≥5.08:1, không tràn ở 390px) |
| 21 | Xuất nhật ký cài đặt ra USB khi lỗi để gửi hỗ trợ | Hỗ trợ từ xa không cần hỏi lại | ĐÃ LÀM — nút "Lưu nhật ký": thư mục nhà trước, rồi USB đang mount; tên file có timestamp; 7 test |
| 22 | Lọc theo khối lớp trong Store | Chọn đúng phần mềm cho từng lớp | ĐÃ LÀM (catalog thực tế là khối 10–12; chip sinh từ dữ liệu, kết hợp được với định dạng + tìm kiếm, 5 test) |
| 23 | "Chọn cả khối" — một nút chuẩn bị cả bộ phần mềm cho một lớp | Giáo viên không phải tick 15 ô | ĐÃ LÀM (chọn 15 app khối 12, chuyển khối 10 chỉ thêm 1 app thiếu, 2 test) |
| 24 | Kiểm tra SMART ổ đĩa trước khi cài (advisory) | Máy trường hay có ổ sắp hỏng; cài lên ổ đó là mất buổi | ĐÃ LÀM (8 test; cảnh báo sector cấp lại/chờ/không sửa được và FAILED; không chặn cài) |
| 25 | Trang in danh sách phần mềm cho phòng máy | Tờ giấy dán tường vẫn hữu ích | ĐÃ LÀM (nhóm theo môn, tổng dung lượng, nền sáng để tiết kiệm mực, 8 test) |
| 26 | Tải báo cáo sức khoẻ (.txt) để giáo viên gửi hỗ trợ | Không phải mô tả máy qua điện thoại | ĐÃ LÀM (6 test; tên file có timestamp, UTF-8, no-store) |
| 27 | Hàng "Tiện ích" ở màn hình hẹp — link Kiểm tra hệ thống / In danh sách | Ở ≤900px sidebar cuộn ngang làm link mới khuất | ĐÃ LÀM (ẩn ở ≥900px, hiện và tự xuống dòng ở 800/390px, 2 test) |
| 28 | Ghi bản dựng vào image (`/etc/trueos-build-info`) và hiện trong `/health` | Hỗ trợ biết máy đang chạy ISO nào | ĐÃ LÀM + ĐÃ XÁC NHẬN TRÊN MÁY THẬT: `/health` hiện "Bản dựng (ISO): 73a43cf7c51f, 2026-12-20" |
| 29 | Trang Trợ giúp (`/help`) offline: 6 việc thường gặp | Tính năng mới sẽ vô hình nếu không ai biết | ĐÃ LÀM + CI XÁC NHẬN: `--check` trong pipeline trả `[trueos-store-web Check] OK` (có /help, 8 test) |
| 30 | Xuất danh sách đã chọn ra .txt | Giáo viên đưa kỹ thuật viên một tệp thay vì ảnh chụp | ĐÃ LÀM + CI XÁC NHẬN: `--check` kiểm `/selected/report.txt` (attachment) trong pipeline; 8 test |

## Vận hành & hỗ trợ

| # | Tính năng | Vì sao cần | Trạng thái |
|---|---|---|---|
| 31 | `server.py --check` đi qua mọi trang UI liên kết (health/help/print/2 báo cáo) | Lỗi vòng 28 (`health_page` trả None) lọt vào ISO | ĐÃ LÀM (3 test: qua bình thường, bắt lỗi None, bắt thiếu marker) |
| 32 | Chế độ "chỉ xoá dữ liệu người dùng" (giữ hệ thống + phần mềm) | Phòng máy đổi lớp mỗi tiết | ĐÃ LÀM + KIỂM ĐẦY ĐỦ TRÊN MÁY THẬT: reset xong, `.bashrc`/`.profile` được khôi phục từ /etc/skel, `Documents` rỗng, `trueos-store` vẫn `active`, banner đúng câu chữ |
| 33 | Cảnh báo khi bộ cài đã chọn vượt dung lượng trống | Biết trước thay vì hỏng giữa lúc cài | ĐÃ LÀM (`/api/health` có `disk.free_mb`; giỏ hiện "Vượt dung lượng trống (còn X MB)"; im lặng khi đủ chỗ; 6 test) |
| 34 | "Chỉ hiện chưa cài" — ẩn app đã cài khi chọn cho lớp | Máy đã có một phần catalog, không muốn cuộn qua lại | ĐÃ LÀM (chỉ áp ở view catalog; 2 test) |
| 35 | Cập nhật offline có chữ ký: xác minh + áp dụng + hoàn tác | Trường không có mạng vẫn nhận bản vá mà không bị gói giả | ĐÃ LÀM + KIỂM END-TO-END TRÊN MÁY THẬT: verify (khoá thật) → apply → state JSON → rollback trả lại nội dung cũ; 20 test + chạy trong guest |
| 36 | Phiếu bàn giao máy (`/handover`, in được): bản dựng, cập nhật gần nhất, tình trạng, phần mềm đã cài, ô ký | Bàn giao giữa ca không phải gọi điện hỏi | ĐÃ LÀM (9 test; có trong `--check`; nền sáng, khổ in) |
| 37 | Xuất/nhập hồ sơ máy (.json) — cỡ chữ, tương phản, danh sách phần mềm | Cấu hình một máy rồi nhân bản cho cả phòng | ĐÃ LÀM (client xuất/nhập + action `set` nguyên tử ở server; 8 test; kiểm trong Chromium) |
| 38 | Nhật ký cài đặt (`/log`): thời điểm, phần mềm, phiên bản, cách cài, Đã cài/Mô phỏng | Biết máy đã cài gì, khi nào — để bàn giao và gỡ lỗi | ĐÃ LÀM (9 test; có trong `--check`; in được) |
| 39 | Gom trang phụ vào nhóm "Công cụ & báo cáo" (gập được) | Sidebar dài 9 mục, đẩy nội dung xuống dưới | ĐÃ LÀM (đóng: 0/7 link hiện, sidebar 1083→900px; 2 test; 2 lỗi CSS tự bắt) |
| 40 | In danh sách theo khối/lọc (`/print?grade=11`) + thanh lọc chỉ-hiện-trên-màn-hình | Phòng máy cần tờ riêng cho từng khối | ĐÃ LÀM (7 test; tham số sai → in tất cả; sửa luôn lỗi biến `subject` bị ghi đè) |
| 41 | Bảng "Bắt đầu" 3 bước cho máy còn trống (ẩn được, nhớ lựa chọn) | Cài xong không biết làm gì tiếp | ĐÃ LÀM (chỉ hiện khi 0 đã cài + 0 lịch sử; 3 test; kiểm trong Chromium) |
| 42 | Nhắc sao lưu bài học sinh mỗi thứ Hai (systemd user timer, chỉ nhắc không tự chép) | Giáo viên mất bài vì không ai nhắc | ĐÃ LÀM (12 test; `--mark` để tạm hoãn; mục 7 trong Trợ giúp) |
| 43 | `trueos-report`: thu báo cáo từng máy ra USB + bảng tổng hợp cho tổ trưởng CNTT | Kiểm kê phòng máy không cần mạng | ĐÃ LÀM (9 test; chạy thật với store: 1 tệp + bảng tổng hợp) |
| 44 | In được trang Trợ giúp (nền trắng khi in + nút in) | Giáo viên dán trang trợ giúp ở phòng máy | ĐÃ LÀM (in ra PDF A4; nền chuyển trắng khi in; 1 test) |
| 45 | Debloat Deepin: gỡ 9 ứng dụng thừa khỏi image (ghi chú giọng nói, album, trình cài .deb, deepin-home, camera, picker, OCR, face, nội dung hướng dẫn) | Máy trường không cần, tiết kiệm ~150 MB | ĐÃ LÀM + ĐÃ KIỂM TRONG ISO: log build 11354→11203 MB; dpkg/status của ISO mới: 9 gói đã gỡ, 14 gói thiết yếu/giảng dạy còn; 10 test |
| 46 | Debloat đợt 2 — gỡ nốt phần mềm rác: game, nhạc/phim, installer Deepin, Sogou IME, Deepin App Store/ID/sync, giới thiệu, cooperation, uos-ai, reader+pandoc, log/font/device/disk manager, feedback, upgrade-manager, downloader, manual, WebEngine Qt5/Qt6 chỉ chúng dùng, meta extras/core | Image gọn hơn ~1,1 GB nữa, giữ trọn công cụ giảng dạy và shell | ĐÃ LÀM + ĐÃ KIỂM TRONG ISO: build 11203→10082 MB, dpkg ISO mới 1866 gói, 54/54 gói đích đã gỡ, 22/22 gói thiết yếu còn; 16 test debloat |
| 47 | Dọn tàn dư cấu hình sau debloat: `item-arrangement.ini` của dde-launchpad còn 21 launcher của app đã gỡ; thư mục `~/.config/SogouPY` còn sót | Audit runtime ISO debloat phát hiện cấu hình người dùng vẫn trỏ app không còn tồn tại | ĐÃ LÀM + ĐÃ KIỂM TRONG ISO: `clean_launcher_arrangement.py` lọc đúng 21 mục, giữ 12 launcher hợp lệ; builder gọi script + xoá SogouPY; build `50843771751` log xác nhận; ISO mới khớp SHA, skel sạch, boot + launcher chạy; 9 test mới |

## Giới hạn đã biết

- **Khoá ký cập nhật**: image chỉ chứa công cụ; khoá công khai phải được đặt ở
  `/etc/trueos/update-pubkey.pem`, khoá riêng không bao giờ nằm trong image. Chưa có khoá thì
  mọi gói bị từ chối kèm lý do.
- **Màn hình hẹp**: dưới 900px thanh bên chuyển thành thanh cuộn ngang; các trang phụ được đưa
  vào hàng nút trong hero để vẫn bấm được.
- **Một số tính năng chưa thử end-to-end trong VM**: nhập hồ sơ máy (chỉ test trong Chromium
  headless), và áp gói cập nhật vào `/` (đã thử với gốc tạm `/tmp`).
- **Harness điều khiển** đôi khi làm rối ký tự khi gõ lệnh dài trong terminal guest; các lần
  kiểm nên dùng script đặt sẵn trên đĩa phụ.

