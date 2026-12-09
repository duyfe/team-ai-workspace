---
# KB meta-decision: no project/component — this folder is NOT scanned by build_index.py.
type: architecture
status: accepted
date: 2026-09-15
summary: "Index không trả lời được câu hỏi về ADR vì entry decisions chỉ có path/type/date; bổ sung frontmatter status + summary (bắt buộc) + tags/related theo MADR 4.0.0 và sinh index/decisions.md, giữ nguyên cấu trúc body — chọn phương án A (frontmatter + index) thay vì chuyển hẳn sang body MADR."
tags: [kb, adr, madr, index, build-index]
related: []
prs: []
environments_affected: []
---

# Bổ sung `status` + `summary` vào frontmatter ADR và sinh decision log, theo MADR 4.0.0

## Triệu chứng

- 19 entry `decisions` trong `index/projects.yaml` chỉ mang `path`, `type`, `date`, `commits`,
  `prs`, `environments_affected`. Không có title, không có summary, không có status → agent
  muốn biết một ADR nói gì phải mở file 55–180 dòng; câu "ADR nào nói về Trivy" không trả lời
  được từ index.
- 8/16 ADR có mục treo (commits "fill in after", `#needs-review`, "chưa verify", Follow-up)
  nhưng không có cách máy đọc để liệt kê "quyết định đang mở".
- Body ADR đã trôi khỏi template: 24 heading H2 khác nhau; template hình dạng incident
  (Triệu chứng/Root cause) trong khi 15/16 ADR là cicd/security/dependency.

## Root cause

Template `adr.md.tpl` và `build_index.py` được thiết kế cho incident-fix; frontmatter không có
trường nào mô tả *nội dung* hay *trạng thái* quyết định, nên index chỉ copy được metadata
evidence. MADR (Markdown Architectural Decision Records) 4.0.0 giải quyết đúng 2 chỗ này bằng
`status` trong frontmatter và câu chốt "Chosen option: X, because Y".

## Fix

- `shared/vocabulary.yaml`: thêm `adr_status` = proposed | accepted | rejected | deprecated | superseded.
- `shared/templates/adr.md.tpl`: thêm `status`, `summary` (bắt buộc), `tags`, `related`,
  `supersedes`/`superseded_by`, `decision_makers` (optional). Body giữ nguyên 5 mục, thêm chú
  thích đổi tên heading cho ADR không phải incident.
- `scripts/build_index.py`: validate `status`/`summary` (error), `proposed` > 30 ngày (warning),
  ref `related`/`supersedes` không tồn tại (warning); lấy H1 làm `title`; đưa title/status/
  summary/tags/related vào entry; sinh `index/decisions.md` (mục "Open decisions" + bảng toàn
  bộ ADR mới nhất trước). Flag mới `--proposed-max-age-days`.
- 16 ADR hiện có: chỉ thêm frontmatter (`status`, `summary`, `tags`, `related`), body không đổi.
  Delta 2026-08-10 đánh `proposed` vì `env-vars.md` của component akamai ghi infra repo chưa
  có resource `akamai_token` (nhánh chưa merge/apply).
- Quy tắc: `AGENTS.md`, `README.md`, `CLAUDE_MD_SNIPPET.md`, `~/.claude/CLAUDE.md`, blueprint §3.3,
  `scripts/README.md`.

## Lý do / Trade-off

Đối chiếu MADR 4.0.0 (template + CHANGELOG + docs + meta-ADR 0004/0006/0008/0009/0010/0013,
đọc nguyên văn từ `github.com/adr/madr` nhánh `develop`, release 4.0.0 ngày 2024-09-17, kiểm tra
2026-09-15). Ba phương án:

- **A — frontmatter + index, giữ body (CHỌN)**: rẻ nhất, không đụng 1640 dòng nội dung, giải
  quyết đúng nút thắt truy vấn. Nhược: heading body vẫn lệch nhau giữa các ADR.
- **B — chuyển hẳn sang body MADR** (Context / Considered Options / Decision Outcome /
  Consequences / Confirmation): đồng nhất tuyệt đối nhưng mất mục Triệu chứng / Root cause rất
  giá trị cho incident-fix, và tốn công viết lại 16 file chỉ để đổi tên heading.
- **C — A + template MADR cho ADR mới**: bị loại để giữ một cấu trúc body duy nhất; có thể làm
  sau nếu A không đủ.

Điểm cố ý lệch MADR:
- Tên file giữ `YYYY-MM-DD-<slug>.md` thay `NNNN-title.md`: ngày hữu ích hơn số thứ tự khi có 11
  project × nhiều component; MADR cho phép pattern khác.
- Trường dùng snake_case (`superseded_by`) thay kebab (`decision-makers`) để khớp validator hiện có.
- Không dùng `consulted`/`informed` (RACI): KB là repo cá nhân, `_meta.yaml` đã có `primary_devs`.
- `summary` thay cho câu "Chosen option: X, because Y" trong body: đặt ở frontmatter để index
  đọc được mà không parse markdown.
- MADR không có spec index (docs ghi "no tooling supporting MADR 3.0.0"); `index/decisions.md`
  là tương đương của `adr-log` (MADR ADR-0004), sinh bởi `build_index.py` sẵn có.

## Phòng ngừa

- `build_index.py` phải pass sau thay đổi: 11 project, 119 file, 16 ADR, 0 error.
- Kiểm tra `index/decisions.md` liệt kê đúng 1 ADR `proposed` (delta) và 15 `accepted`.
- Khi ADR delta được apply: đổi `status: accepted`, điền `commits`, chạy lại build.
- Nếu về sau muốn đồng nhất body: viết ADR mới supersede ADR này, không sửa tại chỗ.
