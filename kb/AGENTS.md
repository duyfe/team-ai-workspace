# Quy tắc cho AI agent — Knowledge Base quản lý dự án

> File này là **nguồn quy tắc duy nhất** cho MỌI coding agent (Claude Code,
> Gemini CLI, GitHub Copilot, ...) khi làm việc với repo này.
> `CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md` chỉ là con trỏ về đây.

Repo này là knowledge base (KB) trung tâm cho các dự án tôi quản lý.
**Mục tiêu: mọi câu hỏi tri thức dự án (hạ tầng, kiến trúc, tech stack, deploy,
env, convention) phải trả lời được NGAY từ KB — không tốn token/thời gian scan
repo nguồn.**

## 1. Quy tắc tra cứu (BẮT BUỘC — KB-first)

0. **Trigger — phân loại câu hỏi trước khi đọc gì**:
   (a) **Fact đơn** (giá trị một thuộc tính: GCP project, URL/domain, env, runtime,
   deploy flow, vị trí secret, tên integration, convention) → đọc
   `knowledge-base/index/projects.yaml` **TRƯỚC TIÊN**. KHÔNG scan repo nguồn.
   (b) **Quan hệ / kiến trúc / luồng / ảnh hưởng / so sánh nhiều dự án** ("X gọi vào
   đâu", "kiến trúc component gồm gì", "đổi X ảnh hưởng gì", "dự án nào dùng Y",
   "controller nào xử lý form A") → gọi MCP `kb-graph` **TRƯỚC TIÊN** (§6), rồi mới
   mở đúng `file:line` graph trỏ. KHÔNG đọc index/component docs để tự ráp quan hệ.
1. Fact có trong KB và file mang `verification.status: verified` →
   **trả lời ngay từ KB**, ghi kèm nguồn (đường dẫn file + status). DỪNG —
   không đọc thêm, không đối chiếu source.
2. Index chưa đủ chi tiết → đọc đúng `projects/<slug>/_meta.yaml` + file trong
   component folder liên quan. Cần nữa → ripgrep trong phạm vi đã thu hẹp.
   KHÔNG đọc lan sang component/project khác.
3. Fact nằm trong file `unverified`/`stale` → vẫn trả lời từ KB nhưng nêu rõ
   trạng thái; chỉ đối chiếu code thật khi user yêu cầu verify hoặc fact này
   quyết định một hành động rủi ro (deploy, xóa, đổi hạ tầng).
4. KB **miss** (không có project/fact) → nói rõ "KB chưa có mục này", đề xuất
   khai quật/bổ sung; CHỈ scan repo nguồn khi user đồng ý.
5. Câu hỏi **mơ hồ** (không rõ dự án nào, component nào, env nào) →
   **HỎI LẠI user trước khi hành động** — không tự đoán rồi scan lung tung.

**Phạm vi nguyên tắc "code thật là nguồn sự thật"**: chỉ áp dụng cho khâu
khai quật / chưng cất / verify KB (đối chiếu document cũ với code đang chạy).
KHÔNG áp dụng cho khâu tra cứu — fact đã import và `verified` thì KB là điểm
trả lời đầu tiên để tiết kiệm chi phí.

## 2. Định tuyến từ repo code (phiên mở tại repo nguồn)

1. `git remote get-url origin` → chuẩn hóa về slug `org/repo`
   (bỏ tiền tố `git@github.com:` / `https://github.com/`, bỏ hậu tố `.git`)
   → đối chiếu với `repo_url` / `mirror_url` trong `index/projects.yaml`
   và `_meta.yaml` — **so sánh theo slug, không so sánh nguyên chuỗi URL**.
2. Không khớp → fallback: grep tên repo / tên folder trong index và các
   `_meta.yaml` (repo có thể chưa được khai quật nhưng thuộc một project
   đã có trong KB).
