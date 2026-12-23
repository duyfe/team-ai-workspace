---
title: Phase 1 — Knowledge layer trong project workspace
status: implemented
updated: 2026-12-23
---
**TL;DR:** Mỗi project workspace có thêm lớp `.ai/knowledge/`: tài liệu hệ thống có frontmatter kiểm được, controlled vocabulary, trạng thái verify do người xác nhận, ADR có `status` + `summary`, và index sinh tự động trên từng máy. Toàn bộ là stdlib (`know.py`), nên mọi teammate đều chạy được mà không cần hub. Không có graph, MCP hay chuyển dữ liệu KB (Phase 3–4), cũng không đổi gate lifecycle (Phase 2).

# Phase 1 — Knowledge layer trong project workspace

## 1. Bối cảnh và mục tiêu

Hiện tại tri thức của một project nằm ở hai nơi không nói chuyện với nhau:

- **Workspace:** `context/03-project/*.md`, `context/02-team/tech-stack.md`, `decisions/adr-*.md`, `memory/facts.md`. Markdown tự do, frontmatter chỉ có `title / tags / updated / status`, không ai kiểm tra, không biết cái nào đáng tin. Agent phải mở nguyên file mới trả lời được.
- **KB (`kb/`):** frontmatter theo vocabulary, có validator, `verification.status`, ADR MADR, và index dạng một-dòng-mỗi-mục. Nhưng nó là một module riêng: phải `aiw export` / `aiw candidates` để đi qua lại.

Phase 1 đưa **cơ chế** của KB vào chính workspace (chưa chuyển dữ liệu). Kết quả mong muốn:

1. Một câu hỏi về hệ thống ("env prod chạy ở đâu", "ADR nào nói về auth") trả lời được từ **một file index** + **một file tài liệu**, kèm mức tin cậy.
2. Tài liệu sai cú pháp, sai vocabulary hoặc chứa secret bị chặn bằng script, không dựa vào prompt.
3. Chỉ người mới đánh dấu được `verified`, giống quy tắc hard gate.
4. Workspace con hiện có chuyển sang được bằng một lệnh, chạy lại an toàn.

## 2. Phạm vi

| Trong Phase 1 | Ngoài Phase 1 (phase sau) |
|---|---|
| Layout `.ai/knowledge/`, `_meta.yaml` nhiều component | Code graph, MCP, catalog xuyên dự án (Phase 3) |
| Frontmatter schema cho tài liệu và ADR, vocabulary | Gate Define / Plan / Ship / Learn đọc knowledge (Phase 2) |
| `know.py`: `check`, `index`, `status`, `verify`, `new`, `find` | Chuyển dữ liệu 16 project của `kb/` vào workspace, xoá `kb/`, `export`, `candidates` (Phase 4) |
| Index sinh tự động trong `.ai/index/` (không commit) | `aiw <p> import` + skill chưng cất tài liệu (Phase 4) |
| Quy tắc tra cứu knowledge-first cho agent | `install.sh` cho nhiều repo code (Phase 3, khi graph cần) |
| `aiw <p> migrate knowledge` cho workspace con hiện có | |
| `doctor.sh`, `share.sh`, `aiw status` biết về knowledge | |

`aiw export` vẫn chạy như cũ trong Phase 1 (ghi vào `context/kb/`). `know.py` bỏ qua `context/kb/`. Hai nguồn song song là chấp nhận được cho tới Phase 4 (§10 R4).

## 3. Layout

