# GitHub Copilot — quy tắc cho repo Knowledge Base

Đọc file `AGENTS.md` ở root repo và tuân thủ TOÀN BỘ quy tắc trong đó.

Tóm tắt bắt buộc (bản đầy đủ trong AGENTS.md):

1. Câu hỏi fact về dự án (GCP project, URL, env, stack, deploy, kiến trúc,
   convention) → đọc `knowledge-base/index/projects.yaml` TRƯỚC TIÊN,
   KHÔNG scan repo nguồn.
2. Fact `verified` → trả lời ngay từ KB, kèm đường dẫn file nguồn. DỪNG.
3. Chưa đủ → `projects/<slug>/_meta.yaml` + file component liên quan →
   tìm full-text trong phạm vi hẹp. Không đọc lan.
4. Fact `unverified`/`stale` → trả lời kèm nêu rõ trạng thái.
5. KB không có → nói rõ "KB chưa có", KHÔNG tự scan repo nguồn khi chưa
   được đồng ý.
6. Câu hỏi mơ hồ → hỏi lại user trước khi hành động.
7. KHÔNG BAO GIỜ ghi giá trị secret/PII vào KB.
8. Câu hỏi QUAN HỆ / KIẾN TRÚC / ẢNH HƯỞNG / LUỒNG → dùng MCP `kb-graph` (kb_entity, kb_neighbors,
   kb_impact, kb_trace) TRƯỚC khi đọc file, luôn truyền `project=<slug>`; không có edge ≠ không có quan hệ
   (nói "theo graph tĩnh"); nêu `caveats`/`confidence`/`code_graph_stale`. Chi tiết: AGENTS.md §6,
   đăng ký client: `knowledge-base/kb-mcp/clients.md`.
