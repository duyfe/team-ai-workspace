# Knowledge Base quản lý đa dự án (docs-as-code)

Kho tri thức trung tâm cho các dự án tôi quản lý — thiết kế để **coding agent
(Claude Code) tự truy cập, đọc đúng phần cần, và ghi bổ sung**. Local-first,
độc lập với remote. Blueprint gốc nằm trong `agents-doc/`
(chỉ có trên máy người viết, không commit).

## Cấu trúc

```
knowledge-base/
├── index/                  # SINH TỰ ĐỘNG bởi scripts/build_index.py — không sửa tay
│   ├── projects.yaml       # index tổng: trả lời câu hỏi cross-project
│   ├── decisions.md        # decision log: 1 dòng/ADR (status, title, summary) — tra ADR ở đây trước
│   └── verification-report.md
├── projects/<slug>/        # mỗi dự án một folder
│   ├── _meta.yaml          # metadata: repos (repo_url, my_role), urls, pj_code
│   ├── overview.md         # tổng quan < 1 trang
│   ├── <component>/        # map 1:1 với repo code: frontend/, api/, infra/...
│   │   ├── *.md            # cicd.md, env-vars.md, architecture.md...
│   │   ├── *.csv           # bảng dữ liệu lớn giữ CSV, không nhét vào md
│   │   ├── assets/         # ảnh/sơ đồ gốc
│   │   └── decisions/      # ADR của riêng component: YYYY-MM-DD-<slug>.md
│   └── decisions/          # CHỈ cho ADR cross-repo / cấp dự án (khai `affects:`)
├── shared/
│   ├── vocabulary.yaml     # từ vựng chuẩn — validator dùng file này
│   ├── templates/          # _meta.yaml.tpl, component-doc.md.tpl, adr.md.tpl
│   ├── decisions/          # ADR về chính KB (meta-decision) — KHÔNG được index
│   └── *.md                # quy ước chung
├── _imports/
│   ├── raw/<slug>/         # bản gốc nguyên vẹn, PHÂN THEO DỰ ÁN (tên khớp projects/<slug>)
│   │                       # — vị trí folder chính là mapping tài liệu→dự án
│   └── converted/<slug>/   # Markdown thô sau convert máy — chưa review (mirror cấu trúc raw)
└── scripts/                # build_index.py + export scripts (xem scripts/README.md)
```

## Phạm vi — KB lưu gì và không lưu gì

KB chỉ tập trung: **thông tin dự án, kiến trúc hệ thống, tech stack đang dùng,
và các thay đổi liên quan tính năng**. Đây là bộ lọc chung cho cả người (khi chọn
tài liệu tải về) lẫn agent (khi chưng cất) — áp dụng ở mức **file** và mức **tab**
(một sheet spec hợp lệ vẫn có thể chứa tab effort cần bỏ).

| ✅ Thuộc KB | ❌ Không bao giờ đưa vào KB |
| --- | --- |
| Kiến trúc hệ thống, tech stack | Effort management, 人日/MD, estimation |
| Spec tính năng, CMS/content model | Schedule, phân công (Assign/担当者), 進捗/progress |
| Env/infra, env-vars, API spec | Meeting notes, báo giá, nhân sự |
| Conventions, quyết định (ADR) | Tài liệu quản lý dự án thuần túy |

Tài liệu ngoài phạm vi lỡ tải về `_imports/raw/` → xóa thẳng được (bản gốc vẫn
nằm trên Drive/Confluence; nguyên tắc "raw không xóa tùy tiện" là để bảo vệ nguồn
của tài liệu ĐÃ chưng cất, không bảo vệ rác).

## Nguyên tắc vận hành

### Tìm kiếm: KB-first + 3 tầng progressive disclosure (rẻ → đắt, dừng khi đủ)

**Quy tắc KB-first (bắt buộc, mọi agent)**: câu hỏi tra cứu fact về dự án đã có
trong KB (GCP project, URL, env, stack, deploy flow, kiến trúc, convention...)
→ tra KB TRƯỚC, KHÔNG scan repo nguồn. Fact `verified` → trả lời ngay từ KB.
KB miss / `unverified` → nói rõ, chỉ xuống source khi user đồng ý. Câu hỏi mơ hồ
→ hỏi lại user trước. Quy tắc đầy đủ: `AGENTS.md` tại root repo.