```
overlay/.ai/
├── knowledge/
│   ├── README.md                  managed — cái gì thuộc knowledge, schema, quy tắc tra cứu
│   ├── vocabulary.yaml            managed — vocabulary chung (generic, không tên client)
│   ├── vocabulary.local.yaml      seed    — giá trị riêng của project (chỉ thêm, không bớt)
│   ├── _meta.yaml                 seed    — project + components + urls
│   ├── domain.md                  seed    — tài liệu cấp project (component: project)
│   ├── <component>/               một folder cho mỗi component trong _meta.yaml (= một repo code)
│   │   ├── architecture.md
│   │   ├── tech-stack.md
│   │   ├── codebase-map.md
│   │   ├── env-vars.md            (tuỳ có)
│   │   └── decisions/             ADR chỉ chạm component này
│   ├── decisions/                 ADR cấp project (chạm ≥2 component: khai `affects`)
│   └── _imports/
│       ├── _sources.md            committed — nguồn gốc tài liệu gốc (link Drive / Confluence)
│       ├── raw/                   gitignored
│       └── converted/             gitignored
├── index/                         gitignored, sinh bởi know.py index
│   ├── knowledge.md               một dòng mỗi tài liệu
│   ├── decisions.md               một dòng mỗi ADR
│   ├── verification.md            dashboard độ tin cậy
│   └── knowledge.json             bản máy đọc (cho aiw status, Phase 3)
└── templates/knowledge/           managed — doc.md, adr.md, _meta.yaml
```

Component mặc định khi tạo workspace mới: `{{CODE_REPO}}`.

**Ranh giới Work / Knowledge** (giữ bộ lọc phạm vi của KB):

| Vào `knowledge/` | Ở lại lớp Work (`context/`, `tasks/`, `features/`, `memory/`) |
|---|---|
| Kiến trúc, tech stack, env, codebase map, domain, ADR | Project brief (mốc, rủi ro, phạm vi hợp đồng), kế hoạch, MD, phân công |
| Sự thật về hệ thống, chỉ đổi khi hệ thống đổi | Quy trình team: coding conventions (branch / commit / PR), DoD, glossary |
| | `memory/facts.md`: hộp thư nhanh, dọn hằng tháng vào knowledge hoặc `rules.md` |

Bảng chuyển file (dùng cho template mới và cho `migrate`):

| Hiện tại | Sau Phase 1 |
|---|---|
| `context/03-project/architecture.md` | `knowledge/<component>/architecture.md` |
| `context/03-project/codebase-map.md` | `knowledge/<component>/codebase-map.md` |
| `context/02-team/tech-stack.md` | `knowledge/<component>/tech-stack.md` |
| `context/03-project/domain.md` | `knowledge/domain.md` |
| `decisions/adr-*.md` | `knowledge/decisions/adr-*.md` (giữ tên cũ) |
| `context/03-project/project-brief.md`, `context/02-team/*` còn lại, `context/01-org/*` | giữ nguyên |

## 4. Frontmatter schema

### 4.1 Cú pháp: tập con YAML, parser stdlib

`flow.py` và mọi script workspace là stdlib-only. Vì vậy `know.py` có parser cho một **tập con YAML** đủ cho frontmatter của KB hiện tại:

- Hỗ trợ: map lồng nhau theo thụt lề, list `- x`, list chứa map (`- name: a`), flow collection `[a, b]` / `{k: v}` lồng nhau và viết trên nhiều dòng, scalar thường / có nháy đơn / nháy kép (kể cả nhiều dòng), block scalar `|` `>` với chomping `-` `+`, `true|false|null|~`, số nguyên, số thực, comment `#` (ngoài chuỗi có nháy), dòng trống. Dữ liệu KB thật dùng cả block scalar lẫn flow collection nhiều dòng, nên phải hỗ trợ.
- Ngày tháng giữ nguyên dạng chuỗi `YYYY-MM-DD`. Số có số 0 đứng đầu (`010`) giữ là chuỗi, khác PyYAML (PyYAML đọc thành số bát phân), có chủ đích.
- Không hỗ trợ: anchor / alias / tag, chỉ báo thụt lề của block scalar (`|2`), complex key `? `, nhiều document, tab để thụt lề. Gặp những thứ này → **ERROR kèm số dòng**, không đoán.
- Ngưỡng cảnh báo đổi được trong `_meta.yaml`: `settings: {proposed_max_days: 30, verified_max_days: 90}`.

`vocabulary.yaml` và `_meta.yaml` cũng dùng đúng tập con này.

### 4.2 Tài liệu (mọi `.md` trong `knowledge/` trừ `README.md`, `decisions/`, `_imports/`)