3. Vẫn không xác định được → HỎI user repo thuộc dự án nào — KHÔNG lặng lẽ
   bỏ qua KB để quay về scan source.

## 3. Cấu trúc & tìm kiếm 3 tầng (rẻ → đắt, dừng khi đủ)

1. **Index** — `knowledge-base/index/projects.yaml`: project × component × env
   × thuộc tính (gcp_project, url, runtime, deploy, tags, ...).
   Câu hỏi về **quyết định/ADR** ("ADR nào nói về X", "quyết định nào còn mở")
   → đọc `knowledge-base/index/decisions.md` (1 dòng/ADR: status, title,
   summary) TRƯỚC, chỉ mở file ADR khi summary chưa đủ.
2. **Component** — `knowledge-base/projects/<slug>/_meta.yaml` + file trong
   đúng component folder (`architecture.md`, `conventions.md`, `env-vars.md`,
   `decisions/`).
3. **Full-text** — ripgrep trong phạm vi đã thu hẹp.

## 4. Ghi vào KB

- Thay đổi code/config có **quyết định** đằng sau (root cause, trade-off) →
  ghi ADR vào `projects/<slug>/<component>/decisions/YYYY-MM-DD-<slug>.md`
  theo `shared/templates/adr.md.tpl`, khai `type` + `status` + `summary`
  (bắt buộc; `summary` 1–2 câu được index nguyên văn) + `tags` + `related`
  + `prs` (optional, chỉ số PR — KHÔNG ghi hash commit, đã bỏ trường `commits`
  2026-09-16). `status: proposed` khi thay đổi chưa merge/apply,
  chuyển `accepted` khi đã lên đích; đảo quyết định → ADR mới + `superseded`.
- Frontmatter chỉ dùng giá trị có trong `shared/vocabulary.yaml`.
- Sau mọi thay đổi KB: chạy `bin/aiw build` (= `build_index.py`) phải pass.
- **Engine và dữ liệu tách nhau** (từ 2026-12-07): engine KB nằm trong repo aiw. Ở **repo template** dữ liệu `projects/`, `graph/`, `_imports/` KHÔNG BAO GIỜ commit (file `.gitignore`
  trong từng thư mục). Ở **repo của team** (`bin/aiw init --name …`) dữ liệu được chia sẻ trong repo team
  bằng `bin/aiw share`. `index/` và `kb-mcp/kb-mcp.config.yaml` không commit ở đâu cả. Thay đổi
  **engine** (scripts, kb-mcp, viewer, tests, `shared/`) phải qua `bin/aiw leaks` (0 leak): engine không
  nhắc tên dự án, repo, tổ chức khách hàng hay đường dẫn máy; ví dụ dùng tên giả (`acme`, `beta`).
  Việc commit / push do user thực hiện.
- `index/` là output sinh ra, mỗi máy tự build (`bin/aiw refresh`); lý do lịch sử:
  `shared/decisions/2026-09-24-untrack-generated-index-artifacts.md`. `git status` của hub hiện file
  dữ liệu KB = `.gitignore` chưa ăn → dừng lại kiểm tra (`bin/aiw doctor`).
- **TUYỆT ĐỐI không ghi giá trị secret/API key/password/PII** — chỉ tên,
  vị trí (`Secret Manager @ project / secret-name`), hint/hash.

## 5. Ngôn ngữ

- Trao đổi/giải thích: tiếng Việt. Code, comment, tên biến: English only.

## 6. KB Graph (MCP server `kb-graph`: kb_entity / kb_neighbors / kb_impact / kb_trace / kb_find / kb_compare / kb_sql / kb_status)

Graph sinh tự động từ frontmatter đã validate + static analysis code (`scripts/build_index.py`,
`scripts/build_code_graph.py`), phân vùng theo project trong `knowledge-base/index/graph/`. Đăng ký client:
`knowledge-base/kb-mcp/clients.md`. Quy tắc dùng (áp cho MỌI agent):

