# Prompts tái sử dụng

Ba prompt vận hành chính của KB, theo đúng thứ tự pipeline: khai quật → chưng cất → verify.
Copy nguyên khối, thay `<x>` / `<component>` bằng giá trị thật.

---

## 1. Prompt khai quật tri thức từ repo code (blueprint 6.4)

> Chạy **TRƯỚC** khi import tài liệu. Mở phiên Claude Code **tại repo code** —
> KB đã truy cập được sẵn nhờ `permissions.additionalDirectories` trong
> `~/.claude/settings.json` (xem README mục "Setup cho agent"); phiên đang chạy
> chưa có quyền thì gõ `/add-dir <đường dẫn KB>`.

```
Đọc repo này và sinh draft KB vào projects/<x>/<component>/:

1. architecture.md — stack, cấu trúc thư mục có chủ đích, thành phần chính
2. env-vars.md — quét toàn bộ biến môi trường: khai báo ở đâu (workflow env, Cloud Run
   env, terraform variables, .env.example), secret nào tham chiếu Secret Manager nào
   (CHỈ tên + vị trí, tuyệt đối không ghi value), biến bắt buộc/optional
3. conventions.md — lưu ý ngầm: pattern có chủ đích, chỗ code "kỳ lạ" kèm giả thuyết
   lý do (đánh dấu [GIẢ THUYẾT] nếu suy đoán), comment WARNING/HACK/TODO đáng chú ý,
   thứ tự thao tác bắt buộc (vd: chạy X trước terraform apply)
4. environments trong frontmatter — suy từ workflows + terraform: env nào deploy đi đâu

Dùng template shared/templates/component-doc.md.tpl, giá trị frontmatter phải nằm
trong shared/vocabulary.yaml.

Đánh dấu source.origin: repo-code, verification.status: verified,
verified_against: <commit hash hiện tại>. Điều KHÔNG chắc → tag #needs-review.

Nếu repo có Terraform: `terraform show -json` / state là sự thật tuyệt đối về infra
tại thời điểm sinh (nếu chạy được; nếu cần quyền thì output lệnh cho tôi chạy).

Sau khi sinh xong: chạy scripts/build_index.py, sửa cho pass, KHÔNG tự commit.
```

---

## 2. Prompt chưng cất tài liệu import (blueprint 6.2)

> Chạy **SAU** khi tài liệu đã nằm trong `_imports/raw/<slug>/` (export Confluence
> bằng script / tải tay từ Drive). Mở phiên Claude Code tại KB. Kết quả để user
> review diff trước khi commit.

```
Phiên chưng cất cho dự án <x>. Nguồn: _imports/raw/<x>/ (mapping tài liệu→dự án
đã chốt theo vị trí folder). Đích: projects/<x>/<component>/.

BƯỚC 0 — LỌC PHẠM VI (theo README mục "Phạm vi KB"):
- File/tab thuộc loại effort/estimation (人日/MD), schedule, phân công (Assign/
  担当者), 進捗/progress, meeting notes, báo giá, nhân sự → BỎ QUA, không convert.
- Google Sheets: quyết định theo TỪNG TAB — file spec hợp lệ vẫn có thể chứa tab
  quản lý (vd tab スケジュール, Estimation nằm cạnh tab 仕様-Spec, Sitemap, config).
- KHÔNG xóa gì trong raw. Cuối phiên xuất DANH SÁCH FILE/TAB ĐÃ BỎ QUA kèm lý do
  để tôi xác nhận không loại nhầm.

QUY TẮC CONVERT theo loại nguồn:
- Confluence (.html + sidecar .json): bảng thuộc tính (PJ code, URL theo env,
  admin URL, staff) → bóc thẳng vào _meta.yaml, KHÔNG convert thành bảng md;
  phần văn xuôi còn lại → body markdown. source_updated = version.when trong sidecar.
- Google Sheets (.xlsx tải tay): mỗi tab kỹ thuật xử lý riêng; tab dữ liệu lớn
  (sitemap...) → giữ .csv cạnh file md; file md chỉ chứa cấu trúc tổng quan +
  GIẢI MÃ FORMATTING (ô vàng/xám/gạch nghĩa gì, cột ○ là gì) — không suy ra được
  thì HỎI TÔI, ghi câu trả lời vào doc. Formatting là lớp nghĩa dễ mất nhất.
- Google Slides (.pdf tải tay): đọc layout + hình rồi TƯỜNG THUẬT thành prose
  markdown — không convert cơ học. Spec cũ nhiều năm → verification.status: stale.
- Google Docs (.md tải tay): giữ nội dung, chuẩn hóa frontmatter.
- Sơ đồ kiến trúc/flow → tái sinh thành Mermaid; ảnh gốc vào assets/, nhúng dưới
  sơ đồ kèm comment `<!-- original, imported YYYY-MM-DD, có thể outdated -->`.
  Screenshot → assets/ + bắt buộc 2-3 dòng alt-text mô tả nội dung.

SECRETS: tài liệu gốc có thể chứa credential thật (email/password trong slide
spec, API key trong tab config...) → TUYỆT ĐỐI không chép value vào KB. Chỉ ghi
tên + nơi cất (vd "account admin Contentful — giá trị xem password manager").

FRONTMATTER mỗi file output: theo shared/templates/component-doc.md.tpl, giá trị
phải nằm trong shared/vocabulary.yaml. verification.status: unverified (tài liệu
quá cũ → stale). Khối source với file Drive tải tay (không có sidecar): đọc từ
_imports/raw/<x>/_sources.md. Thiếu source_updated → để null + tag #needs-review;
url là optional — thiếu thì để null, KHÔNG cần needs-review.

Component đích: chọn theo nội dung, đối chiếu danh sách repo trong _meta.yaml.
Không chắc file thuộc component nào → HỎI, đừng đoán.

Sau khi xong: chạy scripts/build_index.py, sửa cho pass, KHÔNG tự commit.
```

