# DESIGN_PLAN.md — EduOS Fluent 2 Solid (Zero-Blur)

> **Môi trường đích:** Intel Core i3-7100 · 4GB DDR4 · 1TB SATA HDD · XFCE 4.18 · GTK3 · `use_compositing=false`
> **Nguyên tắc tuyệt đối:** KHÔNG `backdrop-filter`, KHÔNG blur compositor. Chỉ **solid elevation + 1px border sắc nét**. Mọi giá trị dưới đây là token chốt — SubAgent thi công đúng từng px, không tự sáng tạo.
> **Lưu ý:** Tôi không scrape được URL lúc này; để bật scraping, hãy vào Settings. Kế hoạch dựa trên corpus upstream đã cung cấp (Fluent-gtk `--tweaks solid`, Papirus, Fluent UI Tokens).

---

## 0. Cấu trúc thư mục thi công

```
eduos/
├─ desktop-winlike/
│  ├─ configs/
│  │  ├─ xfce4-panel.xml
│  │  ├─ xfwm4.xml
│  │  ├─ gtk.css            # override toàn cục (panel, whisker, thunar, greeter)
│  │  ├─ whisker-menu.xml
│  │  └─ lightdm-gtk-greeter.conf
│  └─ install.sh            # cp configs + set theme Fluent-solid + Papirus
├─ iso-builder/
│  └─ assets/generate_branding.py
├─ edu-store-web/
│  ├─ index.html
│  ├─ styles/tokens.css
│  ├─ styles/store.css
│  └─ js/store.js
└─ eduos_desktop_preview.html
```

Theme nền: `Fluent` build với `./install.sh -t blue -c standard -s standard --tweaks solid round`. Icon: `Papirus` (variant `Papirus` cho Light, `Papirus-Dark` cho Dark).

---

## 1. Token Fluent 2 Solid — Light (mặc định) & Dark

Đặt tại `edu-store-web/styles/tokens.css` và mirror sang `gtk.css` dạng `@define-color`.

### 1.1 Light Mode (phòng máy ban ngày)

| Token | Hex | Dùng cho |
|---|---|---|
| `--bg-mica-solid` | `#F3F3F3` | Nền desktop/panel approximation |
| `--bg-canvas` | `#FAFAFA` | Main canvas store |
| `--surface-card` | `#FFFFFF` | Card, list row |
| `--surface-card-hover` | `#F5F5F5` | Hover card |
| `--surface-elevated` | `#FFFFFF` | Dialog/Modal (kèm shadow) |
| `--surface-sidebar` | `#F7F7F7` | Sidebar danh mục |
| `--border-subtle` | `#E5E5E5` | Viền 1px phân tách |
| `--border-strong` | `#C8C8C8` | Viền focus/selected |
| `--text-primary` | `#1A1A1A` | Chữ chính |
| `--text-secondary` | `#5C5C5C` | Chữ phụ |
| `--text-disabled` | `#9E9E9E` | Disabled |
| `--accent` | `#0067C0` | Nút Start, CTA, link |
| `--accent-hover` | `#005BA8` | Hover accent |
| `--accent-pressed` | `#004E8F` | Pressed |
| `--on-accent` | `#FFFFFF` | Chữ trên accent |
| `--success` | `#0F7B0F` | Badge "Mượt" |
| `--warning` | `#9D5D00` | Badge RAM cao |
| `--danger` | `#C42B1C` | Xóa/nguy hiểm |
| `--shadow-1` | `0 1px 2px rgba(0,0,0,.08)` | Card |
| `--shadow-2` | `0 4px 12px rgba(0,0,0,.12)` | Dialog |
| `--shadow-3` | `0 8px 24px rgba(0,0,0,.16)` | Modal/Drawer |

### 1.2 Dark Mode

| Token | Hex |
|---|---|
| `--bg-mica-solid` | `#202020` |
| `--bg-canvas` | `#1A1A1A` |
| `--surface-card` | `#2B2B2B` |
| `--surface-card-hover` | `#333333` |
| `--surface-elevated` | `#2D2D2D` |
| `--surface-sidebar` | `#242424` |
| `--border-subtle` | `#3A3A3A` |
| `--border-strong` | `#565656` |
| `--text-primary` | `#F5F5F5` |
| `--text-secondary` | `#B0B0B0` |
| `--text-disabled` | `#6E6E6E` |
| `--accent` | `#4CC2FF` |
| `--accent-hover` | `#6FD0FF` |
| `--accent-pressed` | `#3AAEE8` |
| `--on-accent` | `#0A0A0A` |
| `--success` | `#6CCB5F` |
| `--warning` | `#FCE100` |
| `--danger` | `#FF99A4` |
| `--shadow-*` | `rgba(0,0,0,.45/.55/.65)` |

