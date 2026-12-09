---
# KB meta-decision: no project/component — this folder is NOT scanned by build_index.py.
type: architecture
status: accepted
date: 2026-09-22
summary: "Thêm khối `secrets:` (name/location/env_var/envs/role — KHÔNG value) vào frontmatter component để graph layer sinh USES_SECRET/DEFINES_SECRET/STORED_IN/RESOLVES_TO tất định; đồng thời chốt 4 tiền đề cho graph: bỏ node Commit và edge TOUCHES ở v1, node Integration sinh từ giá trị thực (không thêm vào vocabulary), env_scan chỉ lấy giá trị URL http(s) từ file env git-tracked, graph phân vùng theo project ngay từ đầu."
tags: [kb, secrets, frontmatter, graph-layer, build-index, mcp]
related: [2026-09-16-drop-adr-commits-field, 2026-09-15-adr-frontmatter-status-summary-decision-log]
prs: []
environments_affected: []
---

# Khối `secrets:` trong frontmatter và các tiền đề cho KB Graph layer

## Bối cảnh

`agents-doc/KB_GRAPH_SPEC.md` (2026-09-22) yêu cầu graph derive-only sinh các edge
`USES_SECRET`, `STORED_IN` từ "khối `secrets:` trong file component" và `RESOLVES_TO`
(EnvVar ↔ Secret). Đối chiếu KB thật cùng ngày:

| Quan sát | Số liệu |
| --- | --- |
| File component có khối `secrets:` | 0 / 140 |
| Secret đã được document dạng bảng markdown trong `env-vars.md` | acme (3 repo), beta (contact), ... |
| ADR còn trường `commits` (nguồn của `EVIDENCED_BY`/`TOUCHES` theo spec) | 0 — đã bỏ 2026-09-16 |
| ADR có `prs` | 6 / 22 |
| Giá trị `integrations` đang dùng / có trong vocabulary | 30 / 0 (không có key `integrations`) |
| KB lưu giá trị env var (spec plan §3.2 giả định có) | Không — chỉ lưu `environments.<env>.url` của component đích |

Không có nguồn máy đọc được cho secret thì `kb_impact("rotate secret X")` — câu demo số 3 —
trả về rỗng. Phân tích đầy đủ: `agents-doc/plans/KB_GRAPH_IMPLEMENTATION_PLAN.md` mục 2.

## Quyết định

1. **Khối `secrets:`** trong frontmatter file component (thường `env-vars.md`), schema:
   `- {name, location, env_var?, envs?, role?, notes?}`. `name` là id trong kho secret,
   `location` theo vocabulary mới `secret_location` (`secret-manager | github-actions |
   aws-secrets-manager | local-file`), `role` theo `secret_role` (`uses` mặc định | `defines`
   cho repo IaC chỉ tạo vỏ secret). Validator: `name` có `=`/khoảng trắng/dài >128 → **error**
   (dấu hiệu dán nhầm value); `envs` không khai dưới `environments` → warning.
   Backfill ngay cho 4 file pilot: `acme/acme-contact-api`, `acme/acme-web`,
   `acme/acme-infra`, `beta/beta-contact`.
2. **Bỏ node `Commit` và edge `EVIDENCED_BY`→Commit; `TOUCHES` không làm ở v1.** Trường
   `commits` đã bỏ; `prs` chỉ có ở 6/22 ADR. `prs` giữ làm prop của node ADR. Khi có câu hỏi
   thật "ADR này chạm file nào" → sinh `TOUCHES` qua `git log --grep='(#<n>)' --name-only`.
3. **Node `Integration` sinh từ giá trị `integrations:` thực tế**, không thêm key vào
   vocabulary (101 file đang dùng 30 giá trị, thêm vocabulary = rủi ro fail build hàng loạt).
   Validator chỉ warning giá trị xuất hiện đúng 1 file **và** là biến thể chuỗi của giá trị khác đang dùng
   (bắt typo/alias, vd `contentful-extension` vs `contentful`); giá trị trùng tên component → bỏ qua vì đó là
   tham chiếu cross-component → graph sinh edge `INTEGRATES_WITH` Component→Component thay cho node.
4. **`env_scan` được đọc file env đã commit (`git ls-files`) nhưng chỉ giữ giá trị parse được
   thành URL http(s)**, bỏ biến có tên chứa `KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL`, strip
   userinfo. Mục đích duy nhất: biết env var URL (vd `NEXT_PUBLIC_CONTACT_API_URL`) trỏ tới
   component nào để sinh `CALLS`. Không phải để lấy secret — user duyệt với đúng điều kiện này.
5. **Graph phân vùng theo project từ bước đầu** (`index/graph/_global.json` + `<proj>.json`),
   không đi qua `graph.merged.json` rồi refactor.

## Lý do / Trade-off

- **Khai báo tay vs suy từ tên**: `RESOLVES_TO` có thể suy hoàn toàn từ trùng tên env var ↔ secret,
  nhưng dữ liệu thật cho thấy tên khác nhau (`ZENDESK_TOKEN` ↔ `zendesk_secret_key`, `ses_token`
  đọc qua API không có env var). Trường `env_var` optional cho phép `match: declared`; không có
  thì fallback `match: name`. Chi phí: vài dòng frontmatter mỗi component, nguồn đã có sẵn trong
  bảng markdown.
- **`role: defines`** thay vì thêm node type mới: repo infra tạo vỏ secret, không đọc — nếu để
  `USES_SECRET` thì `kb_impact` báo infra "phụ thuộc" secret, sai nghĩa. Một giá trị enum rẻ hơn
  một node type.
- **Không đưa `integrations` vào vocabulary** — trái với nguyên tắc "vocabulary trước, dùng sau"
  của KB, nhưng đây là trường free-form từ đầu và đang dùng như tag. Sẽ xét lại khi graph cho thấy
  cần chuẩn hóa (vd `cloud-storage` vs `google-cloud-storage`).
- **Đọc file env trong repo** là bước duy nhất chạm dữ liệu cấu hình thật. Ba lớp chặn (git-tracked,
  URL-only, lọc tên) được test bằng fixture chứa token giả; rủi ro còn lại: URL chứa token trong
  query string — chấp nhận ở v1, thêm strip query nếu gặp.

## Phòng ngừa

- `build_index.py` pass với 4 file có `secrets:`; `index/projects.yaml` chứa khối `secrets` để agent
  tra được không cần mở file.
- Test graph: fixture có `secrets:` → đúng số edge `USES_SECRET`/`DEFINES_SECRET`/`STORED_IN`;
  fixture env file chứa `API_KEY=abc` và `X=https://user:pw@host/` → EnvVar không có `url_values`
  cho `API_KEY`, `X` chỉ còn `https://host/`.
- Cập nhật: `shared/templates/component-doc.md.tpl`, `shared/vocabulary.yaml`, `scripts/build_index.py`,
  `scripts/README.md`; spec/plan sửa tại chỗ theo `agents-doc/plans/KB_GRAPH_IMPLEMENTATION_PLAN.md` mục 2.
