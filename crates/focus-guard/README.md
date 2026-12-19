# focus-guard

Bộ đánh giá "phiên học tập" cho TrueOS/EduOS. Nó đọc policy (`config/focus_policy.toml`),
tính verdict `Allow`/`Block`/... cho một target (tiến trình hoặc domain), và ghi
log sự kiện vào `state_dir/events.jsonl`.

## QUAN TRỌNG — phạm vi thật sự

`focus-guard` **KHÔNG chặn** ứng dụng, website hay mạng. Không có iptables/nftables,
không sửa `/etc/hosts`, không kill tiến trình, không cgroup/job control. Mọi đường đi
(kể cả khi KHÔNG truyền `--dry-run`) đều chỉ là **đánh giá + ghi log**.

Mỗi JSON output đều có `enforcement: "simulate"`. Đừng hiểu bất kỳ verdict nào là
"đã chặn thật" — nó chỉ là kết luận chính sách, dùng để hiển thị/nhắc nhở.

Muon chặn thật cần một privileged helper / OS-level policy riêng (ngoài phạm vi crate này).

## CLI

```
focus-guard start --subject <môn> --minutes <phút 1..=480> [--dry-run] [--json]
focus-guard status [--json]
focus-guard stop [--reason <text>] [--dry-run] [--json]
focus-guard check-target <process|domain> [--config <path>] [--dry-run] [--json]
focus-guard logs [--limit <n>] [--json]
```

## Mã lỗi

- `0` thành công
- `1` lỗi lúc chạy (I/O, policy, ...)
- `2` tham số không hợp lệ (vd `--minutes 0`, `1.5`, `481`, thiếu giá trị)

## Test

```
cargo test -p focus-guard
```
