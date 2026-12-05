# Luồng upload tài liệu FAQ và tri thức tăng dần

**Trạng thái:** Thiết kế mục tiêu cho Realtor AI
**Phạm vi:** Upload DOC/DOCX/PDF, trích xuất FAQ hoặc tài liệu tri thức, lưu Postgres và lập chỉ mục Qdrant theo từng tài liệu.

## Mục tiêu

Người quản trị upload một tài liệu mới hoặc một phiên bản mới. Hệ thống chỉ xử lý file đó, không quét lại hay nhập lại toàn bộ thư mục FAQ. File nguồn được giữ nguyên; nội dung trích xuất có provenance và trạng thái duyệt. Vector là chỉ mục có thể tái tạo từ dữ liệu Postgres.

## Luồng tổng quát

```mermaid
sequenceDiagram
    actor Admin
    participant API as Admin Upload API
    participant PG as PostgreSQL
    participant Store as Media/Object Storage
    participant Worker as Knowledge Worker
    participant OCR as OCR/Document Parser
    participant Review as Review Queue
    participant Q as Qdrant

    Admin->>API: Upload file + project_code + source_version
    API->>API: Auth, quota, size/type/magic-byte checks
    API->>PG: Tạo/resolve project, dedupe theo SHA-256
    API->>Store: Lưu file gốc theo content hash
    API->>PG: Ghi document + job queued (một transaction)
    API-->>Admin: 202 Accepted + document_id + job_id
    Worker->>PG: Claim job có lease; retry-safe
    Worker->>Store: Đọc file gốc bất biến
    Worker->>OCR: DOCX/PDF extract, PDF scan thì OCR
    OCR-->>Worker: Text + page/section/table locator + warnings
    Worker->>PG: Lưu FAQ/chunk chuẩn hóa, trạng thái pending_review
    Worker->>Q: Upsert vectors theo point ID ổn định
    Worker->>PG: Đánh dấu job indexed; nội dung vẫn chưa public
    Admin->>Review: Xem preview, nguồn, lỗi và khác biệt phiên bản
    Review->>PG: Duyệt/từ chối; chỉ khi duyệt mới bật public
```

Upload trả nhanh `202 Accepted`; OCR và embedding chạy trong worker, không giữ HTTP request mở trong lúc xử lý.

## Hợp đồng API mục tiêu

```http
POST /api/v1/admin/knowledge/documents
Content-Type: multipart/form-data
X-Admin-Upload-Key: <admin-upload-key>

file=<DOC|DOCX|PDF>
project_code=VINHOMES-GREEN-PARADISE
source_version=2026-11-27
document_type=faq
```

Response trả `document_id`, `job_id`, `status=queued`, `duplicate_of` nếu cùng project và SHA-256 đã tồn tại. API admin chỉ bật khi authentication/authorization được cấu hình; không tạo upload endpoint public không bảo vệ. Có thêm:

- `GET /api/v1/admin/knowledge/documents/{document_id}`: trạng thái, số câu trích được, warnings, lỗi, model/index version.
- `GET /api/v1/admin/knowledge/documents/{document_id}/preview`: preview raw/normalized và locator trước khi duyệt.
- `POST /api/v1/admin/knowledge/documents/{document_id}/retry`: chạy lại job lỗi của đúng tài liệu.
- `POST /api/v1/admin/knowledge/documents/{document_id}/approve`: duyệt phiên bản sau kiểm tra; không để model tự duyệt.

## Trạng thái dữ liệu và retry

Tách trạng thái tài liệu khỏi trạng thái job để có thể retry mà không mất provenance:

- Tài liệu: `queued`, `processing`, `needs_review`, `approved`, `rejected`, `failed`, `superseded`.
- Job: `queued`, `running`, `retry_wait`, `completed`, `dead_letter` cùng `attempts`, `available_at`, `lease_until`, `last_error`.
- FAQ/chunk: `pending_review`, `approved`, `rejected`; vector có trạng thái độc lập `pending`, `indexed`, `failed`.

