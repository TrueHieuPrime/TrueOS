# NHIỆM VỤ — TrueOS: Trình duyệt + Công cụ học tập + Wallpaper + Logo Boot

## CHẨN ĐOÁN ĐÃ XÁC MINH (đừng chẩn đoán lại)

Build CI run `48068226711` **thành công** nhưng bước cài gói **thất bại hoàn toàn**:

```
E: lstat /lastore/override/desktop2uaid: no such file or directory
ln: failed to access '/var/cache/apt/pkgcache.bin': No such file or directory
Installing browser packages: chromium firefox firefox-esr org.deepin.browser
E: Package 'chromium' has no installation candidate
E: Package 'firefox' has no installation candidate
E: Package 'firefox-esr' has no installation candidate
Installing study tools: galculator geany g++ python3-tk gtk2-engines-pixbuf xdg-utils
E: Package 'galculator' has no installation candidate
E: Package 'geany' has no installation candidate
```

**Nguyên nhân:** hook `lastore` của Deepin làm `apt-get update` fail → không có candidate nào.
ISO kết quả **nhỏ hơn** base 10 MB (5,549,064,192 vs 5,559,128,064) → xác nhận không cài được gì.

## SỰ THẬT QUAN TRỌNG

Inventory SquashFS của ISO mới (đọc trực tiếp bằng bộ đọc v4 đã kiểm chứng 350,250 inode):

**ĐÃ CÓ SẴN TRONG ISO (không cần cài):**
- `libwebkit2gtk-4.1` — có (probe `webkit2gtk` PRESENT)
- `libqt6webenginewidgets6` — có (probe `webengine` PRESENT)
- `deepin-calculator` 6.0.1, `deepin-editor`, `deepin-reader`
- LibreOffice 24.2 đầy đủ (Writer/Calc/Impress/Math) + `libreoffice-l10n-vi`
- `gcc-13`, `python3.12`, `python3-gi` (theo handover)
- **Wallpaper ĐÃ ĐÚNG 3 đường dẫn** (243,681 bytes mỗi cái):
  - `/usr/share/backgrounds/deepin/desktop.jpg`
  - `/usr/share/backgrounds/default_background.jpg`
  - `/usr/share/wallpapers/deepin/desktop.jpg`
  - `trueos-default.png` (2,516,368 bytes)
- **Desktop icon ĐÃ CÓ** trong `/etc/skel/Desktop/`:
  `Trinh_Duyet_Web.desktop`, `May_Tinh_Khoa_Hoc.desktop`, `TrueOS-Store.desktop`,
  `TrueCode-IDE.desktop`, `Focus-Guard.desktop`, `LibreOffice-Writer.desktop`,
  `LibreOffice-Math.desktop`, `Thong_Tin_TrueOS.txt`, `GeoGebra_VN_Setup.exe`

**CHƯA CÓ (cần làm):**
- Trình duyệt thực sự chạy được (không cài được qua apt)
- Cấu hình DDE để **wallpaper hiện thật** trên desktop (file có nhưng DDE không đọc)
- Logo boot Plymouth hiện thật

## KẾT LUẬN CHIẾN LƯỢC

Không dựa vào apt nữa. Dùng **thứ đã có trong ISO**:
1. Trình duyệt → viết bằng **Python GTK + WebKit2** (libwebkit2gtk-4.1 đã có sẵn)
2. Wallpaper → **seed dconf/GVariant trực tiếp** vào `/etc/skel` + `/etc/dconf/db`
3. Logo boot → kiểm tra plymouth theme đã nhúng trong initrd chưa

---

## PHÂN CÔNG

### AGENT A (ZCode — Orchestrator)
- Sở hữu `iso-builder/build_deepin_iso.sh`
- Viết trình duyệt WebKit2 Python
- Sửa bước 5.10: bỏ apt làm yếu tố sống còn, thêm fallback
- Seed dconf wallpaper
- Build + verify

### AGENT B (Antigravity)
- Sở hữu `desktop-winlike/`, `edu-store-web/`
- Kiểm tra `.desktop` entries trỏ đúng Exec
- Đảm bảo icon desktop hiện trên DDE (DDE dùng `dde-launchpad`/desktop files)
- Không sờ `build_deepin_iso.sh`

### AGENT C (GitHub Copilot)
- Chuyên trách **Python WebKit2 browser** — viết + test độc lập
- File: `iso-builder/assets/trueos-browser.py` (tạo mới)
- Phải chạy được với `python3 -c "import gi; gi.require_version('WebKit2','4.1')"`
- Không sờ file khác

### AGENT D (ZCode — worker, QEMU)
- Kiểm chứng trong VM đang chạy
- Chụp màn hình chứng minh wallpaper/công cụ hiện thật

---

## TIÊU CHÍ NGHIỆM THU

Trong VM boot từ ISO mới:
1. Desktop hiện **wallpaper TrueOS** (ảnh xanh đậm, không phải ảnh cá heo Deepin mặc định)
2. Bấm icon **Trình duyệt Web** → mở được, vào được `http://127.0.0.1:8090/`
3. Bấm icon **Máy tính Khoa học** → mở `deepin-calculator`
4. Boot có **logo TrueOS** thay vì logo Deepin
5. `/etc/skel/Desktop` có đủ icon