**Quy tắc:** Mica = hex đặc, không alpha. Elevation chỉ bằng `--shadow-*` + `--border-subtle`. Radius: card `8px`, dialog `10px`, pill `999px`, input `6px`.

---

## 2. Giải phẫu Desktop Win11 trên XFCE 4.18

### 2.1 Panel (`xfce4-panel.xml`)

- Vị trí: `bottom`, `size=46` (px), `length=100`, `autohide=0`, `background-style=0` (solid `#F3F3F3` / dark `#202020`), viền trên `1px solid var(--border-subtle)`.
- Thứ tự plugin (trái→phải): `launcher(Start)` · `launcher(Edu Store)` · `launcher(Thunar)` · `launcher(Firefox)` · `launcher(Focus Guard)` · `tasklist` · `separator(expand)` · `systray` · `clock` · `showdesktop`.
- Nút Start: 40×40px, icon 4 ô Fluent, nền `--accent`, radius `6px`, hover `--accent-hover`.
- Icon ghim: 32×32px, padding `7px`, hover pill `--surface-card-hover` radius `6px`.
- Clock: format `%H:%M` dòng 1 (14px semibold), `%d/%m/%Y` dòng 2 (11px `--text-secondary`), căn phải, padding phải `12px`.
- Show Desktop: 8×46px strip sát mép phải, viền trái `1px --border-strong`.

### 2.2 `gtk.css` (override sâu)

```css
/* Whisker Menu */
#whisker-menu { background: var(--surface-elevated); border:1px solid var(--border-subtle);
  border-radius:10px; box-shadow: var(--shadow-3); padding:12px; }
#whisker-menu entry { border-radius:999px; border:1px solid var(--border-strong);
  padding:8px 14px; background: var(--surface-card); }
#whisker-menu button:hover { background: var(--surface-card-hover); border-radius:6px; }
/* Start button */
#start-button { background: var(--accent); border-radius:6px; }
/* Thunar sidebar */
.thunar .sidebar { background: var(--surface-sidebar); border-right:1px solid var(--border-subtle); }
.thunar .sidebar row:selected { background: var(--accent); color: var(--on-accent); border-radius:6px; }
/* Panel */
.xfce4-panel { border-top:1px solid var(--border-subtle); }
```

### 2.3 `xfwm4.xml`

```xml
<channel name="xfwm4" version="1.0">
  <property name="general" type="empty">
       <property name="use_compositing" type="bool" value="false"/>
    <property name="tile_on_move" type="bool" value="true"/>
    <property name="snap_to_border" type="bool" value="true"/>
    <property name="snap_to_windows" type="bool" value="true"/>
    <property name="snap_width" type="int" value="12"/>
    <property name="button_layout" type="string" value="O|HMC"/>
    <property name="title_alignment" type="string" value="center"/>
    <property name="theme" type="string" value="Fluent-solid"/>
    <property name="double_click_action" type="string" value="maximize"/>
    <property name="workspace_count" type="int" value="1"/>
  </property>
</channel>
```

### 2.4 LightDM GTK Greeter (`lightdm-gtk-greeter.conf`)

- Nền: `background=#/usr/share/backgrounds/eduos-bloom-light.png`
- Card đăng nhập: 380×auto, `background=#FFFFFF`, `border=1px solid #E5E5E5`, `border-radius=10px`, `box-shadow=0 8px 24px rgba(0,0,0,.16)`, căn giữa dọc `50%`.
- Avatar học sinh: 96×96px tròn, viền `2px --accent`.
- Ô mật khẩu: radius `6px`, viền `1px --border-strong`, focus `2px --accent`.
- Nút đăng nhập: `--accent` full-width, radius `6px`, chữ trắng 14px semibold.
- Ẩn panel/clock greeter; chỉ giữ card + logo EduOS góc trên trái 32px.

---

## 3. Branding & Wallpaper (`iso-builder/assets/generate_branding.py`)

Pillow thuần (không numpy), 1920×1080, 2 biến thể.

- **Bloom Light:** nền gradient dọc `#EAF3FB→#F3F3F3`; 5 lớp cánh hoa ellipse xoay 45° quanh tâm (960,540), bán kính 180→520, màu `#0067C0` alpha giảm dần (vẽ solid chồng lớp, không blur), viền cánh `1px #005BA8`.
- **Bloom Dark:** nền `#0F1A24→#202020`, cánh `#4CC2FF` giảm sáng, viền `#3AAEE8`.
- **Start icon 4 ô:** 4 rounded-rect 22×22, gap 6px, radius 5px, màu `#0067C0` (light) / `#4CC2FF` (dark), đặt góc dưới-trái 48px.
- **Avatar học sinh:** vòng tròn 96px `#FFFFFF`, chữ cái đầu `#0067C0` font Roboto Bold 40px, viền `2px #0067C0`, góc dưới-phải 48px.
- Xuất: `eduos-bloom-light.png`, `eduos-bloom-dark.png`, `eduos-start.png`, `eduos-avatar.png` (PNG RGBA, `optimize=True`).