| Field | Bắt buộc | Quy tắc |
|---|---|---|
| `title` | ✔ | |
| `component` | ✔ | Bằng tên folder chứa file, hoặc `project` cho file ở gốc `knowledge/`. Phải có trong `_meta.yaml` |
| `scope` | ✔ | Vocabulary `doc_scope` (architecture, tech-stack, codebase-map, env-vars, cicd, api, data-model, integration, conventions, domain, overview) |
| `summary` | ✔ | 1–2 câu, đưa nguyên văn vào index. Thay cho việc agent phải mở file |
| `updated` | ✔ | `YYYY-MM-DD` |
| `verification.status` | ✔ | `unverified` · `verified` · `partially-verified` · `stale` |
| `verification.verified_by` / `verified_at` | khi `verified` hoặc `partially-verified` | Tên trong TEAM.md §2 / ngày. Chỉ `know.py verify` ghi |
| `verification.verified_against` | tuỳ | Short hash của repo code lúc verify |
| `verification.notes` | tuỳ | Các điểm lệch tìm được |
| `tags` | tuỳ | Tự do |
| `environments.<env>.{runtime,deploy,access_control,url,…}` | tuỳ | `runtime` / `deploy` / `access_control` theo vocabulary |
| `integrations` | tuỳ | List tự do |
| `secrets[]` | tuỳ | `name`, `location` (vocabulary `secret_location`) bắt buộc. `env_var`, `envs`, `role` tuỳ. **Chỉ tên và vị trí, không bao giờ giá trị** |
| `source.{origin,url,source_updated,imported}` | khi tài liệu đến từ import | `origin` theo vocabulary. Có `source` mà `verification.status: verified` thiếu `verified_by` → ERROR |

Field `status: draft|active` cũ của workspace bỏ đi trong knowledge: `verification.status` thay thế nó. Dòng `**TL;DR:**` trong thân vẫn giữ để người đọc; index dùng `summary`.

### 4.3 ADR (`knowledge/decisions/*.md`, `knowledge/<component>/decisions/*.md`)

| Field | Bắt buộc | Quy tắc |
|---|---|---|
| `title`, `date`, `summary` | ✔ | `summary` 1–2 câu: vấn đề + phương án chọn + lý do |
| `status` | ✔ | `proposed` · `accepted` · `rejected` · `deprecated` · `superseded` (MADR) |
| `type` | ✔ | `architecture` · `incident-fix` · `cicd` · `dependency` · `security` · `process` |
| `affects` | ✔ với ADR cấp project | List component |
| `feature` | tuỳ | `F<NNN>`, nối với lifecycle (Phase 2 dùng) |
| `supersedes`, `superseded_by`, `related`, `prs`, `tags` | tuỳ | Tham chiếu phải tồn tại |

Tên file ADR mới: `YYYY-MM-DD-<slug>.md`. Lấy theo KB vì nhiều người viết ADR song song không tranh số. Validator chấp nhận cả `adr-NNNN-<slug>.md` cũ; `adr-0000-template.md` chuyển sang `templates/knowledge/adr.md`.

### 4.4 `_meta.yaml`

```yaml
project: <slug>                 # khớp kb_project của aiw khi có
components:
  <component>:                  # = tên folder trong knowledge/
    repo_url: <url hoặc org/repo>
    primary_devs: [<TEAM.md name>, …]
urls:
  prod: <url>
```

## 5. `know.py` (`.ai/scripts/know.py`, stdlib, Python ≥ 3.8)

Cùng phong cách với `flow.py`: một file, UTF-8 trên Windows, đường dẫn tính từ `AI = Path(__file__).parent.parent`, `--json` cho các lệnh đọc.

