# EduOS Desktop (`desktop-winlike`)

Giao diện desktop phong cách Windows 10/11 quen thuộc cho học sinh THPT trên phòng máy tin học, loại bỏ hoàn toàn việc phải mở Terminal khi sử dụng hằng ngày (**Zero-Terminal**), đồng thời tối ưu triệt để cho cấu hình phần cứng thực tế:

- **CPU:** Intel Core i3-7100 (2 nhân / 4 luồng)
- **RAM:** 4GB DDR4
- **Ổ cứng:** 1TB SATA HDD

## Các quyết định tối ưu phần cứng yếu

1. **Giao diện Fluent nhưng không Blur diện rộng:**
   - Dùng `Fluent-gtk-theme` với biến thể `--tweaks solid round` (`Fluent-round-Light-compact` mặc định, có `Fluent-round-Dark-compact`), icon `Papirus`, con trỏ `Bibata-Modern-Classic`, font `Roboto 10`.
   - Tắt hiệu ứng mờ toàn màn hình (`use_compositing=false` trong `xfwm4.xml`, không dùng `backdrop-filter: blur(...)` trong web shell) để giảm tải GPU tích hợp Intel HD 630 và tiết kiệm RAM.

2. **Thao tác chuẩn Windows cho học sinh:**
   - Thanh Taskbar cố định ở cạnh dưới (`44px`), có nút **Start / Tìm kiếm** (`whiskermenu`), ghim sẵn **Edu Store**, **Trình quản lý tệp**, **Trình duyệt học tập**, **Focus Guard**, khay hệ thống (âm thanh, mạng, bộ gõ tiếng Việt `ibus-unikey`) và đồng hồ 2 dòng ở góc phải.
   - Nút cửa sổ đặt ở góc phải chuẩn Windows (`Thu nhỏ | Phóng to | Đóng` — `button_layout=O|HMC`), hỗ trợ kéo thả bám cạnh trái/phải (`tile_on_move=true`).

3. **Giảm ghi file nhỏ rời rạc trên HDD 1TB & giữ RAM thấp:**
   - Kích hoạt nén RAM **zram (`zstd`, 50% RAM ~ 2GB swap trong RAM)** và giảm `vm.swappiness=15` để hạn chế tráo trang lên đĩa từ chậm.
   - Gom chu kỳ ghi đệm (`vm.dirty_writeback_centisecs=1500`) và đặt `systemd-journald` chạy ở chế độ `Storage=volatile` (`RuntimeMaxUse=32M`) nhằm giảm IOPS ghi log nền.
   - `focus-guard` mặc định bật cooldown ghi log (`30s`), chỉ ghi khi bị chặn (`log_only_blocked=true`) và xoay vòng ở `256 KiB`; `edu-exe-runner` mặc định bật `--low-ram` (`WINEDEBUG=-all`, tắt GLSL shader cache rải rác nhiều file nhỏ) và ghi metadata prefix/desktop theo kiểu idempotent.

## Cấu trúc thư mục

- [hardware_i3_4gb_hdd.toml](file:///C:/Users/RealTrueHieu/.gemini/antigravity/scratch/trueedu-os/desktop-winlike/profiles/hardware_i3_4gb_hdd.toml): Thông số định mức phần cứng và ngưỡng tối ưu.
- `configs/`: Cấu hình XFCE chuẩn Windows (`xfce4-panel.xml`, `xfwm4.xml`, `xsettings.xml`, `whiskermenu-1.rc`, `lightdm-gtk-greeter.conf`).
- `scripts/`:
  - `install_fluent_theme_linux.sh`: Cài đặt theme Fluent Solid + Papirus + cấu hình XFCE (`--dry-run` / `--apply`).
  - `optimize_lab_hardware.sh`: Áp dụng zram, sysctl HDD batching và journald volatile (`--dry-run` / `--apply`).
- `desktop-shell/eduos_desktop_preview.html`: Bản mô phỏng/preview tương tác trực tiếp trên trình duyệt (được phục vụ tại `/desktop` bởi `edu-store-web/server.py`).