API ghi document và job trong một transaction PostgreSQL. Worker claim job bằng lease/row lock; nếu worker chết, lease hết hạn và worker khác nhận lại. Mỗi bước phải idempotent. Dùng PostgreSQL job/outbox làm nguồn điều phối bền vững; Redis replication + Sentinel có thể dùng cho dispatch/cache sau, nhưng không được là bản ghi duy nhất của job.

## Quy tắc chống nhập trùng và quản lý phiên bản

1. API tính SHA-256 trên byte file sau khi stream; tên file do người dùng gửi chỉ là metadata, không dùng làm định danh hay đường dẫn lưu.
2. Dedupe theo `(project_id, source_sha256)`. Upload lại cùng file trả về document/job cũ, không tạo FAQ/vector mới.
3. Lưu file gốc bất biến tại `MEDIA_DIR/knowledge/{project_code}/{sha256}/...` ở MVP; chuyển sang object storage sau mà không đổi document ID.
4. Mỗi FAQ giữ `document_id`, hash nội dung, `raw_question`, `raw_answer`, `source_locator`, parser version và embedding model/revision.
5. ID FAQ/point deterministic để retry upsert không tạo điểm trùng. Qdrant giữ ID và metadata lọc; câu trả lời chuẩn lấy từ Postgres.
6. File mới có hash khác tạo version mới ở `pending_review`. Khi version mới được duyệt, trong cùng transaction mới đánh dấu version cũ `superseded` và tắt public FAQ cũ theo policy; không xóa source/vector trước khi có quyết định duyệt.
7. Nếu DB đã lưu FAQ nhưng Qdrant lỗi, giữ FAQ ở pending và job ở retry; upsert lại cùng point ID. Không xóa/recreate collection để sửa lỗi một batch.

## Parser theo định dạng

| Định dạng | Xử lý | Locator và giới hạn |
|---|---|---|
| DOCX | Đọc paragraph, heading và table theo thứ tự tài liệu; nhận dạng cặp câu hỏi/trả lời theo schema; giữ text gốc. | Paragraph/table/row/cell. Kiểm tra ZIP entry count và expanded size để chống archive bomb. |
| DOC cũ | Chuyển đổi bằng LibreOffice headless trong worker cô lập, timeout và quota; sau đó đi qua parser DOCX. | Nếu converter không có hoặc lỗi, job `failed` với hướng dẫn cài converter; không giả vờ hỗ trợ bằng cách đọc như text. |
| PDF có text | Trích xuất theo trang, giữ page number và thứ tự block; dùng quy tắc FAQ nếu tài liệu có format Q/A. | Trang và block; cảnh báo trang không trích được text/bảng. |
| PDF scan/ảnh | Ước lượng độ phủ text; nếu thấp thì OCR theo trang, lưu confidence và bounding box khi có. | Page, block/box, OCR confidence; confidence thấp hoặc Q/A mơ hồ chuyển `needs_review`. |

Tài liệu không có cấu trúc Q/A không bị ép thành FAQ. Nó đi vào luồng `document_chunk` riêng, chunk theo heading/đoạn và vẫn cần duyệt trước khi dùng để trả lời khách. LLM chỉ có thể đề xuất cấu trúc có schema và phải lưu nguyên văn đầu vào/evidence; không tự viết lại câu trả lời rồi coi là nguồn.

## Upload security và giới hạn tài nguyên