| Lệnh | Làm gì | Exit |
|---|---|---|
| `know.py check [--strict]` | Kiểm tra mọi file theo §4 + §5.1. In `ERROR` / `WARN` có `path:line` | 1 nếu có ERROR (`--strict`: cả WARN) |
| `know.py index [--quiet]` | Chạy `check`; hết ERROR thì ghi `.ai/index/*`. Có ERROR thì **không ghi**, giữ index cũ | như `check` |
| `know.py status [--json]` | Đếm theo trạng thái verify, ADR `proposed` quá hạn, tài liệu verified quá cũ, index có cũ so với nguồn không | 0 |
| `know.py verify <path> --by NAME --status verified\|partially-verified\|stale [--against HASH] [--note TEXT]` | Ghi duy nhất khối `verification:` của file, giữ nguyên mọi dòng khác. Từ chối nếu NAME không có trong TEAM.md | 1 nếu từ chối |
| `know.py new doc <component> <scope>` · `new adr "<title>" [--component C] [--feature F012]` | Tạo file từ `templates/knowledge/`, không bao giờ ghi đè. Doc mới mang `unverified`, ADR mới mang `proposed` | |
| `know.py find <text> [--component C] [--scope S] [--status S]` | Tìm trong index (title, summary, tags, path). Index thiếu hoặc cũ thì tự build trước | 0 |

### 5.1 Các kiểm tra của `check`

| Mức | Kiểm tra |
|---|---|
| ERROR | Frontmatter không parse được, hoặc dùng cú pháp ngoài tập con (§4.1) |
| ERROR | Thiếu field bắt buộc; giá trị ngoài `vocabulary.yaml` ∪ `vocabulary.local.yaml` |
| ERROR | `component` không khớp folder hoặc không có trong `_meta.yaml`; folder component không khai trong `_meta.yaml` |
| ERROR | Nội dung khớp mẫu secret (cùng danh sách `SECRET_PATTERNS` với `bin/aiw.py`, chép sang vì workspace chạy độc lập); `secrets[]` có key `value` |
| ERROR | `verified` / `partially-verified` thiếu `verified_by`, hoặc `verified_by` không có trong TEAM.md |
| ERROR | `vocabulary.local.yaml` xoá hay đổi một giá trị của vocabulary chung (chỉ được thêm) |
| WARN | File `.md` trong `knowledge/` không có frontmatter → không vào index |
| WARN | ADR `proposed` quá 30 ngày; `superseded` thiếu `superseded_by`; tham chiếu ADR không tồn tại |
| WARN | `verified_at` cũ hơn 90 ngày (đổi được bằng `settings.verified_max_days` trong `_meta.yaml`) |
| WARN | Giá trị `integrations` chỉ xuất hiện ở một file và gần giống một giá trị khác (typo, theo KB) |

### 5.2 Định dạng index

`index/knowledge.md`, một dòng mỗi tài liệu, nhóm theo component:

```
| Path | Scope | Verify | Updated | Summary |
|---|---|---|---|---|
| knowledge/web/architecture.md | architecture | verified (An, 2026-12-01) | 2026-12-01 | Next.js trên Cloud Run, … |
```

`index/decisions.md` theo đúng kiểu `decisions.md` của KB: bảng `proposed` đặt trước, sau đó `accepted`, rồi các trạng thái còn lại; mỗi dòng là ngày · trạng thái · loại · title · summary · path.

`index/verification.md`: số lượng theo trạng thái, danh sách `unverified` / `stale` / verified quá cũ.

`index/knowledge.json`: `{generated_at, sources_hash, docs[], decisions[], counts}`. `sources_hash` là sha256 của (path, mtime, size) mọi file nguồn; `status` so sánh với nó để biết index có cũ không.

## 6. Agent dùng knowledge thế nào

Quy tắc đặt ở `knowledge/README.md` (managed, nên đồng bộ được). Thêm **một dòng** vào `overlay/CLAUDE.md` (managed, preload) để agent biết nó tồn tại; không preload thêm file nào.

1. **Câu hỏi về hệ thống** (env, URL, runtime, deploy, kiến trúc, ADR) → đọc `.ai/index/knowledge.md` / `decisions.md` **trước**. Index thiếu hoặc cũ → `python3 .ai/scripts/know.py index`. Không có quyền chạy → `know.py find`.
2. Mở đúng **một** tài liệu index trỏ tới.
   - `verified` → trả lời, ghi nguồn (path + trạng thái), dừng.
   - `unverified` / `stale` / `partially-verified` → vẫn trả lời nhưng nói rõ trạng thái. Chỉ đối chiếu code khi user yêu cầu, hoặc khi fact đó quyết định một hành động rủi ro (deploy, xoá, đổi hạ tầng).
