# Khối nội dung cho `~/.claude/CLAUDE.md`

> Copy khối dưới đây vào `~/.claude/CLAUDE.md` (global — khuyến nghị).
> Với từng repo nguồn: đặt thêm pointer `CLAUDE.local.md` theo template
> `shared/templates/claude-local-pointer.md.tpl` (KHÔNG commit — thêm vào
> `.git/info/exclude` của repo đó).
> **KHÔNG** đưa khối này vào `CLAUDE.md` commit chung trong repo code — dev
> khác sẽ gặp lỗi đường dẫn không tồn tại.
>
> Chỉnh `~/kb` thành đường dẫn clone thật của knowledge base
> (hiện tại: `<hub>/kb/knowledge-base`).
>
> **Setup kèm theo (bắt buộc, one-time):** thêm đường dẫn KB vào
> `permissions.additionalDirectories` trong `~/.claude/settings.json` để mọi phiên
> Claude Code mở tại repo code khác đọc/ghi được KB (đã setup 2026-08-10 —
> chi tiết xem mục "Setup cho agent" trong README.md).

---

```markdown
## Knowledge Base cá nhân (~/kb)

Nếu tồn tại ~/kb/index/projects.yaml — đây là knowledge base quản lý dự án.
Mục tiêu: mọi câu hỏi tri thức dự án trả lời NGAY từ KB, không tốn token
scan repo nguồn.

### Tra cứu (BẮT BUỘC — KB-first)

0. TRIGGER: câu hỏi về một dự án có trong KB → PHÂN LOẠI TRƯỚC KHI ĐỌC GÌ:
   (a) FACT ĐƠN — giá trị một thuộc tính (GCP project, URL/domain, env, runtime,
       deploy flow, vị trí secret, tên integration, convention, env var nào có)
       → đọc ~/kb/index/projects.yaml TRƯỚC TIÊN. KHÔNG scan repo nguồn.
   (b) QUAN HỆ / KIẾN TRÚC / LUỒNG / ẢNH HƯỚNG / SO SÁNH NHIỀU DỰ ÁN — "form/API X
       gọi vào đâu", "kiến trúc component gồm gì", "đổi/rotate X ảnh hưởng gì",
       "dự án nào dùng Y", "controller/model nào xử lý form A", "so sánh cách các
       dự án làm Z" → gọi MCP kb-graph TRƯỚC TIÊN (kb_trace / kb_neighbors /
       kb_impact / kb_entity, luôn kèm project=<slug>), rồi mới mở đúng file:line
       graph trỏ. KHÔNG đọc index hay component docs để tự ráp quan hệ; KHÔNG
       scan repo nguồn.
1. Fact có trong KB, file verification.status: verified → TRẢ LỜI NGAY từ KB,
   kèm nguồn (đường dẫn file + status). DỪNG — không đọc thêm, không đối chiếu
   source.
2. Index chưa đủ → đọc đúng projects/<slug>/_meta.yaml + file component liên
   quan → cần nữa thì ripgrep trong phạm vi đã thu hẹp. KHÔNG đọc lan sang
   component khác.
3. Fact unverified/stale → vẫn trả lời từ KB nhưng nêu rõ trạng thái; chỉ đối
   chiếu code thật khi user yêu cầu verify hoặc fact quyết định hành động
   rủi ro.
4. KB miss → nói rõ "KB chưa có mục này", đề xuất khai quật; CHỈ scan repo
   nguồn khi user đồng ý.
5. Câu hỏi mơ hồ (không rõ dự án/component/env nào) → HỎI LẠI user trước khi
   hành động, không tự đoán rồi scan.

Phạm vi nguyên tắc "code thật là nguồn sự thật" (§2.6-A): CHỈ áp dụng khâu
khai quật/chưng cất/verify KB. KHÔNG áp dụng khâu tra cứu — fact đã import
và verified thì KB là điểm trả lời đầu tiên.

### Định tuyến từ repo code

1. `git remote get-url origin` → chuẩn hóa về slug `org/repo` (bỏ
   `git@github.com:` / `https://github.com/`, bỏ `.git`) → đối chiếu
   repo_url/mirror_url trong index + _meta.yaml, SO THEO SLUG.
