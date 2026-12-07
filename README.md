# EduOS – Hệ Điều Hành Học Tập Chuẩn Windows, Chạy `.exe` Zero-Terminal & Kho Phần Mềm Edu Store

**Dự án tham gia cuộc thi SV-STARTUP cấp trường – Trường THPT Xuân Phương (2026)**

**EduOS** là môi trường hệ điều hành học tập nhẹ trên nền Linux (Debian 12 Bookworm + XFCE tùy biến kiểu Windows), loại bỏ hoàn toàn thành phần AI nặng nề để tập trung tối đa cho tính ổn định, giao diện quen thuộc với học sinh và vận hành mượt mà trên phần cứng phòng tin học phổ thông (**Intel Core i3-7100 | 4GB DDR4 RAM | 1TB SATA HDD**).

## 4 Trụ Cột Kiến Trúc

1. **Giao diện chuẩn Windows tối ưu phần cứng yếu (`desktop-winlike/`)**:
   - Taskbar cố định ở cạnh dưới (`44px`), nút **Start / Tìm kiếm**, cửa sổ nút phải (`Thu nhỏ | Phóng to | Đóng`), kéo bám cạnh (Aero Snap).
   - Bộ theme **Fluent Solid (`Fluent-round-Light-compact` / `--tweaks solid round`) + Papirus Icons + Bibata Cursor + Roboto 10**, **tắt hoàn toàn compositor và hiệu ứng blur diện rộng** để Intel HD 630 chạy mượt và nhẹ RAM.
   - Tối ưu 1TB HDD & 4GB RAM (`zram zstd 50%`, `vm.swappiness=15`, `dirty_writeback_centisecs=1500`, `journald Storage=volatile 32MB`).
2. **Kho Phần Mềm Học Tập Độc Lập (`edu-store-web/`)**:
   - Ứng dụng web chạy độc lập (`python edu-store-web/server.py`, mặc định cổng `8090`, không cần thư viện ngoài).
   - Duyệt **16 phần mềm học tập chọn lọc** theo 5 nhóm môn (`Toán học`, `Vật lý & Hóa học`, `Tin học & Lập trình`, `Tiếng Anh & Ghi nhớ`, `Văn phòng & Ôn thi`), tìm kiếm tức thì, lọc định dạng `wine_exe` (`.exe`) và `apt` (`Linux APT`), xem chi tiết từng phần mềm, chọn hàng loạt & xuất script cài đặt, đồng thời tích hợp trang mô phỏng **`/desktop` (`EduOS Desktop Preview`)**.
3. **Trình chạy `.exe` Zero-Terminal (`crates/edu-exe-runner`)**:
   - Chạy từng phần mềm Windows vào Wine prefix cô lập riêng (`~/.local/share/eduos/prefixes/<app_slug>/`), tự cấu hình tiếng Việt (`vi_VN.UTF-8`), chặn path traversal.
   - Mặc định bật chế độ **`--low-ram`** (`WINEDEBUG=-all`, `MESA_GLSL_CACHE_DISABLE=1`, `WINE_LARGE_ADDRESS_AWARE=0`, `EDUOS_LOW_RAM=1`) và ghi **idempotent** file `.desktop` + metadata prefix để tránh ghi file nhỏ trùng lặp lên HDD.
4. **Bộ bảo vệ phiên học (`crates/focus-guard`)**:
   - Quản lý phiên học (`start`, `status`, `stop`, `check-target`, `logs`) với danh sách chặn/cho phép từ `config/focus_policy.toml`.
   - Tích hợp **`log_cooldown_secs = 30`**, **`log_only_blocked`** (`--log-blocks-only`) và xoay vòng file log tối đa **`262144` bytes (256 KiB)** để bảo vệ ổ HDD 1TB.

---

## Cấu trúc thư mục

```text
eduos/
├── Cargo.toml                           # Rust workspace + release size profile (opt-level="z", LTO)
├── config/
│   └── focus_policy.toml                # Luật whitelist/blacklist & ngưỡng cooldown bảo vệ HDD
├── crates/
│   ├── edu-exe-runner/                  # Rust CLI/lib chạy .exe cô lập Wine (--low-ram, idempotent HDD)
│   └── focus-guard/                     # Rust CLI/lib bảo vệ phiên học (cooldown + xoay log 256 KiB)
├── desktop-winlike/
│   ├── configs/                         # xfce4-panel.xml, xfwm4.xml (O|HMC, no compositor), xsettings.xml, whiskermenu-1.rc
│   ├── desktop-shell/eduos_desktop_preview.html
│   ├── profiles/hardware_i3_4gb_hdd.toml
│   └── scripts/                         # install_fluent_theme_linux.sh, optimize_lab_hardware.sh
├── edu-store-web/                       # Ứng dụng Web App Store độc lập + API kết nối Rust CLI
│   ├── data/catalog.json                # 16 phần mềm học tập chọn lọc
│   ├── public/                          # index.html, app.js, styles.css (Solid Fluent, Zero-Blur)
│   └── server.py                        # HTTP server + chế độ tự kiểm tra (--check)
├── demo-kit/
│   ├── assets/sample_app/GeoGebra_VN_Setup.exe
│   └── desktop/                         # edu-store.desktop, eduos-exe-handler.desktop, eduos-focus-guard.desktop
├── scripts/
│   ├── run_demo.sh                      # Demo 3 bước trên Linux / macOS
│   └── run_demo.ps1                     # Demo 3 bước trên Windows PowerShell
└── iso-builder/                         # Đóng gói Debian 12 Live ISO qua Docker / GitHub Actions
```

---

## Cách chạy kiểm thử & Demo bản đầy đủ

1. **Chạy toàn bộ Unit Test & Integration Test (Rust):**
   ```powershell
   cargo check --workspace --all-targets
   cargo test --workspace
   ```

2. **Chạy Demo 3 bước nối tiếp (`Focus Guard` -> `edu-exe-runner` -> `Edu Store & Tối ưu HDD`):**
   - Trên Windows:
     ```powershell
     powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1 -Fast
     ```
   - Trên Linux:
     ```bash
     bash scripts/run_demo.sh --fast
     ```

3. **Mở Kho Phần Mềm (`Edu Store`) & Giao diện Windows Preview (`EduOS Desktop`):**
   ```powershell
   python edu-store-web\server.py --port 8090
   ```
   - Kho phần mềm **Edu Store**: [http://127.0.0.1:8090/](http://127.0.0.1:8090/)
   - Mô phỏng **EduOS Desktop chuẩn Windows**: [http://127.0.0.1:8090/desktop](http://127.0.0.1:8090/desktop)