3. Knowledge không có → nói "knowledge chưa có mục này", đề xuất `know.py new doc …`.
4. **Viết code** → vẫn như cũ: `codebase-map.md` (giờ ở `knowledge/<component>/`) trước, rồi mới tới code.
5. AI không bao giờ chạy `know.py verify` khi người đó chưa nói rõ trong cuộc trò chuyện, cùng quy tắc với `flow.py gate`.

Cập nhật `TEAM.md` §5 rule 1–2 và 7, `INDEX.md` mục Context / Decisions, `AGENTS.md` dòng codebase-map. Đây là file seed: template mới có ngay, workspace cũ nhận qua `migrate` (§7).

## 7. `aiw <p> migrate knowledge [--dry-run]`

Lệnh mới trong `bin/aiw.py`, chạy một lần cho workspace con đã có. Không chạy lệnh git nào; user tự xem diff rồi commit.

1. Từ chối nếu workspace có thay đổi chưa commit trong `overlay/.ai/` (để diff của migrate tách bạch). In lệnh `git status` cho user.
2. Tạo `knowledge/`, `_meta.yaml` (component = `CODE_REPO` trong `.aiw/config.json`), `vocabulary.local.yaml` rỗng, `_imports/_sources.md`.
3. Chuyển file theo bảng §3. File đích đã tồn tại → bỏ qua và báo (chạy lại an toàn).
4. Thêm frontmatter còn thiếu: `component`, `scope` (suy từ tên file), `summary` (lấy từ dòng `**TL;DR:**`, rỗng thì ghi `TODO` → `check` báo lỗi để người điền), `verification: {status: unverified}`. Bỏ `status: draft|active`. ADR: map `Status:` trong thân sang `status`, TL;DR sang `summary`, thêm `type: architecture` và in danh sách để người sửa.
5. Viết lại đường dẫn cũ → mới trong các file seed: `INDEX.md`, `TEAM.md`, `AGENTS.md`, `rules.md`, `tasks/*/plan.md`, `playbooks/*`, `governance/*`, `retros/*`. In từng chỗ đã thay. Chuỗi không khớp chính xác thì không đụng.
6. Không đụng: `context/kb/`, `features/`, `tasks/*/progress.md`, `memory/`, `status/`.
7. Chạy `know.py check` và in kết quả. Có ERROR (thường là `summary: TODO`) vẫn coi là migrate xong, vì việc còn lại là của người.

Các file managed (skills, `lifecycle.md`, `templates/feature/RETRO.md`, `.gitignore`, `scripts/*`) đến qua `aiw sync` như bình thường. Thứ tự hướng dẫn: `aiw <p> sync` → `aiw <p> migrate knowledge`.

## 8. Các thay đổi khác trong template và aiw

| File | Thay đổi |
|---|---|
| `template/.aiw-managed` | Thêm `overlay/.ai/knowledge/README.md`, `overlay/.ai/knowledge/vocabulary.yaml` |
| `template/.gitignore` | Thêm `/overlay/.ai/index/`, `/overlay/.ai/knowledge/_imports/raw/`, `/overlay/.ai/knowledge/_imports/converted/` |
| `template/overlay/.ai/knowledge/**`, `templates/knowledge/**` | Mới (§3, §4) |
| `template/overlay/.ai/context/03-project/{architecture,codebase-map,domain}.md`, `context/02-team/tech-stack.md`, `decisions/*` | Chuyển vào `knowledge/` |
| `template/overlay/.ai/scripts/know.py` | Mới (§5) |
| `template/overlay/.ai/scripts/gen-codebase-map.sh` | Ghi vào `knowledge/<component>/codebase-map.md` |
| `template/overlay/.claude/skills/{req,define,plan,learn}/SKILL.md`, `workflows/lifecycle.md` (hàng 07), `templates/feature/RETRO.md` | Đổi đường dẫn sang `knowledge/`. Không đổi logic gate (Phase 2) |
| `template/overlay/CLAUDE.md` | Thêm một dòng trỏ tới `knowledge/README.md` |
| `template/scripts/doctor.sh` | `know.py check`: ERROR → FAIL, WARN → WARN |
| `template/scripts/share.sh` | Sau khi pull: `know.py index --quiet` (best-effort, lỗi không làm hỏng share) |
| `template/docs/01-overview.md`, `05-maintenance.md`, `template/README.md` | Mô tả lớp knowledge |
| `bin/aiw.py` | `migrate knowledge`; `aiw status` / `aiw <p> status` thêm cột knowledge (`know.py status --json`, như `flow_json`) |
| `README.md` (hub) | Mục "Feature lifecycle (design notes)": thêm dòng nguồn gốc lấy từ KB |

