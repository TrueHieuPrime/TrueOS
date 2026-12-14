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
