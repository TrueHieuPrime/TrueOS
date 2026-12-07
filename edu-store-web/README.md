# Edu Store Web (`edu-store-web/`)

Kho phần mềm học tập độc lập của **EduOS**, thiết kế theo giao diện Fluent chuẩn Windows (không hiệu ứng blur nặng, không sinh nhiều tệp nhỏ rời rạc trên ổ HDD 1TB) và tối ưu RAM (< 15 MB tiến trình server) cho máy tính phòng tin **Intel Core i3-7100 + 4GB RAM DDR4 + 1TB HDD**.

## Cấu trúc thư mục

```text
edu-store-web/
├── data/catalog.json       # 16 phần mềm học tập (Toán, Lý-Hóa, Tin, Anh, Văn phòng)
├── public/
│   ├── index.html          # Giao diện App Store (danh mục, tìm kiếm, chi tiết, danh sách chọn)
│   ├── styles.css          # Theme Fluent Light/Dark chuẩn Windows (không blur)
│   └── app.js              # Logic tìm kiếm, lọc môn, xem chi tiết, cài đặt & xuất kịch bản
├── server.py               # Python stdlib server (cổng 8090) + tích hợp edu-exe-runner
└── README.md
```

## Cách chạy & kiểm thử

- **Tự kiểm tra tự động (Self-check)**:
  ```bash
  python edu-store-web/server.py --check
  ```
- **Mở Kho Phần Mềm Học Tập (`http://127.0.0.1:8090/`)**:
  ```bash
  python edu-store-web/server.py --open
  ```
- **Mở kèm giao diện giả lập Desktop giống Windows (`http://127.0.0.1:8090/desktop`)**:
  Server tự phục vụ cả trang App Store (`/`) và màn hình EduOS Desktop (`/desktop`).