`init.sh` và `render()` trong `bin/aiw.py` đổi tên thêm biến đường dẫn `__CODE_REPO__` (folder component mặc định `knowledge/__CODE_REPO__/`), và `init.sh` chmod `know.py`. `aiw candidates` (bỏ ở Phase 4) quét cả `knowledge/**/decisions/` và tài liệu trong `knowledge/` để không mất ADR trong giai đoạn chuyển tiếp. Title trong frontmatter có chứa `{{PROJECT}}` phải đặt trong nháy kép; `know.py new` tự quote title khi cần.

## 9. Acceptance criteria

- **AC-1** Given một workspace mới tạo bằng `init.sh`, When chạy `know.py check`, Then exit 0 và mọi file mẫu trong `knowledge/` đều vào index.
- **AC-2** Given một tài liệu có `runtime: cloudrun` (không có trong vocabulary), When chạy `know.py check`, Then exit 1 và in `path:line` cùng giá trị sai. Given giá trị đó được thêm vào `vocabulary.local.yaml`, When chạy lại, Then exit 0.
- **AC-3** Given frontmatter dùng anchor `&a`, tab thụt lề hoặc `|2`, When chạy `check`, Then ERROR kèm số dòng, và không có exception Python.
- **AC-4** Given tập frontmatter trong `kb/knowledge-base/projects/` trên máy dev, When parse bằng parser của `know.py` và bằng PyYAML, Then hai kết quả bằng nhau cho mọi file (so sánh bằng script trong scratchpad, không commit dữ liệu project).
- **AC-5** Given một tài liệu chứa chuỗi khớp `SECRET_PATTERNS`, When chạy `check` hoặc `index`, Then ERROR và index không được ghi.
- **AC-6** Given một tài liệu `verification.status: verified` mà `verified_by` không có trong TEAM.md, When chạy `check`, Then ERROR.
- **AC-7** Given `know.py verify <path> --by An --status verified --against abc1234`, When chạy, Then chỉ khối `verification:` thay đổi (diff đúng các dòng đó). Given `--by` một tên không có trong TEAM.md, Then từ chối, exit 1, file không đổi.
- **AC-8** Given có ERROR, When chạy `know.py index`, Then `.ai/index/` giữ nguyên bản cũ. Given hết ERROR, Then `knowledge.md`, `decisions.md`, `verification.md`, `knowledge.json` được ghi, và `knowledge.md` có đúng một dòng cho mỗi tài liệu có frontmatter.
- **AC-9** Given index đã build và sau đó một tài liệu được sửa, When chạy `know.py status --json`, Then `index_stale: true`.
- **AC-10** Given ADR `status: proposed` với `date` cách đây 31 ngày, When chạy `check`, Then WARN, exit 0.
- **AC-11** Given một workspace con theo layout cũ, có thay đổi tuỳ biến trong `INDEX.md`, When chạy `aiw <p> migrate knowledge`, Then file chuyển đúng bảng §3, đường dẫn trong file seed được viết lại, phần tuỳ biến khác của `INDEX.md` giữ nguyên. Chạy lần hai: không có thay đổi nào.
- **AC-12** Given workspace con có thay đổi chưa commit trong `overlay/.ai/`, When chạy `migrate knowledge`, Then từ chối và không đổi file nào.
- **AC-13** Given template mới, When chạy `aiw <p> sync --dry-run` trên workspace con cũ, Then `knowledge/README.md`, `vocabulary.yaml`, `know.py`, `templates/knowledge/*` hiện là file mới; không file seed nào bị đụng.
- **AC-14** Given workspace đã cài vào repo code, When chạy `scripts/doctor.sh`, Then có dòng kết quả cho knowledge check (ok / FAIL / WARN).
- **AC-15** Given template sau thay đổi, When chạy `bin/aiw leaks`, Then 0 leak (`vocabulary.yaml` không nhắc client, project hay repo thật).
- **AC-16** Given mọi thay đổi, When chạy `python3 -m unittest discover -s tests -v`, Then test cũ (`test_aiw.py`, `test_flow.py`) và test mới `test_know.py` đều pass.

