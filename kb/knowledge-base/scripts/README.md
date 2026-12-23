# Scripts

## Yêu cầu

- Python 3.9+
- Dependency khai trong `requirements.txt` ở root KB (PyYAML cho `build_index.py`; networkx, mcp,
  tree-sitter cho graph layer / `kb-mcp`):

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

Hai script export chỉ dùng stdlib, không cần cài thêm gì.

## `build_index.py` — sinh index + validate

```bash
python3 scripts/build_index.py
```

- Quét `projects/**/_meta.yaml` + `projects/**/*.md`, parse frontmatter.
- Validate theo `shared/vocabulary.yaml` — giá trị lạ (vd `cloudrun` thay vì `cloud-run`) → **lỗi build, index không được ghi**.
- ADR: thiếu `status`/`summary` → **lỗi build**.
- Warning (không chặn build): thiếu `updated`, ADR còn trường `commits` (đã bỏ 2026-09-16), ADR `proposed` quá 30 ngày, `related`/`supersedes` trỏ file không tồn tại, file không có frontmatter, thiếu `_meta.yaml`.
- Output: `index/projects.yaml` + `index/decisions.md` (decision log, 1 dòng/ADR) + `index/verification-report.md`.
- Output graph (2026-09-22, derive-only từ index đã validate): `index/graph/_global.json` (knowledge layer mọi project),
  `index/graph/<project>.json` (partition: knowledge + sau này code/bridge), `index/graph/_build-report.md`.
  Id trùng khác type hoặc edge nối 2 project → lỗi build, graph không được ghi. Test: `.venv/bin/pytest -q tests`.
- Tùy chọn: `--stale-after-days N` (mặc định 90) — ngưỡng cảnh báo "verified nhưng cũ"; `--proposed-max-age-days N` (mặc định 30).

**Chạy sau MỌI lần thêm/sửa file KB**, trước khi commit.

> **`index/` KHÔNG nằm trong git** (từ 2026-09-24, xem
> `shared/decisions/2026-09-24-untrack-generated-index-artifacts.md`). Nó là hàm của toàn bộ KB
> nên mọi nhánh rebuild đều conflict. Quy trình dev: sửa doc nguồn → `kb_refresh.py` → commit
> **chỉ** `projects/`, `shared/`, `graph/code/`. Đừng bao giờ `git add index/`.

### Gắn git hook (khuyến nghị, một lần mỗi clone)

Hook đã commit sẵn trong `knowledge-base/.githooks` — `pre-commit` (validate frontmatter),
`post-merge` + `post-checkout` (rebuild `index/` sau mỗi pull, chạy nền ~2 s). Bật:

```bash
git config core.hooksPath knowledge-base/.githooks   # hoặc: scripts/kb_refresh.py --install-hooks
```

Git cố tình không tự bật hook khi clone, nên đây chỉ là lớp tiện lợi. Lớp bảo đảm thật là
**MCP server tự chạy `build_index.py` lúc khởi động** khi `index/` thiếu hoặc cũ hơn doc
(tắt bằng `autobuild_index: false` trong `kb-mcp/kb-mcp.config.yaml`).

Khi KB lên remote (org EMU), thêm bước tương đương vào GitHub Actions:
chạy `build_index.py`, fail PR nếu validate lỗi.

## `build_code_graph.py` — code graph của 1 component repo (2026-09-23)

```bash
.venv/bin/python scripts/build_code_graph.py \
  --repo ~/projects/acme/acme-web \
  --project acme --component acme-web
# → graph/code/acme--acme-web.json (commit vào KB); --extractors ts_js,express,nextjs,http_call,env_scan để override auto-detect;
#   --exclude GLOB thêm loại trừ (mặc định: node_modules, dist, build, .next, .nuxt, .output, .turbo, coverage, vendor, *.min.js)
```

- Đọc file theo `git ls-files` tại HEAD của repo (header `generated_from` = hash, `dirty` nếu working tree bẩn; `generated_at` = commit time → 2 lần build cùng commit byte-identical).
- Không lưu body code; env file chỉ lấy giá trị dạng URL http(s), lọc tên `KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL` (quyết định 9.2 trong plan).
- Output > 10 MB → lỗi. Chạy lại cho component vừa sửa code đáng kể; sau đó `build_index.py` để merge vào partition (G3).

