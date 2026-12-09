---
# KB meta-decision: no project/component — this folder is NOT scanned by build_index.py.
type: architecture
status: accepted
date: 2026-09-16
summary: "Bỏ hẳn trường `commits` trong frontmatter ADR, giữ `prs` optional: hash trên feature branch không có sẵn lúc viết ADR (agent không tự commit) và mất hiệu lực sau squash/rebase, sinh ghi chú 'fill in after' treo hàng tháng; trạng thái lên đích đã do `status` biểu đạt, số PR ổn định và có sẵn lúc mở PR."
tags: [kb, adr, commits, evidence, build-index]
related: [2026-09-15-adr-frontmatter-status-summary-decision-log]
prs: []
environments_affected: []
---

# Bỏ trường `commits` trong ADR, giữ `prs` optional

## Bối cảnh

Quy trình cũ: sửa code bên project → chờ commit → chép hash sang KB → commit KB lần hai. Đối chiếu
dữ liệu thật ngày 2026-09-15:

| Quan sát | Số liệu |
| --- | --- |
| ADR có `commits` | 8 / 18, mỗi file 1–3 hash |
| ADR để `commits: []` kèm "fill in after committing" | 3, treo từ 10/8, 14/8, 17/8 |
| Validator bắt buộc `commits` | Không, chỉ warning cho `incident-fix` (1/18 ADR) |

## Root cause

1. **Mâu thuẫn quy tắc**: agent bị cấm tự commit bên project nhưng ADR lại yêu cầu khai `commits`
   → lúc viết ADR hash chưa tồn tại → ghi chú "fill in after" và không ai quay lại điền.
2. **Hash feature branch là định danh tạm**: squash merge / rebase xoá hash khỏi lịch sử, con trỏ
   trong KB chết đúng lúc PR merge. Số PR có sẵn khi mở PR và không đổi qua squash/rebase.
3. Task dài hoặc không lên master: liệt kê hash từng commit là nhật ký làm việc, không phải ghi
   quyết định; `status` (proposed/accepted/rejected) đã trả lời "đã lên đích chưa".

## Quyết định

- Xoá `commits` khỏi `shared/templates/adr.md.tpl`, khỏi 19 ADR hiện có (18 project + 1 meta), và
  khỏi danh sách key index trong `build_index.py`.
- Validator: bỏ warning "incident-fix thiếu commits"; thêm warning khi ADR **còn** trường `commits`
  để bắt agent viết theo thói quen cũ.
- `prs` giữ optional, ý nghĩa: số PR, evidence lên đích khi có. Không thay bằng branch name (cũng
  ephemeral).
- Quy tắc cập nhật: `AGENTS.md`, `CLAUDE_MD_SNIPPET.md`, `~/.claude/CLAUDE.md`, blueprint §3.3,
  `scripts/README.md`.

## Lý do / Trade-off

- **Phương án B** (giữ `commits` optional, chỉ ghi merge commit, bỏ warning tuổi `proposed`) bị
  loại theo quyết định của user: giữ trường nào thì trường đó sẽ lại được điền theo thói quen, và
  hash làm việc trong body ADR (khi cần tái hiện incident) vẫn ghi được ở dạng prose.
- **Mất**: con trỏ máy đọc tới commit fix cho incident-fix. Chấp nhận vì incident hiếm (1/18) và
  body ADR incident vốn đã nêu hash trong phần Fix.
- Warning tuổi `proposed` (30 ngày) **giữ nguyên** ở lần này, ngoài phạm vi A. Nếu gây nhiễu với task
  dài thì xử lý bằng quyết định riêng (`--proposed-max-age-days` hoặc bỏ warning, dựa vào mục
  "Open decisions" trong `index/decisions.md`).

## Phòng ngừa

- `build_index.py` pass, 0 ADR còn `commits`; `grep -rn '^commits:' projects shared` = rỗng.
- Lifecycle ADR từ nay chỉ 2 chạm: viết với `status: proposed` (+ `prs` nếu đã có PR) → merge xong
  đổi `accepted`. Không còn bước quay lại điền hash.