1. **Index** — `index/projects.yaml`: mọi câu hỏi cross-project (project × component × env × thuộc tính).
   `index/decisions.md`: mọi câu hỏi về quyết định/ADR ("ADR nào nói về X", "quyết định nào còn
   `proposed`") — một dòng mỗi ADR kèm `summary`, đọc trước khi mở bất kỳ file ADR nào.
2. **Component** — `_meta.yaml` + file trong đúng folder component.
3. **Full-text** — `ripgrep` trong phạm vi đã thu hẹp.

Không dùng vector DB/embeddings ở quy mô hiện tại.

### Ghi

- Mọi thay đổi có **quyết định** đằng sau (root cause, trade-off) → ghi ADR theo
  `shared/templates/adr.md.tpl`. ADR chạm 1 repo → `decisions/` của component;
  chạm ≥2 repo → `decisions/` cấp project + `affects: [...]`.
- Frontmatter ADR **bắt buộc** `status` (vocabulary `adr_status`, theo MADR 4.0.0) và `summary`
  1–2 câu (vấn đề + phương án chọn + lý do chính); tùy chọn `tags`, `related`, `supersedes` /
  `superseded_by`. `summary` được index nguyên văn vào `index/decisions.md` — viết để agent trả
  lời được mà không cần mở body. `status: proposed` khi thay đổi chưa merge/apply; quá 30 ngày
  validator cảnh báo. Đảo quyết định → viết ADR mới + đánh `superseded` cho ADR cũ, không sửa
  lịch sử tại chỗ. Body giữ cấu trúc cũ (Triệu chứng → Root cause → Fix → Lý do → Phòng ngừa).
- Quyết định về chính KB (template, validator, quy tắc) → ADR vào `shared/decisions/` cùng
  template, không có `project`/`component`; folder này không được index.
- Frontmatter chỉ dùng giá trị có trong `shared/vocabulary.yaml` — cần giá trị mới
  thì thêm vào vocabulary trước.
- Sau mọi thay đổi: `python3 scripts/build_index.py` phải pass, commit prefix `kb:`.

### Độ tin cậy

- File import mang `source` + `verification` trong frontmatter. `unverified`/`stale`
  = gợi ý cần kiểm chứng, không phải sự thật.
- Nguồn tin cậy nhất là **code đang chạy**: khai quật repo trước, import tài liệu sau,
  rồi verify đối chiếu (prompt trong `PROMPTS.md`). Nguyên tắc này CHỈ áp dụng cho
  khâu khai quật/chưng cất/verify — khâu **tra cứu** thì KB-first (xem mục Tìm kiếm).
- Dashboard: `index/verification-report.md`.

### Secrets — quy tắc tuyệt đối

- **KHÔNG BAO GIỜ** lưu giá trị secret/API key/password/PII thật.
- Chỉ lưu **con trỏ**: tên + vị trí (`Secret Manager @ project / secret-name`),
  tùy chọn `hint` (4 ký tự đầu/cuối) + `sha256_prefix` (8 hex đầu) để đối chiếu:
  `echo -n "$VALUE" | shasum -a 256 | head -c 8`
- Nguồn sự thật vận hành là Secret Manager của từng GCP project.

## Quy trình onboard một dự án mới

1. **Khai quật repo code** bằng prompt 1 trong `PROMPTS.md` → tạo `projects/<slug>/`
   (`_meta.yaml` + docs `verified` từ code).
2. **Tạo folder tài liệu thô** `_imports/raw/<slug>/` (tên khớp chính xác slug —
   vị trí folder chính là mapping tài liệu→dự án).
3. **Đưa tài liệu sẵn có** vào folder đó — chỉ tài liệu trong Phạm vi KB (bảng trên):
   - Confluence: `scripts/export_confluence.py --project <slug> --parent-page-id <id hub> --follow-links`
   - Google Drive: **tải tay** từ Drive UI (Docs → File > Download > Markdown;
     Sheets → xlsx để giữ mọi tab + formatting; Slides → PDF), bỏ vào
     `_imports/raw/<slug>/`, ghi nguồn gốc từng file vào
     `_imports/raw/<slug>/_sources.md` theo template `shared/templates/_sources.md.tpl`
     (thay cho sidecar `.json` của script).
4. **Chưng cất** (prompt 2 trong `PROMPTS.md`) — lọc phạm vi lần 2 theo file/tab,
   convert vào `projects/<slug>/<component>/`, tất cả `unverified`/`stale`.
5. **Phiên verify** (prompt 3 trong `PROMPTS.md`) → cập nhật status, ghi danh sách lệch.
6. **Đặt pointer vào repo nguồn**: tạo `CLAUDE.local.md` tại root mỗi repo của
   dự án theo `shared/templates/claude-local-pointer.md.tpl`, rồi
   `echo "CLAUDE.local.md" >> <repo>/.git/info/exclude` (không commit vào repo team).
7. Review diff, commit `kb:`.

Chi tiết từng bước: mục 4 trong `PROMPTS.md`.

## Setup cho agent

### Multi-agent (Claude / Gemini / Copilot) — phiên mở tại repo KB

Quy tắc tìm kiếm + trả lời là **agent-agnostic**, nguồn duy nhất: `AGENTS.md`
tại root repo. Các file sau chỉ là con trỏ về nó (đã tạo 2026-09-03):

| Agent | File đọc | Ghi chú (nguồn + ngày kiểm chứng) |
|---|---|---|
| Claude Code | `CLAUDE.md` → `@AGENTS.md` | Claude Code KHÔNG đọc AGENTS.md natively; import `@AGENTS.md` là cách chính thức (code.claude.com/docs/en/memory, 2026-09-03) |
| Gemini CLI | `GEMINI.md` (bản tóm tắt + trỏ AGENTS.md) | Mặc định chỉ đọc GEMINI.md; muốn đọc thẳng AGENTS.md phải config `context.fileName` trong settings.json (docs gemini-cli, 2026-09-03) |
| GitHub Copilot | `.github/copilot-instructions.md` (bản tóm tắt + trỏ AGENTS.md) | File này có độ phủ rộng nhất mọi surface (VS Code/JetBrains/GitHub.com/CLI); AGENTS.md chỉ được VS Code Chat, coding agent, code review, CLI hỗ trợ (docs.github.com custom-instructions-support, 2026-09-03) |

### Claude Code — phiên mở tại repo code khác

Ba bước (làm lại khi đổi máy / cài lại Claude Code):

1. Copy khối trong `CLAUDE_MD_SNIPPET.md` vào `~/.claude/CLAUDE.md`.
2. Đặt pointer `CLAUDE.local.md` vào root từng repo nguồn theo
   `shared/templates/claude-local-pointer.md.tpl` + thêm vào `.git/info/exclude`
   (đặt dần cho từng repo khi khai quật).
3. Cấp quyền truy cập KB cho mọi phiên Claude Code mở tại repo code khác —
   thêm vào `~/.claude/settings.json` (đã setup 2026-08-10):

```json
{
  "permissions": {
    "additionalDirectories": [
      "<hub>/kb/knowledge-base"
    ]
  }
}
```

Hành vi: phiên mở tại bất kỳ repo nào cũng **đọc** được KB không bị prompt;
**ghi** vào KB vẫn theo permission mode hiện tại của phiên. Thay thế tạm thời
cho 1 phiên: `claude --add-dir <đường dẫn KB>` hoặc lệnh `/add-dir` giữa phiên.

## Graph layer (2026-09-23)

Lớp graph truy vấn được, sinh tự động (derive-only, 0 token LLM) — spec và plan nằm trong
`agents-doc/` (chỉ có trên máy người viết, không commit).

| Thành phần | Lệnh / vị trí |
|---|---|
| Knowledge graph + partition theo project | `scripts/build_index.py` → `index/graph/_global.json`, `index/graph/<project>.json`, `index/graph/_build-report.md` |
| Code graph 1 component | `scripts/build_code_graph.py --repo <path> --project <slug> --component <repo>` → `graph/code/<slug>--<repo>.json` (commit) |
| Merge + bridge edge (HAS_CODE, RESOLVES_TO, CALLS, PROVISIONS) | chạy trong `build_index.py`, đọc `graph/code/` |
| MCP server 8 tool (`kb_entity`, `kb_neighbors`, `kb_impact`, `kb_trace`, `kb_find`, `kb_compare`, `kb_status`, `kb_sql`) | `kb-mcp/server.py`; đăng ký client: `kb-mcp/clients.md`; `.mcp.json` ở root repo cho phiên mở tại KB |
| Catalog cross-project (package+version, middleware, host, tf resource type, env var name) | sinh lúc merge vào `index/graph/_global.json` layer `catalog`; hỏi bằng `kb_find` / `kb_compare` với `project="*"` |
| Test | `.venv/bin/pytest -q tests` |

Khi nào build lại: sửa KB → `build_index.py` (như trước). Code repo đổi đáng kể → `build_code_graph.py` cho
component đó rồi `build_index.py`; MCP tự reload theo mtime, báo `code_graph_stale` khi HEAD repo local khác
`generated_from`. Đọc `index/graph/_build-report.md` sau mỗi build: unmatched/dynamic calls và secret dùng
trong code chưa document là **tín hiệu để cập nhật KB**, không phải lỗi build.