---

## 3. Prompt phiên verify — đối chiếu doc vs code (blueprint 6.3)

> Chạy **SAU** khi đã import tài liệu. Mở phiên Claude Code **tại repo code**
> (cần git context + đọc workflows/config); KB truy cập được sẵn qua
> `permissions.additionalDirectories` — xem README mục "Setup cho agent".

```
Phiên verify cho projects/<x>/<component>/.

Với TỪNG file có verification.status: unverified hoặc stale, đối chiếu từng claim
kiểm chứng được với code/infra thật:

| Claim                        | Cách verify                                                     |
| ---------------------------- | --------------------------------------------------------------- |
| "prod deploy lên Cloud Run"  | đọc .github/workflows/*.yml, hoặc `gcloud run services list`    |
| "URL dev là ..."             | `curl -sI` + DNS/Cloud DNS record                                |
| "secret ở Secret Manager X"  | `gcloud secrets list --project=X`                                |
| "API connect Zendesk"        | grep codebase tìm SDK/endpoint                                   |
| "dev dùng basic auth"        | đọc middleware/config                                            |

Lệnh gcloud cần quyền → output lệnh cho tôi chạy, KHÔNG tự chạy.

Với mỗi file, cập nhật frontmatter:
- verification.status: verified | partially-verified | stale
- verification.verified_against: <commit hash repo lúc đối chiếu>
- verification.notes: khác biệt phát hiện được (doc nói gì, code thực tế là gì)

Cuối phiên, output DANH SÁCH LỆCH doc-vs-code (kèm bằng chứng: file, dòng,
commit hash) — đây là sản phẩm giá trị để báo phía quản lý cập nhật tài liệu gốc.

Sau đó: chạy scripts/build_index.py, sửa cho pass, KHÔNG tự commit.
```

---

## 4. Ghi chú vận hành — quy trình chuẩn cho mỗi dự án

1. **Khai quật repo** (prompt 1) → sinh `projects/<slug>/` từ code, `verified`.
2. **Tạo folder tài liệu thô**: `_imports/raw/<slug>/` — chỉ mức dự án, không chia
   sâu tới mức repo. **Vị trí folder chính là mapping tài liệu→dự án**, không cần
   triage/alias gì thêm.
3. **Đưa tài liệu** vào folder đó — chỉ chọn tài liệu trong Phạm vi KB (README);
   lọc lần 1 là con mắt của người chọn:
   - Confluence: `python3 scripts/export_confluence.py --project <slug> --parent-page-id <id hub> --follow-links`
     (script tự validate slug tồn tại trong `projects/`; xem scripts/README.md)
   - Google Drive: **tải tay** từ Drive UI — Docs → `File > Download > Markdown`,
     Sheets → `xlsx` (giữ mọi tab + formatting), Slides → `PDF`. Ghi URL gốc +
     ngày sửa cuối của từng file vào `_imports/raw/<slug>/_sources.md`
     (thay cho sidecar `.json`; prompt chưng cất đọc file này để điền `source`).
     (`scripts/export_gdrive.py` không dùng — không cấp được API token cá nhân;
     giữ lại làm dự phòng.)
4. **Chưng cất** (prompt 2) — lọc phạm vi lần 2 ở mức file/tab, convert vào
   `projects/<slug>/<component>/`, mọi file mang `source` + `verification.status:
   unverified` (tài liệu quá cũ → `stale`). Cần bước convert trung gian →
   dùng `_imports/converted/<slug>/` (mirror cấu trúc).
5. **Verify** (prompt 3) → cập nhật status, ghi danh sách lệch doc-vs-code.

- Mỗi dự án một loạt commit riêng, prefix `kb:`, user review diff trước khi commit.
- Tài liệu dùng chung nhiều dự án (hiếm): đặt vào dự án chính hoặc `_imports/raw/_shared/`.

Cấu trúc `_sources.md`: theo template `shared/templates/_sources.md.tpl` — một dòng
mỗi file tải tay, đủ 4 trường map vào frontmatter `source`:

| File | Origin | URL gốc | Sửa cuối | Ngày tải | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| specs/Example_CMS Structure.pptx | gslides | https://docs.google.com/presentation/d/... | 2025-07-16 | 2026-08-11 | Spec CMS |

(File Confluence export bằng script đã có sidecar `.json` — không liệt kê lại.)
