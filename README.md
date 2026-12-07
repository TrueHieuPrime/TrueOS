# TrueEdu OS – Hệ Điều Hành Học Tập Tích Hợp AI, Kho Cập Nhật & Chạy `.exe` Zero-Terminal

**Dự án tham gia cuộc thi SV-STARTUP cấp trường – Trường THPT Xuân Phương (2026)**

**TrueEdu OS** là hệ điều hành học tập chuyên biệt trên nền Linux (Debian 12 Bookworm + XFCE), tích hợp sẵn:
1. **TrueEdu Hub (`web-portal/trueedu_hub.py`) — Trang web mặc định của trình duyệt**:
   - **Kho Phần Mềm Học Tập & Cập Nhật Tự Động**: 14 ứng dụng học tập chọn lọc (`GeoGebra`, `Thonny`, `Anki`, `Stellarium`, `LibreOffice`, `Casio fx-580VN X`, `PhET VN`, `ChemDraw`, ...), kiểm tra phiên bản mới (offline hoặc từ feed JSON trường học), cập nhật 1 chạm và cho phép thêm ứng dụng mới.
   - **Studio Tùy Biến Sâu (Deep Customizer)**: Đổi giao diện tức thì (`Midnight`, `Daylight`, `Eye-Care Sepia`, `High-Contrast`), bộ lọc ánh sáng xanh bảo vệ mắt, cỡ chữ, Pomodoro, lối tắt học tập, chỉnh sửa trực tiếp `config/focus_policy.toml` với 3 preset (`strict_thpt`, `balanced`, `stem_dev`), tinh chỉnh Wine (`win10`/`win11`/`win7`, DPI, `vi_VN.UTF-8`) và Export/Import profile JSON.
2. **Trình chạy `.exe` Zero-Terminal (`crates/trueedu-exe-runner`)**: Cô lập từng phần mềm Windows vào Wine prefix riêng (`~/.local/share/trueedu/prefixes/<app_slug>/`), tự cấu hình tiếng Việt (`vi_VN.UTF-8`), chặn path traversal và tạo shortcut `.desktop` một chạm.
3. **Bộ bảo vệ phiên học (`crates/trueedu-focus-guard`)**: Quản lý phiên học (`start`, `status`, `stop`, `check-target`, `logs`), luật whitelist ưu tiên hơn blacklist, ghi log JSONL có timestamp.
4. **Build Live ISO & Test trên Oracle VM VirtualBox (`iso-builder/` + `.github/workflows/`)**: Tự động đóng gói `TrueEdu-OS-v1.0-amd64.iso` (Debian 12 + XFCE + Firefox ESR trỏ mặc định về TrueEdu Hub + Wine64 + Python3 + Rust binaries) qua GitHub Actions và tạo VM `TrueEdu-OS-Test` bằng PowerShell.

---

## Cấu trúc thư mục

```text
trueedu-os/
├── Cargo.toml                           # Rust workspace
├── config/
│   ├── focus_policy.toml                # Luật whitelist/blacklist Focus Guard
│   ├── study_apps_catalog.json          # Danh mục 14 phần mềm học tập & cập nhật
│   └── trueedu_profile.json             # Hồ sơ tùy biến sâu mặc định
├── crates/
│   ├── trueedu-exe-runner/              # Rust CLI/lib chạy .exe cô lập Wine prefix
│   └── trueedu-focus-guard/             # Rust CLI/lib bảo vệ phiên học & log JSONL
├── web-portal/
│   ├── trueedu_hub.py                   # Cổng web mặc định TrueEdu Hub (Python stdlib)
│   └── trueedu-apply-profile.sh         # Đồng bộ profile lên XFCE & Wine trên Linux
├── ai-kaggle/
│   ├── data/trueedu_vn_dataset.json     # 600 mẫu tiếng Việt (Intent 6 lớp & Focus 2 lớp)
│   ├── scripts/benchmark_model.py       # Benchmark Edge CPU
│   ├── kaggle/                          # Notebook Kaggle T4 GPU (PhoBERT-v2 vs TF-IDF)
│   └── artifacts/                       # benchmark_summary.json, report, biểu đồ
├── demo-kit/
│   ├── assets/sample_app/GeoGebra_VN_Setup.exe
│   ├── desktop/                         # Mẫu .desktop tích hợp trình quản lý tệp
│   └── scripts/                         # trueedu_assistant.py, run_demo.sh, run_demo.ps1
├── iso-builder/
│   ├── build_in_container.sh            # Script live-build Debian 12 trong Docker
│   ├── build_iso_linux.sh               # Wrapper chạy cục bộ trên Linux
│   └── scripts/create_vbox_vm.ps1       # Tự động tạo VM Oracle VM VirtualBox
└── .github/workflows/build-trueedu-iso.yml
```

---

## Lệnh nhanh trên Windows & Linux

- **Kiểm thử Rust & Demo 3 bước**:
  ```powershell
  cargo test --workspace
  powershell -ExecutionPolicy Bypass -File demo-kit\scripts\run_demo.ps1 -Fast
  ```
- **Mở TrueEdu Hub (Trang mặc định + Kho cập nhật + Studio Tùy Biến Sâu)**:
  ```powershell
  python web-portal\trueedu_hub.py --open
  ```
- **Cấu hình VM Oracle VM VirtualBox từ ISO đã tải về `D:\TrueEdu-ISO\TrueEdu-OS-v1.0-amd64.iso`**:
  ```powershell
  powershell -ExecutionPolicy Bypass -File iso-builder\scripts\create_vbox_vm.ps1
  ```
