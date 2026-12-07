# Báo Cáo Benchmark Mô Hình AI Điều Phối & Chống Xao Nhãng TrueEdu

- **Thời điểm chạy**: `2026-12-07T15:15:26.413819+00:00`
- **Môi trường thực thi**: `Local Edge CPU (NumPy/SciPy)` (`3.13.17` trên `Windows-11-10.0.26200-SP0`)
- **Dữ liệu kiểm thử**: `600` mẫu tiếng Việt (chia stratified 80/20, seed 42, zero-overlap)

## 1. Phân loại ý định điều khiển hệ thống (6 nhãn)
- Tập huấn luyện: **240** mẫu | Tập kiểm thử độc lập: **60** mẫu

| Mô hình | Nhóm | Accuracy | Macro-F1 | Latency (mean / p95 ms) | Peak RAM (MB) | Peak VRAM (MB) | Dung lượng (MB) |
|---|---|---:|---:|---:|---:|---:|---:|
| TF-IDF + Multinomial Logistic (SciPy Edge CPU) | Edge CPU | 88.33% | 88.13% | 1.114 / 1.715 | 16.12 | 0.00 | 0.534 |
| TF-IDF + Complement Naive Bayes (SciPy Edge CPU) | Edge CPU | 80.00% | 79.75% | 1.298 / 2.143 | 6.39 | 0.00 | 0.534 |

## 2. Phân loại nội dung học tập vs. xao nhãng (2 nhãn)
- Tập huấn luyện: **240** mẫu | Tập kiểm thử độc lập: **60** mẫu

| Mô hình | Nhóm | Accuracy | Macro-F1 | Latency (mean / p95 ms) | Peak RAM (MB) | Peak VRAM (MB) | Dung lượng (MB) |
|---|---|---:|---:|---:|---:|---:|---:|
| TF-IDF + Multinomial Logistic (SciPy Edge CPU) | Edge CPU | 98.33% | 98.33% | 1.282 / 2.089 | 6.75 | 0.00 | 0.289 |
| TF-IDF + Complement Naive Bayes (SciPy Edge CPU) | Edge CPU | 98.33% | 98.33% | 1.260 / 1.879 | 6.75 | 0.00 | 0.289 |

## Kết luận kỹ thuật phục vụ triển khai TrueEdu
- Mô hình biên (Edge CPU TF-IDF) đạt độ trễ phản hồi dưới **2 ms/truy vấn** và tiêu thụ dưới **17 MB RAM**, phù hợp chạy nền Zero-Terminal trên máy tính học sinh không có GPU rời.
- Khi chạy notebook Kaggle GPU (`kaggle/trueedu_intent_and_focus_benchmark.ipynb`), hệ thống bổ sung đối chứng Transformer (`PhoBERT-v2` / `mDistilBERT`) để chọn điểm cân bằng tối ưu giữa độ chính xác ngữ nghĩa và tài nguyên phần cứng.