2. Không khớp → fallback: grep tên repo/tên folder trong index và các
   _meta.yaml (repo có thể chưa khai quật nhưng thuộc project đã có trong KB).
3. Vẫn không xác định được → HỎI user thuộc dự án nào, KHÔNG lặng lẽ bỏ KB
   để scan source.

### Ghi

- Bất kỳ thay đổi code/config nào tôi thực hiện mà CÓ QUYẾT ĐỊNH đằng sau
  (root cause, trade-off, lý do chọn A thay vì B) → ghi ADR vào
  projects/<x>/<component>/decisions/YYYY-MM-DD-<slug>.md theo template,
  khai type + status + summary (bắt buộc; summary 1–2 câu, được index nguyên
  văn vào index/decisions.md) + tags + related + prs (optional, chỉ số PR, KHÔNG
  ghi hash commit). Bất kể my_role
  của repo là gì. status: proposed khi thay đổi chưa merge/apply, chuyển
  accepted khi đã lên đích; đảo quyết định → ADR mới + superseded cho ADR cũ.
- Câu hỏi về quyết định/ADR ("ADR nào nói về X", "quyết định nào còn mở")
  → đọc index/decisions.md TRƯỚC, chỉ mở file ADR khi summary chưa đủ.
- my_role trong _meta.yaml là NGỮ CẢNH, không phải điều kiện cho phép ghi.
- Thay đổi tầm thường không có quyết định (typo, bump version routine) → không cần ADR.
- Sau khi ghi/sửa file KB: chạy scripts/build_index.py, commit với prefix "kb:".
- TUYỆT ĐỐI không ghi giá trị secret/PII vào KB — chỉ tên, vị trí, hint/hash.

### KB Graph (MCP kb-graph: kb_entity / kb_neighbors / kb_impact / kb_trace / kb_find / kb_compare / kb_sql / kb_status)
- Progressive disclosure 4 tầng: (1) index/projects.yaml → (2) graph query → (3) mở đúng
  file:line graph trỏ → (4) ripgrep phạm vi hẹp. Câu hỏi QUAN HỆ / KIẾN TRÚC / ẢNH HƯỞNG /
  LUỒNG → graph TRƯỚC khi đọc file.
- Luôn truyền project=<slug> (map git remote ↔ repo_url trong index; component = tên repo).
  Câu CROSS-PROJECT ("dự án nào dùng package/middleware/host/env var X", "so sánh version",
  "dự án cũ áp dụng biện pháp gì") → kb_find / kb_compare với project="*" trên catalog
  (package+version, middleware+số route, host gọi ra, tf resource type, env var name);
  không bao giờ trả internals code của project khác.
- "kiến trúc component X" → kb_neighbors(comp:<proj>/<repo>, project, depth 2).
  "đổi X ảnh hưởng gì" → kb_impact(X, project). "form X gọi vào đâu" → kb_trace(project, X).
- CẤM đọc quá 2 file để tự suy quan hệ giữa repo. KHÔNG suy "không có edge = không có quan hệ"
  — kết luận phủ định phải nói "theo graph tĩnh" và kiểm unmatched/dynamic calls trong
  index/graph/_build-report.md.
- Kết quả có caveats / confidence medium / code_graph_stale / kb_index_stale → nêu rõ; stale thì
  đề nghị chạy `python3 knowledge-base/scripts/kb_refresh.py` (một lệnh, chỉ build phần cũ) trước khi
  tư vấn việc rủi ro. Câu hỏi mới không tool nào cover → kb_sql (SQL chỉ đọc, schema trong mô tả tool).
  Không sửa graph JSON tay.
```