---

## 4. Edu Store Web App (`edu-store-web/`) & `eduos_desktop_preview.html`

### 4.1 Layout

- Grid 2 cột: sidebar `240px` cố định + main `1fr`. Max-width `1440px`, căn giữa.
- Sidebar: `--surface-sidebar`, viền phải `1px --border-subtle`, danh mục môn học (Toán, Lý, Hóa, Tin, Anh, Tiện ích) — row `40px`, radius `6px`, selected `--accent` + chữ trắng.
- Main canvas: `--bg-canvas`, padding `24px`.

### 4.2 Thành phần main

- **Hero Spotlight:** card cao `180px`, nền `--accent`, radius `8px`, tiêu đề trắng 24px + mô tả 14px + CTA trắng `--accent` chữ.
- **Search bar:** cao `40px`, radius `999px`, viền `1px --border-strong`, icon kính lúp SVG trái 16px, placeholder `--text-secondary`.
- **Chip lọc:** `Tất cả / Windows .exe / Linux APT` — pill `32px`, selected `--accent` chữ trắng, còn lại `--surface-card` viền `--border-subtle`.
- **Lưới card:** `grid-template-columns: repeat(auto-fill, minmax(220px,1fr))`, gap `16px`. Card: `--surface-card`, radius `8px`, viền `1px --border-subtle`, `--shadow-1`, padding `16px`, hover `--surface-card-hover` + `--shadow-2`.
- **Badge:** RAM (`4GB`/`8GB`) và độ mượt (`Mượt`=success, `Trung bình`=warning, `Nặng`=danger) — pill `20px`, chữ 11px.
- **Drawer chi tiết:** phải `400px`, `--surface-elevated`, `--shadow-3`, viền trái `1px --border-subtle`, slide-in.
- **Giỏ ứng dụng:** thanh dưới `56px`, `--surface-elevated`, viền trên `1px --border-subtle`, nút `Xuất script cài` (`--accent`).

### 4.3 Typography & icon

- Font stack: `"Segoe UI", Roboto, system-ui, sans-serif`. Base `14px/1.5`. Heading `600`.
- Spacing scale: `4/8/12/16/24px` — không dùng giá trị ngoài scale.
- Icon: SVG stroke `1.5px`, `currentColor`, 16/20/24px — không emoji.

### 4.4 `eduos_desktop_preview.html`

Dựng mock desktop 1366×768: wallpaper Bloom Light, panel 46px đúng thứ tự §2.1, cửa sổ Edu Store mở giữa (radius `8px`, title bar `32px` nút `O|HMC`), Whisker menu mở góc trái dưới. Toàn bộ dùng token §1, không blur.

---

## 5. Checklist Kiểm định từng milimet (Live ISO + QEMU + NoVNC)

**Độ phân giải test:** 1280×800 và 1366×768.

- [ ] Panel cao đúng `46px`, sát đáy, không tràn; viền trên `1px` hiển thị sắc nét.
- [ ] Thứ tự icon đúng §2.1; Start 40×40 nền `#0067C0`; hover pill không nhấp nháy.
- [ ] Clock 2 dòng đúng format, căn phải, không cắt chữ.
- [ ] Whisker menu radius `10px`, search pill, không có góc vuông lọt.
- [ ] Cửa sổ: nút `O|HMC` đúng vị trí phải; kéo sát mép → Aero Snap chia đôi chính xác.
- [ ] `use_compositing=false` → không bóng mờ, không artifact; shadow chỉ từ CSS.
- [ ] Greeter: card căn giữa, avatar tròn 96px, không lệch khi 1280×800.
- [ ] Wallpaper Bloom sắc nét, không vỡ pixel, đúng biến thể theo theme.
- [ ] Store: sidebar `240px`, card grid không tràn, badge màu đúng semantic.
- [ ] Drawer mở đúng `400px`, không đè panel; giỏ xuất script đúng.
- [ ] Font render `Segoe UI`/Roboto, không fallback thô.
- [ ] Icon Papirus hiển thị đúng, không icon vỡ.
- [ ] NoVNC: không viền đen thừa, scale khớp viewport, click chính xác toạ độ.
- [ ] Đo hex thực tế trên ảnh chụp khớp token §1 (sai số 0).

---

## 6. Bàn giao SubAgent

- `claude-kado`: dựng `gtk.css`, `xfce4-panel.xml`, `xfwm4.xml`, `lightdm-gtk-greeter.conf`, `install.sh`.
- `DeepSeek`: `generate_branding.py`, `edu-store-web/*`, `
