# TrueOS — Hệ Điều Hành Học Tập & Lập Trình Hiện Đại (Powered by Deepin)

<p align="center">
  <img src="edu-store-web/public/trueos-logo.png" alt="TrueOS Logo" width="220" />
</p>

<p align="center">
  <strong>TrueOS Powered by Deepin</strong> · Google Sans Typography · Eye-Care Dark Mode · TrueCode IDE · Zero-Terminal <code>.exe</code> Runner
</p>

---

**TrueOS** là hệ điều hành mở được tùy biến chuyên sâu trên nền tảng **Deepin OS 23.1 Community (DDE)**, thiết kế hiện đại, thân thiện với học sinh – sinh viên Việt Nam và tối ưu hóa triệt để cho phần cứng phổ thông (**Intel Core i3-7100 | 4GB DDR4 RAM | 1TB SATA HDD**).

## Điểm nổi bật của TrueOS v1.0

1. **Giao diện DDE Eye-Care Dark Mode & Phông chữ Google Sans toàn hệ thống**:
   - Đồng bộ bộ phông **`Google Sans`** và **`Google Sans Code`** từ giao diện hệ thống, trình duyệt đến IDE lập trình.
   - Tông tối dịu mắt (`#17181b` / `#2ca7f8` / `#00c9bc`), **tắt hoàn toàn `backdrop-filter: blur` và OpenGL compositing nặng** (`XRender` + tự động nhận diện máy ảo QEMU/VirtualBox/VMware để tránh lỗi màn hình đen).
   - Màn hình khởi động **Plymouth Loading Screen động** với hiệu ứng xuất hiện Logo **TrueOS** tách nền trong suốt cùng dòng ghi nhận **`TrueOS Powered by Deepin`**.
   - **100% chuẩn Tiếng Việt (`vi_VN.UTF-8` + Fcitx5 Unikey)** ngay từ menu Boot GRUB/ISOLINUX và trình cài đặt `deepin-installer` (loại bỏ hoàn toàn chữ tiếng Trung mặc định).
2. **TrueOS Store (`:8090`) & TrueCode IDE (`/desktop#ide`)**:
   - Kho phần mềm **TrueOS Store** gồm **16 ứng dụng học tập & lập trình chọn lọc** (`wine_exe` & `Linux APT`), bộ cài nhanh theo tổ hợp môn, xuất kịch bản `.sh` cho phòng máy.
   - Tích hợp **TrueCode IDE** chạy thử trực tiếp **Python 3** (sandbox cô lập `-I`, giới hạn thời gian an toàn) và xem trước **HTML/CSS** tức thì.
3. **Trình chạy `.exe` Zero-Terminal (`crates/edu-exe-runner`)**:
   - Cô lập từng ứng dụng Windows vào Wine prefix riêng (`--low-ram`, `WINEDEBUG=-all`, `MESA_GLSL_CACHE_DISABLE=1`), ghi file `.desktop` **idempotent** bảo vệ tuổi thọ ổ cứng HDD 1TB.
4. **Bộ bảo vệ phiên học (`crates/focus-guard`)**:
   - Quản lý phiên tập trung theo môn học với cơ chế **`log_cooldown_secs = 30`** và xoay vòng nhật ký **`256 KiB`**.

---

## Danh sách tính năng đã hoàn thiện

Xem [FEATURES.md](FEATURES.md) — 41 tính năng đã làm, kèm bằng chứng (test tự động, CI, và các lần
chạy trên máy thật) và danh sách giới hạn đã biết. Nhật ký chi tiết theo phiên ở
[WORK_LOG.md](WORK_LOG.md).

## Cấu trúc thư mục

```text
TrueOS/
├── Cargo.toml                           # Rust workspace (opt-level="z", LTO)
├── config/focus_policy.toml             # Luật whitelist/blacklist & cooldown bảo vệ HDD
├── crates/
│   ├── edu-exe-runner/                  # Rust CLI/lib chạy .exe cô lập Wine (--low-ram)
│   └── focus-guard/                     # Rust CLI/lib bảo vệ phiên tập trung
├── desktop-deepin/
│   └── apply_eduos_on_deepin.sh         # Script áp dụng cấu hình TrueOS trên Deepin 23.1
├── desktop-winlike/
│   ├── desktop-shell/eduos_desktop_preview.html  # Mô phỏng TrueOS Desktop + Boot Splash + TrueCode IDE
│   ├── profiles/hardware_i3_4gb_hdd.toml
│   └── scripts/                         # optimize_lab_hardware.sh
├── edu-store-web/                       # TrueOS Store + TrueCode IDE Backend (:8090)
│   ├── data/catalog.json                # 16 ứng dụng học tập & lập trình
│   ├── public/                          # index.html, store.js, fonts/GoogleSans*, trueos-logo.png
│   └── server.py                        # HTTP server độc lập + tự kiểm tra (--check)
├── demo-kit/                            # File .desktop & bộ cài mẫu GeoGebra_VN_Setup.exe
└── iso-builder/                         # Pipeline đóng gói TrueOS-v1.0-amd64.iso & QEMU/noVNC
```

---

## Chạy kiểm thử & Trải nghiệm nhanh

1. **Kiểm thử Rust Workspace & Web Service:**
   ```powershell
   cargo test --workspace
   python edu-store-web/server.py --check
   ```
2. **Mở TrueOS Store, TrueCode IDE & Màn hình TrueOS Desktop (kèm hiệu ứng Loading Screen):**
   ```powershell
   python edu-store-web/server.py --port 8090
   ```
   - **TrueOS Store**: `http://127.0.0.1:8090/`
   - **TrueOS Desktop & Loading Screen**: `http://127.0.0.1:8090/desktop`
   - **TrueCode IDE**: `http://127.0.0.1:8090/desktop#ide`
3. **Khởi chạy Live ISO trên QEMU + noVNC (`-vga vmware`):**
   ```powershell
   powershell -ExecutionPolicy Bypass -File iso-builder/scripts/start_novnc_vm.ps1 -IsoPath D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso
   ```