## `kb_refresh.py` — LỆNH CHÍNH trước mỗi phiên (2026-09-23)

```bash
.venv/bin/python scripts/kb_refresh.py [--status | --all | --install-hooks]
```
Chỉ build lại code graph của component có HEAD khác `generated_from`, rồi `build_index.py` (index + partition + SQLite) khi cần; in bảng stale/dirty. Xem README root.

## `build_all_code_graphs.py` — rollout mọi component (2026-09-23)

```bash
.venv/bin/python scripts/build_all_code_graphs.py [--only acme] [--no-index]
```
Đọc map `repos` trong `kb-mcp/kb-mcp.config.yaml`, build từng component (bỏ qua đường dẫn không tồn tại), rồi chạy `build_index.py` để merge. Toàn bộ 35 component ~17 s.

## `export_confluence.py` — kéo Confluence về raw

```bash
export CONFLUENCE_BASE_URL="https://<site>.atlassian.net/wiki"
export CONFLUENCE_EMAIL="you@example.com"
export CONFLUENCE_API_TOKEN="<token>"

# Cách dùng chính: kéo nguyên subtree của hub page dự án về folder dự án
python3 scripts/export_confluence.py --project delta --parent-page-id <page-id> --follow-links

# Các mode khác
python3 scripts/export_confluence.py --page-ids 12345 67890   # đúng các page chỉ định
python3 scripts/export_confluence.py --space-key PROJ          # toàn bộ page trong space
```

| Flag | Ý nghĩa |
| --- | --- |
| `--project <slug>` | Lưu vào `_imports/raw/<slug>/`. Slug **phải tồn tại** trong `projects/` (chặn gõ nhầm) — chạy khai quật repo trước. Vị trí folder chính là mapping tài liệu→dự án. |
| `--parent-page-id <id>` | Kéo page + **toàn bộ page con cháu** trong page tree (đệ quy, có pagination). |
| `--follow-links` | Kéo thêm page được **link trong body** (cả link URL lẫn link nội bộ theo title): sâu 1 cấp, chỉ cùng space, khử trùng lặp, in danh sách page đã theo để review. |
| `--out <dir>` | Chỉ định output thủ công (không dùng chung với `--project`). Không có cả hai → mặc định `_imports/raw/confluence/`. |

Output: `<page-id>-<slug>.html` + `.json`
(field `version.when` trong JSON → điền `source.source_updated` khi chưng cất).

Lưu ý: khối "Related content" cuối trang Confluence là gợi ý tự động của UI,
không nằm trong nội dung page — không export được và không cần.

## `export_gdrive.py` — kéo Docs/Sheets/Slides về raw (KHÔNG dùng trong quy trình hiện tại)

> **Trạng thái: dự phòng.** Không cấp được API token cho tài khoản Google cá nhân,
> nên tài liệu Drive **tải tay** từ Drive UI (Docs → Markdown, Sheets → xlsx,
> Slides → PDF) vào `_imports/raw/<slug>/`, kèm `_sources.md` ghi URL gốc + ngày
> sửa cuối — xem quy trình mục 4 trong `PROMPTS.md`. Script giữ lại phòng khi
> sau này có service account / token hợp lệ.

```bash
gcloud auth login --enable-gdrive-access
export GDRIVE_ACCESS_TOKEN="$(gcloud auth print-access-token)"

python3 scripts/export_gdrive.py --file-ids <fileId1> <fileId2>
```

| Loại | Export |
| --- | --- |
| Google Docs | `.md` |
| Google Sheets | `.xlsx` (bản gốc, giữ formatting) + `.csv` từng tab |
| Google Slides | `.pdf` |

Output: `_imports/raw/gdrive/` + sidecar `.json` (field `modifiedTime` → `source.source_updated`).

> Cả hai script export đọc credential **từ biến môi trường** — không bao giờ hardcode, không commit token.
