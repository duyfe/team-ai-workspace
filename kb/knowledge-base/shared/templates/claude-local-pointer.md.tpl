# Template: pointer CLAUDE.local.md đặt tại root mỗi repo nguồn.
# Cách dùng:
#   1. Thay <project-slug> bằng slug project trong KB (vd: acme).
#   2. Lưu thành <repo>/CLAUDE.local.md (Claude Code tự đọc file này).
#   3. KHÔNG commit: echo "CLAUDE.local.md" >> <repo>/.git/info/exclude
# ---8<--- nội dung từ dòng dưới ---8<---
## Knowledge Base — repo này thuộc dự án `<project-slug>`

Tri thức dự án (GCP project, URL, env, tech stack, deploy flow, kiến trúc,
convention, env vars, vị trí secret, integration...) đã được chưng cất tại
KB: <hub>/kb/knowledge-base

BẮT BUỘC với mọi câu hỏi về dự án — phân loại trước:
1. Fact đơn (GCP project, URL, env, runtime, deploy, vị trí secret, integration)
   → đọc index/projects.yaml (hoặc thẳng projects/<project-slug>/) trong KB TRƯỚC.
   KHÔNG scan source repo này hay các repo anh em để tìm fact.
1b. Quan hệ / kiến trúc / luồng / ảnh hưởng ("form X gọi vào đâu", "kiến trúc
   component", "đổi X ảnh hưởng gì", "dự án nào dùng Y") → gọi MCP kb-graph
   TRƯỚC TIÊN với project=<project-slug> (kb_trace / kb_neighbors / kb_impact /
   kb_entity), rồi mở đúng file:line graph trỏ. KHÔNG grep repo để tự ráp quan hệ.
   Câu so sánh nhiều dự án ("dự án nào dùng X") → kb_find / kb_compare với project="*".
2. Fact `verified` trong KB → trả lời ngay, kèm đường dẫn file KB. DỪNG.
3. KB miss hoặc `unverified`/`stale` → nói rõ trạng thái, chỉ đối chiếu source
   khi user đồng ý.
4. Câu hỏi mơ hồ → hỏi lại user trước khi hành động.

Quy tắc đầy đủ: mục "Knowledge Base cá nhân" trong ~/.claude/CLAUDE.md
và AGENTS.md tại root repo KB.
