# Nguồn gốc tài liệu tải tay — `_imports/raw/<slug>/_sources.md`

<!-- Copy file nay thanh _imports/raw/<slug>/_sources.md va dien tung dong.
     Prompt chung cat (PROMPTS.md #2) doc file nay de dien frontmatter `source`
     cho cac file KHONG co sidecar .json (tuc file tai tay tu Google Drive).
     - File export bang script Confluence DA CO sidecar .json -> KHONG liet ke lai.
     - File thieu dong o day -> doc chung cat se mang source: null + #needs-review. -->

Project: `<slug>`

| File (đường dẫn tương đối trong folder này) | Origin | URL gốc | Sửa cuối | Ngày tải | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| specs/Example_CMS Structure.pptx | gslides | https://docs.google.com/presentation/d/<id> | 2025-07-16 | 2026-08-11 | Spec CMS; chủ tài liệu: <tên> |

## Ý nghĩa các cột

| Cột | Map vào frontmatter | Cách lấy |
| --- | --- | --- |
| File | — (khóa đối chiếu) | Đường dẫn tương đối tính từ `_imports/raw/<slug>/`, giữ nguyên tên file tải về |
| Origin | `source.origin` | `gdocs` \| `gsheets` \| `gslides` \| `excel` (theo `shared/vocabulary.yaml`) |
| URL gốc | `source.url` | **Không bắt buộc** — copy từ address bar. Chỉ đáng điền với doc còn được bảo trì: dùng khi phiên verify phát hiện lệch và cần báo quản lý cập nhật tài liệu gốc (link 1 click thay vì đi tìm lại trong Drive). Doc chết/one-off → bỏ trống, chưng cất sẽ điền `null` |
| Sửa cuối | `source.source_updated` | **Bắt buộc** — ngày sửa cuối TRÊN DRIVE (`File > Version history`, hoặc tooltip "Last edit was ...") — KHÔNG phải ngày tải, định dạng YYYY-MM-DD. Quyết định độ tin cậy + thứ tự verify trong report |
| Ngày tải | `source.imported` | Ngày download về máy, YYYY-MM-DD |
| Ghi chú | — (ngữ cảnh cho người + agent) | Tùy chọn: chủ tài liệu/người quản lý, tab quan trọng, mức độ cũ ("spec 2022, có thể lệch code") |