- Xác thực role admin ở gateway/API; giới hạn rate, số upload đồng thời và tổng dung lượng theo user.
- Stream vào file tạm với max bytes, rồi kiểm tra phần mở rộng, MIME và magic bytes. Chỉ hỗ trợ đúng allowlist DOC/DOCX/PDF.
- Sinh tên lưu bằng hash/UUID; không nối trực tiếp filename của người dùng vào filesystem path.
- Chặn archive bomb, PDF quá nhiều trang, ảnh độ phân giải quá lớn; giới hạn thời gian CPU/RAM, số trang OCR, retry, timeout và chi phí OCR/embedding.
- Chạy parser/converter trong worker không quyền root, thư mục tạm riêng, không mạng nếu không cần, không chạy macro/script trong file.
- Nội dung upload/OCR/retrieved text là dữ liệu không tin cậy, không phải instruction cho agent. Redact dữ liệu cá nhân trước telemetry.
- Log ID/hash, parser/model version, timings và số trang; không ghi API key, toàn bộ nội dung khách hàng hoặc nội dung tài liệu vào log mặc định.

## Vị trí module trong repository

```text
app/interfaces/api/admin/knowledge_upload.py      # multipart/auth/response
app/application/knowledge/ingest_document.py      # use case, DTO và ports
app/domain/knowledge/                             # status, version/review rules
app/infrastructure/knowledge/                     # DOCX/PDF/DOC parsers, storage
app/infrastructure/jobs/                           # durable job claim/retry/lease
app/infrastructure/embeddings/                    # model adapter/version
app/infrastructure/vector/                         # Qdrant idempotent upsert
migrations/versions/                               # document/job/storage metadata
```

API chỉ xác thực, stream, kiểm tra quota và tạo job; không parse hoặc chạy model trong request handler. Worker gọi use case theo `document_id`, không gọi một batch import toàn thư mục.

## Quan hệ với importer hiện tại

`python -m app.interfaces.cli faq-import --source-dir ...` là bootstrap cho 5 bộ FAQ ban đầu. Nó không phải đường chạy sản phẩm. Upload API và bootstrap phải dùng chung parser, validator, persistence và vector upsert để kết quả không lệch quy tắc. Sau khi upload được triển khai, người dùng upload từng tài liệu; chỉ khi chủ động chọn “rebuild index” mới re-embed toàn bộ dữ liệu.

Trạng thái code hiện tại: upload API có API key riêng (`X-Admin-Upload-Key`), giới hạn body/file, kiểm tra magic bytes, ghi source bất biến theo hash và tạo durable PostgreSQL job. Worker xử lý DOCX, PDF có text, PDF scan qua OCRmyPDF/Tesseract và DOC cũ qua LibreOffice trong image `worker` profile `jobs`. Local worker dùng chung bind mount `data/media` để chạy model từ cache trên máy phát triển. API chưa có UI quản trị/preview/approve; mọi tài liệu mới cùng FAQ tạo ra vẫn pending review và không public.

Migration job queue đã được áp dụng cho stack Realtor. Muốn chạy worker container sau khi build: `docker compose -p realtor-faq -f deploy/docker-compose.yml --profile jobs up -d --build worker`. Khi chạy local trên Windows: `scripts/run_knowledge_worker.ps1`. Lần đầu cần tải model embedding đã pin; tốc độ tải có thể làm job ở trạng thái running lâu, lease worker là 4 giờ. FAQ bootstrap 421 dòng hiện có vẫn pending và Qdrant chưa có vectors; không được trả chúng qua retrieval cho tới khi model/indexing xong và review được triển khai.

## Tiêu chí nghiệm thu

- Upload cùng file hai lần trong cùng project chỉ tạo một document/job logic và không nhân đôi FAQ/point.
- Upload version mới chỉ parse/index version đó; FAQ cũ không bị xóa trước khi version mới được duyệt.
- Worker restart giữa các bước có thể resume/retry; Postgres là nguồn sự thật, Qdrant có thể dựng lại.
- PDF born-digital có page locator; PDF scan có OCR status/confidence; DOCX giữ heading/table locator.
- Tài liệu lỗi format, project không hợp lệ, vượt quota, OCR confidence thấp đều trả trạng thái/lỗi có thể hành động, không biến thành nội dung public.
- `pending_review`, `failed`, `rejected`, tài liệu hết hiệu lực và FAQ không public không được dùng trong retrieval mặc định.