- Progressive disclosure giờ là 4 tầng: (1) `index/projects.yaml` → (2) graph query → (3) mở đúng
  `file:line` graph trỏ → (4) ripgrep phạm vi hẹp. Câu hỏi về QUAN HỆ / KIẾN TRÚC / ẢNH HƯỞNG / LUỒNG
  → gọi graph TRƯỚC khi đọc file; không đọc lan man để "tự ráp" quan hệ.
- **Luôn truyền `project=<slug>`** (map `git remote get-url origin` ↔ `repo_url` trong index; component = tên
  repo, vd `comp:acme/acme-contact-api`). Câu CROSS-PROJECT ("dự án nào dùng package/middleware/host/
  env var X", "so sánh version framework", "các dự án cũ áp dụng biện pháp bảo mật gì") → `kb_find` /
  `kb_compare` với `project="*"`: tìm trên **catalog** (`_global.json`, layer catalog: package+version,
  middleware+số route, host gọi ra, terraform resource type, env var name per component) — không bao giờ trả
  internals code của project khác. Chưa có fact trong catalog → nói "catalog chưa trích", không grep repo.
- "Kiến trúc component X" → `kb_neighbors(id="comp:<proj>/<repo>", project=<proj>, depth=2)`.
- "Đổi/rotate X ảnh hưởng gì" → `kb_impact(id, project)`.
- "Form/API X gọi vào đâu, lỗi đi qua những gì" → `kb_trace(project, from_node)` TRƯỚC TIÊN, một call.
- CẤM đọc quá 2 file để "tự suy" quan hệ giữa các repo — quan hệ hỏi graph; file chỉ mở tại đúng `file:line`
  graph trỏ, sau khi có trace/subgraph.
- KHÔNG suy luận "không có edge = không có quan hệ": static analysis không thấy runtime wiring, dynamic dispatch,
  URL nối chuỗi. Kết luận phủ định phải nói rõ "theo graph tĩnh" và kiểm `stats.unmatched_calls` /
  `dynamic_calls` trong `index/graph/_build-report.md` trước khi nói "không".
- Kết quả có `caveats`, `confidence: medium`, `match: prefix|hostname|name`, `code_graph_stale` → nêu rõ mức
  tin cậy khi trả lời. `unverified/stale` từ tài liệu → nêu trạng thái như quy tắc §1.
- Câu hỏi mới không tool nào cover → `kb_sql(project, sql)`: SQL chỉ đọc (một SELECT/WITH, có recursive CTE) trên
  bản SQLite của partition; schema đóng ghi trong mô tả tool. Kết hợp `kb_find` để lấy id trước rồi SQL để join.
- Kết quả mang `kb_index_stale` (KB doc mới hơn graph) hoặc `code_graph_stale` (repo có commit mới hơn graph) →
  nêu rõ và đề nghị chạy **một lệnh** `python3 knowledge-base/scripts/kb_refresh.py`; `kb_status` liệt kê cái gì cũ.
  Không tự kết luận việc rủi ro trên graph stale.
- Graph là artifact sinh ra: KHÔNG sửa `index/graph/*.json`, `graph/code/*.json`, `*.sqlite` bằng tay.
- `index/` không nằm trong git — mỗi máy tự sinh. Ba lớp đảm bảo nó luôn tươi: MCP server tự chạy
  `build_index.py` lúc khởi động nếu thiếu/cũ; hook `post-merge`/`post-checkout` rebuild sau mỗi
  pull (bật một lần: `git config core.hooksPath knowledge-base/.githooks`, hoặc
  `kb_refresh.py --install-hooks`); `kb_refresh.py` là đường thủ công.
- Kết quả tool mang `kb_index_stale: true` kèm "index chưa build" → **KHÔNG được kết luận KB thiếu
  dự án và KHÔNG scan repo nguồn**; chạy `kb_refresh.py` rồi hỏi lại.