## 10. Rủi ro

| # | Rủi ro | Giảm thiểu |
|---|---|---|
| R1 | Parser tập con hiểu khác PyYAML → dữ liệu KB chuyển sang ở Phase 4 bị sai lặng lẽ | AC-4 so sánh trên toàn bộ dữ liệu thật; cú pháp ngoài tập con thì ERROR chứ không đoán |
| R2 | `migrate` viết lại đường dẫn trong file seed tuỳ biến → làm hỏng nội dung | Chỉ thay chuỗi khớp chính xác; từ chối khi có thay đổi chưa commit; in từng chỗ đã thay; `--dry-run` |
| R3 | Thêm dòng preload trong `overlay/CLAUDE.md` tốn token mọi phiên | Đúng một dòng, trỏ tới README; index không preload |
| R4 | Phase 1–3 có hai nguồn: `context/kb/` (export) và `knowledge/` | `know.py` bỏ qua `context/kb/`; INDEX ghi rõ `context/kb/` là bản cũ; Phase 4 xoá |
| R5 | Teammate quên build index → agent đọc index cũ | `share.sh` tự build sau pull; `find` tự build; `status` báo `index_stale`; quy tắc §6 bảo agent build khi cũ |
| R6 | `verify` sửa frontmatter bằng stdlib làm vỡ format | Chỉ thay khối `verification:` theo thụt lề; AC-7 kiểm diff đúng các dòng đó; test có comment và key nằm sau khối |

## 11. Giả định và câu hỏi mở

- **Đã giả định:** `_imports/raw` và `converted` chỉ để local (gitignored), chỉ commit `_sources.md` (quyết định 2 trước đó, mình nghiêng về hướng này). Nếu chọn Git LFS, chỉ đổi `.gitignore` và `.gitattributes`.
- **Không ảnh hưởng Phase 1:** project chỉ có knowledge (quyết định 1) và việc graph chỉ chạy ở máy có hub (quyết định 3). Hai việc đó chốt trước Phase 3–4.
- **Hỏi:** ADR mới dùng tên theo ngày (`YYYY-MM-DD-<slug>.md`, như KB) thay cho số thứ tự `adr-NNNN`? Spec đang chọn tên theo ngày vì nhiều người viết song song.
- **Hỏi:** ngưỡng cảnh báo verified quá cũ là 90 ngày, và ADR `proposed` quá 30 ngày (như KB). Có giữ không?

## 12. Thứ tự làm và kiểm chứng

1. `know.py`: parser + `check` + `index` + `status`, test parser và các kiểm tra (AC-2…AC-10). Chạy AC-4 trên dữ liệu KB thật.
2. Layout template + vocabulary + templates + `verify` / `new` / `find`. Đổi đường dẫn trong skills, docs, seed (AC-1, AC-7, AC-15).
3. `doctor.sh`, `share.sh`, `.gitignore`, `.aiw-managed` (AC-13, AC-14).
4. `aiw migrate knowledge` + cột knowledge trong `aiw status` (AC-11, AC-12).
5. Toàn bộ test + `bin/aiw leaks` + thử thật trên một workspace con: sync → migrate → check (AC-16).
