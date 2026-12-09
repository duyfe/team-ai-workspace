# KB — Knowledge Base quản lý dự án + KB Graph (engine trong team-ai-workspace)

Repo này là knowledge base trung tâm cho các dự án tôi quản lý (docs-as-code trong `knowledge-base/`) cộng một
lớp **graph truy vấn được** qua MCP server `kb-graph`, để agent (Claude Code, Gemini CLI, Copilot, Codex) trả lời
câu hỏi về hạ tầng, kiến trúc, luồng gọi và tương quan giữa nhiều dự án mà không phải mở từng repo code.

## Trước mỗi phiên làm việc — 1 lệnh

```bash
aiw refresh                 # từ thư mục aiw của team
```

> Engine KB là một phần của repo aiw. Repo công cụ (template) không chứa dữ liệu; mỗi team clone về, `aiw init --name … --remote …`,
> tự tạo dữ liệu (hoặc `aiw import <KB cũ>`) và chia sẻ bằng `aiw share`.

Lệnh này làm toàn bộ việc cần thiết và chỉ làm phần đang cũ: build lại code graph của component có commit mới,
build lại index + partition + SQLite nếu KB doc hoặc code graph đổi, rồi in bảng trạng thái. Không có gì cũ thì
in "nothing to rebuild" và kết thúc trong 1–2 giây. MCP server tự nạp lại file mới, không cần khởi động lại.

Tuỳ chọn:

| Lệnh | Khi nào |
|---|---|
| `kb_refresh.py --status` | chỉ xem cái gì cũ, không đổi gì |
| `kb_refresh.py --all` | ép build lại toàn bộ 35 component (~20 s), dùng sau khi sửa extractor |
| `kb_refresh.py --install-hooks` | một lần: cài git hook để KB tự build index khi commit và mỗi repo code tự build code graph sau commit/merge — sau đó gần như không cần chạy lệnh trên nữa |

Gợi ý alias: `alias kb-refresh='python3 ~/projects/team-ai-workspace/kb/knowledge-base/scripts/kb_refresh.py'`.

## Xem graph bằng mắt

```bash
python3 ~/projects/team-ai-workspace/kb/knowledge-base/scripts/kb_viewer.py      # mở http://127.0.0.1:8765/viewer/
```

Viewer local (canvas + d3-force) đọc thẳng `index/graph/*.json`: chọn partition ở dropdown (`_global` = knowledge + catalog
mọi project, hoặc một project để thấy code layer), tìm node có gợi ý, nhấn node để node + láng giềng sáng lên (hop 1/2)
và panel phải hiện type, project, id, evidence, edge gom theo loại (nhấn láng giềng để nhảy), kéo thả node, pan/zoom,
chip legend để ẩn/hiện type (Shift+nhấn: chỉ hiện type đó), nút Fit / phím F, Esc bỏ chọn. URL giữ `#project=…&node=…`
để chia sẻ.

## Cài đặt một lần (máy mới)

```bash
cd ~/projects/team-ai-workspace
bin/aiw init                    # thư mục dữ liệu + kb-mcp.config.yaml (kb_root của máy này) + in lệnh venv / MCP
python3 -m venv kb/knowledge-base/.venv && kb/knowledge-base/.venv/bin/pip install -r kb/knowledge-base/requirements.txt
bin/aiw refresh --all
cd kb/knowledge-base

# đăng ký MCP cho client đang dùng (chi tiết mọi client: knowledge-base/kb-mcp/clients.md)
KB=$PWD; PY=$KB/.venv/bin/python; SRV=$KB/kb-mcp/server.py; CFG=$KB/kb-mcp/kb-mcp.config.yaml
claude  mcp add --transport stdio kb-graph --scope user -- $PY $SRV --config $CFG
gemini  mcp add -s user kb-graph $PY $SRV --config $CFG
copilot mcp add kb-graph -- $PY $SRV --config $CFG
```

Rồi copy khối trong `knowledge-base/CLAUDE_MD_SNIPPET.md` vào `~/.claude/CLAUDE.md` và đặt pointer
`CLAUDE.local.md` vào root từng repo code theo `knowledge-base/shared/templates/claude-local-pointer.md.tpl`.

## Trong phiên: agent dùng gì

Agent tự chọn theo quy tắc trong `AGENTS.md` §6, bạn chỉ cần đặt câu hỏi. Tham khảo:

| Câu hỏi | Tool MCP |
|---|---|
| Fact đơn (GCP project, URL, env, vị trí secret) | không cần MCP — `knowledge-base/index/projects.yaml` |
| Form/API X gọi vào đâu, controller nào xử lý, debug lỗi từ form | `kb_trace` |
| Kiến trúc component gồm gì, route/middleware/env var nào | `kb_neighbors` |
| Đổi/rotate X ảnh hưởng gì | `kb_impact` |
| Dự án nào dùng package/middleware/host/env var X, so sánh version | `kb_find`, `kb_compare` với `project="*"` |
| Câu hỏi mới chưa có tool nào cover | `kb_sql` (SQL chỉ đọc trên graph) |
| Graph có cũ không, cần build lại chưa | `kb_status` |

Mọi kết quả có `kb_index_stale` hoặc `code_graph_stale` nghĩa là chạy lại lệnh refresh ở trên.

## Cấu trúc

| Đường dẫn | Vai trò |
|---|---|
| `knowledge-base/projects/<slug>/` | tri thức chưng cất theo project / component (frontmatter + markdown), ADR trong `decisions/` |
| `knowledge-base/index/` | index sinh tự động: `projects.yaml`, `decisions.md`, `verification-report.md`, `graph/` (partition JSON + SQLite + `_build-report.md`), `graph-benchmark.md` |
| `knowledge-base/graph/code/` | code graph từng component, sinh từ repo local bằng tree-sitter (0 token LLM) |
| `knowledge-base/kb-mcp/` | MCP server + config + hướng dẫn đăng ký client |
| `knowledge-base/viewer/` | graph viewer HTML (chạy qua `scripts/kb_viewer.py`) |
| `knowledge-base/scripts/` | `kb_refresh.py` (lệnh chính), `build_index.py`, `build_code_graph.py`, `build_all_code_graphs.py`, `run_graph_benchmark.py`, export Confluence |
| `knowledge-base/tests/` | `.venv/bin/pytest -q knowledge-base/tests` |
| `AGENTS.md` | quy tắc duy nhất cho mọi agent; `CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md` chỉ trỏ về đây |
| `agents-doc/` | spec, plan, blueprint cho agent implement (local, không commit) |

Chi tiết vận hành KB (khai quật, import Confluence, verify, ADR): `knowledge-base/README.md`.
