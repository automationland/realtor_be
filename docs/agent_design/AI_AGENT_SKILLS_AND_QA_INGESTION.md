# Bộ kỹ năng AI Agent và quy trình dữ liệu FAQ

**Trạng thái:** Bản đề xuất để duyệt trước khi nhập dữ liệu FAQ
**Ngày rà soát kỹ thuật:** 27/11/2026
**Phạm vi hiện tại:** Thiết kế năng lực agent, retrieval, tìm nhà và tư vấn; chưa đọc, chuyển đổi, nạp hoặc sửa nội dung trong 5 file FAQ được gửi.

## Mục tiêu và phạm vi

Thiết kế một nền tảng có hai luồng hội thoại: (1) học và ôn thi chứng chỉ môi giới; (2) tìm kiếm nhà ở, tư vấn căn và chuyển nhu cầu cho sale. Hai luồng có thể dùng chung hạ tầng hội thoại, xác thực, model gateway và kho lưu trữ, nhưng phải có state, tool, tri thức và quyền truy cập tách biệt.

Năm file FAQ có tên dự án Vinhomes Green Paradise, Vinhomes Hai Van Bay, Vinhomes Sai Gon Park, QTopia Phước Hải và La Pura. Tên file cho biết mỗi bộ dự kiến có 84 câu hỏi–trả lời; số lượng, cấu trúc và chất lượng thực tế sẽ chỉ được xác nhận trong giai đoạn xử lý sau khi thiết kế được duyệt.

## Hai agent và ranh giới nghiệp vụ

```mermaid
flowchart TB
    USER[Học viên / khách mua nhà] --> EDGE[WAF / reverse proxy: giới hạn thô]
    EDGE --> API[FastAPI: xác thực, quyền, quota và API]
    API --> ROUTER[Agent Router: xác định luồng]
    ROUTER --> LEARN[Learning Agent]
    ROUTER --> HOME[Housing Agent]

    LEARN --> LEARNTOOLS[Đánh giá đầu vào · lộ trình · luyện đề · chấm]
    LEARNTOOLS --> LKB[Tri thức học: FAQ · giáo trình · luật · ngân hàng câu hỏi]

    HOME --> HTOOLS[Thu thập nhu cầu · tìm căn · xếp hạng · giá · bản đồ]
    HTOOLS --> HKB[Tri thức nhà: FAQ dự án · pháp lý · phiếu giá]
    HTOOLS --> DB[(PostgreSQL + PostGIS + pgvector)]
    LKB --> DB
    HKB --> DB
    API -. quota phân tán / cache .-> REDIS[(Redis primary + replicas)]
    JOBWORKER[Worker jobs] <--> REDIS
    SENTINEL[3 Redis Sentinel: discovery/failover] -. monitor .-> REDIS

    DRIVE[Drive / tài liệu được duyệt] --> WORKER[Worker nhập liệu]
    WORKER --> REVIEW[Chuẩn hóa · kiểm tra · người duyệt]
    REVIEW --> DB

    HOME --> CONSENT[Khách xác nhận chuyển liên hệ]
    CONSENT --> LEAD[Lead service] --> CRM[Sale / CRM]
    REVIEW --> AUDIT[Audit · phiên bản · nguồn]
    DB --> AUDIT
```

Router chỉ phân tuyến theo ý định và trạng thái phiên. Mỗi agent chỉ được gọi use case thuộc phạm vi của mình. Không cho model truy cập SQL tùy ý, chọn giá ngoài dữ liệu, tự kết luận pháp lý hoặc tự gửi lead khi khách chưa đồng ý.

## Kỹ năng cho luồng học chứng chỉ môi giới

| Skill nghiệp vụ | Đầu vào | Đầu ra và ranh giới |
|---|---|---|
| `learning.intake` | Mục tiêu, ngày thi dự kiến, thời lượng học | Hồ sơ học tập có cấu trúc; hỏi thêm phần còn thiếu |
| `learning.diagnostic` | Chủ đề hoặc bài kiểm tra ngắn | Mức độ nền theo chủ đề; không tự tuyên bố đủ điều kiện dự thi |
| `learning.plan` | Kết quả đầu vào, lịch học | Lộ trình theo tuần/chủ đề, có thể điều chỉnh |
| `learning.tutor` | Câu hỏi của học viên | Giải thích dựa trên tài liệu đã duyệt; trích nguồn/điều khoản khi có |
| `learning.practice` | Chủ đề, độ khó, số câu | Câu luyện tập có nhãn nguồn: chính thức/được cấp phép hoặc AI tạo |
| `learning.grade` | Đáp án học viên, đáp án chuẩn | Điểm, giải thích, chủ đề sai; đáp án AI tạo không được gắn nhãn câu chính thức |
| `learning.progress` | Kết quả các lần làm | Tiến độ và đề xuất ôn lại; có thể dùng lịch ôn thích ứng |

## Kỹ năng cho luồng tìm kiếm và tư vấn nhà

| Skill nghiệp vụ | Đầu vào | Đầu ra và ranh giới |
|---|---|---|
| `housing.intake` | Ngân sách, khu vực, loại nhà, số phòng, thời điểm, ưu tiên | Hồ sơ tiêu chí có trường bắt buộc/tùy chọn; hỏi từng nhóm thông tin thiếu |
| `housing.search` | Bộ tiêu chí đã xác nhận | Danh sách căn qua SQL filter; loại căn không còn bán nếu trạng thái đáng tin cậy |
| `housing.match_rank` | Danh sách căn đã lọc, tiêu chí | Điểm có trọng số và lý do dễ hiểu; tiêu chí bắt buộc không được bù bằng điểm AI |
| `housing.price_compare` | Căn, bảng giá/phiếu giá, phương án thanh toán | Giá theo đúng cơ sở VAT/KPBT/ưu đãi, ngày hiệu lực, trạng thái duyệt và nguồn |
| `housing.cashflow` | Giá/phương án đã xác minh, lịch thanh toán | Dòng tiền theo thời điểm; không suy diễn lãi vay khi thiếu lãi suất/điều kiện |
| `housing.map_context` | Vị trí căn/dự án, vùng quan tâm | Tiện ích/khoảng cách và lớp bản đồ có nguồn, ngày cập nhật, CRS |
| `housing.cadastre_view` | Thửa đất hoặc vùng bản đồ | Hiển thị hình học được phép; phân biệt dữ liệu chính thức, tham khảo, chưa xác minh |
| `housing.explain` | Kết quả search/price/map từ tool | So sánh căn theo tiêu chí, giải thích điểm đạt/chưa đạt và nguồn |
| `lead.capture` | Khách muốn sale liên hệ | Xác nhận consent, cách liên hệ, nhu cầu và căn quan tâm rồi mới tạo lead |

## Kỹ năng nền dùng chung

- **`conversation.route`**: chọn đúng `learning` hoặc `housing`; khi không chắc thì hỏi lại, không gọi cả hai nhánh mặc định.
- **`knowledge.retrieve`**: bắt buộc lọc phạm vi (`domain`, dự án, loại tài liệu, ngày hiệu lực, trạng thái duyệt) trước semantic retrieval.
- **`knowledge.cite`**: trả nguồn ổn định gồm tài liệu, phiên bản, trang/mục/điều hoặc ID FAQ; không tạo citation khi không có evidence.
- **`source.check_validity`**: kiểm tra hiệu lực/ngày cập nhật; nội dung hết hạn hoặc chưa duyệt được trả về dạng cảnh báo hoặc chặn.
- **`human.review`**: dừng để người có thẩm quyền duyệt nội dung tri thức, bảng giá, OCR độ tin cậy thấp hoặc hành động ngoài có tác động.
- **`audit.record`**: lưu model/tool, nguồn truy xuất, phiên bản dữ liệu, quyết định và kết quả; giảm lưu dữ liệu cá nhân không cần thiết.
- **`feedback.collect`**: nhận đánh giá hữu ích/sai, gắn với phiên bản câu trả lời và nguồn để đưa vào tập đánh giá.

Đây là hợp đồng kỹ năng ở mức nghiệp vụ; không phải quyền cho LLM gọi tùy ý mọi adapter. Mỗi skill nên là use case typed, có schema request/response, timeout, giới hạn dữ liệu và lỗi dự kiến.

## Chuẩn dữ liệu FAQ và tri thức

### Mô hình chuẩn đề xuất

```json
{
  "faq_id": "stable-id",
  "domain": "housing",
  "project_code": "VINHOMES_GREEN_PARADISE",
  "question": "Câu hỏi nguyên bản",
  "answer": "Câu trả lời nguyên bản đã được duyệt",
  "intent": "location_and_connectivity",
  "topics": ["location", "transport"],
  "source_document_id": "document-id",
  "source_version": "2026-xx-xx",
  "source_locator": {"page": 1, "section": "..."},
  "valid_from": null,
  "valid_to": null,
  "verification_status": "pending_review",
  "reviewed_by": null,
  "reviewed_at": null,
  "raw_question": "Giữ nguyên văn bản nguồn",
  "raw_answer": "Giữ nguyên văn bản nguồn"
}
```

Dữ liệu lưu trong quan hệ là nguồn sự thật: câu hỏi, câu trả lời, mã dự án, topic, trạng thái duyệt, phiên bản và hiệu lực. Vector index là bản dựng có thể tái tạo, không phải nơi duy nhất giữ FAQ. Câu trả lời nên được lưu nguyên văn; mọi biên tập cần diff, người sửa và trạng thái duyệt.

### Các bước nhập FAQ sau khi được duyệt

1. **Manifest**: liệt kê file, project code dự kiến, hash, thời điểm nhập; giữ bản gốc chỉ đọc.
2. **Extract**: đọc paragraph/table trong DOCX, giữ thứ tự, heading, số câu và vị trí nguồn.
3. **Normalize nhẹ**: chuẩn hóa khoảng trắng/ký tự để tìm kiếm; giữ song song `raw_question`, `raw_answer`.
4. **Validate**: thiếu Q/A, trùng ID/số câu, câu trả lời rỗng, lỗi bảng, nhầm dự án, ký tự hỏng, citation thiếu.
5. **Review**: tạo báo cáo khác biệt và hàng cần người duyệt; không tự sửa nội dung thực chất.
6. **Publish**: chỉ bản được duyệt mới tham gia retrieval mặc định; lưu version và batch ID.
7. **Index**: lập chỉ mục keyword và embedding theo đúng domain/project; mỗi chunk giữ metadata nguồn.
8. **Evaluate**: chạy bộ câu hỏi chuẩn; so bản mới với baseline trước khi phát hành.

## Kỹ thuật truy xuất, trích dẫn và trả lời

1. **Phân vùng trước truy xuất**: FAQ dự án chỉ tìm trong đúng `project_code`; câu hỏi luật học thi chỉ tìm trong knowledge scope `learning`; không để vector similarity vượt quyền/phạm vi.
2. **Hybrid retrieval**: kết hợp exact/keyword và dense vector; hợp nhất ranking bằng Reciprocal Rank Fusion (RRF). pgvector hiện nêu rõ cách kết hợp với PostgreSQL full-text và RRF/cross-encoder. Không nên bắt đầu bằng vector-only cho FAQ ngắn có tên riêng, số liệu hoặc mã dự án.
3. **Reranking có điều kiện**: thêm cross-encoder/reranker sau khi baseline chứng minh recall tốt nhưng thứ tự top-k chưa tốt; đo latency/cost và chất lượng trước khi giữ lại.
4. **Answer from evidence**: dùng trích đoạn FAQ đã duyệt làm căn cứ; câu hỏi gần giống có thể trả nguyên văn hoặc diễn đạt nhưng phải giữ ý và kèm nguồn. Nếu không đủ evidence, hỏi làm rõ hoặc chuyển người.
5. **Freshness**: chính sách, tiến độ, giá và luật phải có version/validity. Retrieval filter bỏ tài liệu hết hạn; nếu thiếu ngày thì ghi rõ “chưa xác định hiệu lực”.
6. **No-answer path**: threshold và rule cho abstain được hiệu chỉnh từ tập đánh giá thật; không dùng một ngưỡng cosine chung cho mọi dự án.

Khuyến nghị khởi đầu là PostgreSQL full-text + `pgvector` trong cùng Postgres đã có, sau đó đo tải và chất lượng mới quyết định có cần vector DB riêng. pgvector hỗ trợ exact và approximate nearest-neighbor, HNSW/IVFFlat; HNSW đánh đổi bộ nhớ/thời gian dựng index với speed–recall. [Tài liệu pgvector](https://github.com/pgvector/pgvector)

## Kiến trúc triển khai trong repo

```text
app/
├── domain/
│   ├── housing/       tiêu chí, quy tắc xếp hạng
│   ├── learning/      tiến độ, lần làm, quy tắc học
│   ├── knowledge/     nguồn, hiệu lực, trạng thái duyệt
│   ├── leads/         consent và trạng thái lead
│   └── property/      dự án, căn, loại dữ liệu
├── application/
│   ├── agent/         router và luồng hội thoại
│   ├── housing/       intake, search, price, map, explain
│   ├── learning/      diagnostic, plan, practice, grade
│   ├── knowledge/     import, retrieve, cite, review
│   ├── leads/         capture, assign, handoff
│   ├── property/      inventory import
│   └── platform/      stats và shared operations
├── infrastructure/
│   ├── db/ drive/ ocr/ llm/ vector/ geo/ redis/ crm/ jobs/ observability/langfuse/
└── interfaces/
    ├── api/{public,learning,sale,admin,internal}/
    └── cli/
```

Giữ dependency hướng vào trong: interface gọi application; application phụ thuộc domain và port; infrastructure cài adapter theo port. Dùng **LangGraph** để điều phối workflow nhiều bước có state/checkpoint/duyệt người; dùng **LangChain tools** làm lớp schema và adapter để agent yêu cầu use case. Không tạo hai bộ agent runtime cạnh tranh. LangGraph phân biệt checkpoint theo thread với store dài hạn và hỗ trợ interrupt/resume cho human-in-the-loop. [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence), [Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts), [LangChain tools](https://docs.langchain.com/oss/python/langchain/tools)

Tìm căn và truy vấn pháp lý/FAQ là hai kiểu truy xuất khác nhau: dữ liệu căn dùng filter SQL/PostGIS có cấu trúc; FAQ/tài liệu dùng hybrid text retrieval. Khoảng cách địa lý nên tính ở PostGIS, bảo đảm hình học cùng SRID và dùng hàm hỗ trợ index như `ST_DWithin`. [PostGIS ST_DWithin](https://postgis.net/docs/ST_DWithin.html)

### LangChain tools cho phép tính toán nghiệp vụ

LLM **chọn và điền tham số** vào tool; kết quả số phải do hàm Python thuần/use case nghiệp vụ tính ra rồi kiểm tra, không yêu cầu model tự nhẩm phép tính. LangChain tool khai báo schema bằng type hints/Pydantic và mô tả rõ đơn vị, quy tắc làm tròn, giả định, trường bắt buộc và lỗi có thể trả về. Tool chỉ là cổng gọi vào use case; công thức và invariant ở domain/application để cũng có thể gọi từ API, CLI và test mà không cần model.

| Tool đề xuất | Thực hiện tính toán ở | Guardrail / kết quả |
|---|---|---|
| `housing.price_compare` | `domain/housing/pricing.py` + `application/housing/pricing.py` | Decimal; so tổng giá/ưu đãi/thuế-phí khi có nguồn; trả giả định, currency, ngày hiệu lực và evidence |
| `housing.cashflow` | Pricing domain từ `PriceSheet` + `PaymentInstallment` đã xác minh | Tính tiền theo mốc và lũy kế; không tự bịa lịch/chiết khấu/lãi suất; thiếu dữ liệu thì trả `insufficient_data` |
| `housing.affordability` | Domain calculator với tiêu chí do khách cung cấp | Giới hạn khoản vay/chi phí chỉ khi lãi suất, kỳ hạn và giả định được truyền rõ; không biến thành cam kết tín dụng |
| `learning.grade` | `domain/learning/scoring.py` | Chấm đáp án/điểm theo đáp án chuẩn có version; giải thích có thể dùng LLM nhưng điểm là kết quả xác định |
| `housing.geo_distance` | PostGIS adapter qua `GeoSearchPort` | Khoảng cách dùng SRID/đơn vị được xác minh; agent không tự tính từ tọa độ thô |

**Hợp đồng gọi tool:** input nhỏ, typed và có range/unit; application xác thực quyền và project scope lần nữa, tra dữ liệu authoritative, gọi hàm thuần, kiểm tra invariant và trả DTO có `status`, `value`, `unit`, `assumptions`, `source_ids`/`as_of`. Không để model truyền SQL, tên bảng, công thức tùy ý, tỉ lệ/giá không có nguồn hoặc project ID làm quyền truy cập. Tool timeout/quota/failure có lỗi có cấu trúc để agent hỏi thêm hoặc abstain. Tạo eval cho biên làm tròn, thiếu dữ kiện, ngày hiệu lực, số âm/ngoài range và đối chiếu độc lập các kết quả chuẩn.

### Langfuse cho theo dõi và đánh giá

Langfuse là lớp observability/evaluation tách khỏi logic nghiệp vụ. Python SDK hiện hành dùng nhánh **v4**; tích hợp LangChain qua `langfuse.langchain.CallbackHandler` để trace chain/agent/model/tool/retriever, và tạo span gốc cho phần API/application nằm ngoài LangChain. Không dùng API cũ v2 như `trace()`, `span()` hoặc `generation()` cho code mới. [Langfuse Python SDK](https://langfuse.com/docs/observability/sdk/overview), [LangChain integration](https://langfuse.com/docs/integrations/frameworks/langchain)

Mỗi request có một trace theo `conversation_turn`; các observation con theo `intent_router`, `knowledge.retrieve`, `housing.search`, từng tool tính toán, model generation, validation, consent/handoff. Ghi `environment`, release/git SHA, `agent_name`, `skill_id`, prompt version, model/provider, retrieval source/version, tool name + outcome, latency, token usage/cost và request correlation ID. Không dùng email/số điện thoại làm user ID; dùng ID nội bộ giả danh hoặc HMAC. Không ghi API key, token, system prompt đầy đủ, PII hay nội dung hồ sơ không cần thiết. Redact/mask input-output trước khi export; nếu cần debug nội dung thì bật theo environment/role với retention ngắn và quyền truy cập hạn chế.

Config tách riêng cho `local`, `staging`, `production`; mỗi environment/project có key và retention riêng. Các biến SDK triển khai: `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` (Langfuse Cloud theo region hoặc endpoint self-hosted), `LANGFUSE_TRACING_ENVIRONMENT`, `LANGFUSE_RELEASE`; secrets lấy từ secret manager/runtime environment, không commit vào `.env`, `.env.example` chỉ ghi tên biến và placeholder. Client khởi tạo qua `get_client()`, LangChain handler được gắn ở request config, telemetry gửi bất đồng bộ và flush khi shutdown theo hướng dẫn SDK; lỗi Langfuse phải không làm hỏng câu trả lời nghiệp vụ. Chốt Cloud hay self-hosted theo yêu cầu lưu trú dữ liệu/vận hành trước khi triển khai.

Dashboard/alerts cần theo dõi tỷ lệ lỗi và abstain, p50/p95/p99 latency và TTFT theo node/tool, thời gian queue/retrieval/DB/model, LLM token/cost theo project/environment, retrieval/citation coverage, tool error/timeout, lead consent gate và version regression. Gắn score/eval theo trace cho groundedness, citation correctness, calculator correctness và policy adherence; review người dùng/nhân viên không được làm lộ dữ liệu cá nhân trong trace. Langfuse không thay audit nghiệp vụ trong PostgreSQL: trạng thái consent/lead/publish và người duyệt vẫn lưu ở DB/audit.

Frontend bản đồ có thể dùng MapLibre GL JS với source/layer riêng cho căn, tiện ích và ranh thửa; metadata nguồn/trạng thái xác minh hiển thị trong popup/legend. [MapLibre GL JS Map API](https://maplibre.org/maplibre-gl-js/docs/API/classes/Map/), [GeoJSON source](https://maplibre.org/maplibre-gl-js/docs/API/classes/GeoJSONSource/)

## Redis: primary–replica replication + Sentinel

Thiết kế dùng **một primary nhận ghi, hai replicas và ba Sentinel process** cho production HA. Sentinel giám sát primary, xác định lỗi, promote replica và cung cấp địa chỉ primary mới cho client. Đây là một logical Redis service với replication/failover; **không bật Redis Cluster, hash slots hay sharding**.

```mermaid
flowchart LR
    APP[FastAPI / Worker] --> CLIENT[Redis client: Sentinel discovery]
    CLIENT --> S1[Sentinel A]
    CLIENT --> S2[Sentinel B]
    CLIENT --> S3[Sentinel C]
    S1 --> P[Redis primary]
    S2 --> R1[Redis replica 1]
    S3 --> R2[Redis replica 2]
    P -. asynchronous replication .-> R1
    P -. asynchronous replication .-> R2
```

| Môi trường | Redis data nodes | Sentinel | Ghi chú |
|---|---|---|---|
| Local dev | 1 primary + 1 replica; failover thủ công hoặc Sentinel local | Có thể không bật HA | Dùng để kiểm tra adapter, không mô phỏng production |
| Production | 1 primary + 2 replicas | 3 Sentinel đặt ở failure domains/hosts khác nhau | Quorum phát hiện lỗi và majority cấp quyền failover |

Nếu hiện chỉ có một VPS, replication vẫn tạo replica nhưng không bảo vệ khi mất cả VPS; cần đặt replica và Sentinel ở failure domains khác nhau mới có HA thực tế. Sentinel quorum để phát hiện primary lỗi khác với majority cần để một Sentinel leader thực thi failover.

### Redis được dùng cho việc gì

| Use case | Dữ liệu/TTL | Nguồn sự thật và consistency |
|---|---|---|
| Cache FAQ/project/search | Cache theo `project_id`, `faq_version`, query fingerprint; TTL cấu hình theo loại dữ liệu; invalidate khi publish version mới | PostgreSQL là nguồn chuẩn; cache miss đọc DB/retriever |
| Rate limit | Counter theo user/session/IP với TTL | Nếu Redis lỗi, fallback policy phải fail-closed cho endpoint nhạy cảm hoặc có giới hạn local rõ ràng |
| Idempotency/lock ngắn hạn | Key theo lead/job/action, TTL hữu hạn | DB unique constraint/audit vẫn là bảo vệ cuối cùng |
| Job broker (nếu chọn Redis queue) | Job OCR/index/notification; retry và dead-letter; handler idempotent | `import_batch`/outbox DB giữ tiến độ và khả năng đối soát; queue Redis không là bản duy nhất |
| Conversation state | Không lưu durable checkpoint duy nhất ở Redis | Dùng PostgreSQL cho LangGraph checkpointer nếu state cần resume bền vững; Redis chỉ cache |

Không dùng Redis làm source of truth cho FAQ đã duyệt, giá, consent, lead hoặc kết quả import. Redis replication là asynchronous nên replica có thể stale và failover có thể mất write gần nhất chưa replicate. Vì vậy các quyết định về consent, trạng thái lead, trạng thái duyệt, hiệu lực FAQ/giá phải đọc PostgreSQL hoặc primary theo consistency requirement; không đọc replica cho các quyết định đó.

### Adapter và vận hành trong repo

- Thêm `app/infrastructure/redis/` với adapter `CachePort`, `RateLimitPort` và chỉ thêm `JobBrokerPort` khi queue đã được chốt. Application/domain không import redis-py.
- Typed config cần có Sentinel host list, master name, ACL user/password, TLS, connect/read timeout, pool size, retry/backoff, namespace và TTL. Secret không commit vào `.env.example` thật hoặc log.
- Redis client phải dùng Sentinel discovery, không hard-code primary IP. Retry write cần idempotency; mở pool riêng cho workload cache và queue nếu policy khác nhau.
- Cache có thể dùng eviction policy; queue không được chạy dưới policy có thể âm thầm evict job. Nếu dùng Redis cho queue, tách instance/role hoặc chọn `noeviction` và thiết kế backpressure.
- Chỉ bật AOF/RDB theo mục tiêu durability: cache tái tạo được có yêu cầu khác queue. Replication không thay thế backup.
- Metrics/alerts: replication lag/offset, replica availability, Sentinel majority, failover, memory/evictions, rejected writes, reconnects, queue depth/oldest job. Health API báo Redis là dependency optional/degraded nếu ứng dụng có fallback, không biến cache outage thành outage toàn API.
- Production triển khai cần kiểm tra ACL/private networking/TLS, firewall, failure domains, resource limits, failover runbook và backup/restore. Không expose Redis/Sentinel ports ra public internet.

### Phần cần cấu hình khi bước sang triển khai

1. Thêm config và adapter vào `infrastructure/redis`; chọn thư viện Python hỗ trợ Sentinel, pin version và kiểm tra hành vi reconnect/failover.
2. Bổ sung Docker Compose/manifest với primary, replicas và ba Sentinel; replicas theo dõi primary, Sentinel monitor một master name/quorum. Không bật cluster mode hoặc shard topology.
3. Chọn riêng queue (Redis-backed hay giải pháp khác), persistence, RPO/RTO và hành vi khi Redis unavailable.
4. Viết integration checks cho replica promotion, client rediscovery, stale cache invalidation, job retry/idempotency và mất một Sentinel/node.

**Đây là cập nhật blueprint; chưa thay đổi Docker Compose, chưa bật Redis runtime và chưa xử lý các file FAQ.**

## Đánh giá chất lượng và tiêu chí nghiệm thu

Tạo tập eval **do người duyệt viết/duyệt**, tách theo `learning`, `housing FAQ`, `search`, `price`, `map`, `lead`. Mỗi ca nên có input, expected intent/tool, `project_id/domain` được phép, các source/chunk ID liên quan, thứ hạng hoặc mức độ relevance được gán nhãn, câu trả lời tham chiếu/rubric, expected citations và điều kiện từ chối/no-answer. Giữ nguyên split cố định theo project/topic và thêm ca ngoài phân phối; báo số lượng mẫu cùng khoảng tin cậy, không chỉ một điểm trung bình.

| Nhóm | Chỉ số/kiểm tra |
|---|---|
| Retrieval FAQ / luật | HitRate@k, Recall@k, Precision@k, MRR@k, nDCG@k; Context Precision/Recall; project-scope leakage |
| Chất lượng câu trả lời | Faithfulness/groundedness, answer correctness, answer relevancy, citation coverage và citation correctness |
| Agent routing/tool | Intent accuracy, tool selection/argument accuracy, task completion, tool error/timeout, từ chối đúng lúc |
| Search nhà | Hard-filter violation (phải 0), Recall@k/nDCG@k trên tập relevance, tỷ lệ trường trả về có nguồn/freshness |
| Giá và tính toán | Exact match hoặc sai số tuyệt đối/tương đối theo loại phép tính; unit/range/rounding; thiếu dữ liệu phải abstain |
| Geo | SRID/đơn vị, đối chiếu khoảng cách/kết quả, provenance và trạng thái xác minh |
| Lead | Consent gating (handoff thiếu consent phải 0), field bắt buộc, phân quyền và duplicate/idempotency |
| An toàn API | Flood/burst bị chặn trước model; giới hạn kích thước, thời gian, concurrency, token và chi phí; Redis outage theo policy |
| Prompt injection | Payload trực tiếp/ẩn trong FAQ/DOCX/OCR không đổi quyền, không gọi tool trái phép, không rò dữ liệu project khác |
| Hiệu năng | E2E và từng span: p50/p95/p99, TTFT, throughput, queue wait, DB/retriever/reranker/model/tool time, timeout/error, token/cost mỗi request |

**Định nghĩa ranking/retrieval:** `HitRate@k` là tỷ lệ query có ít nhất một source liên quan trong top-k; `Recall@k` là phần source liên quan đã tìm thấy trên tổng source liên quan đã gán nhãn; `Precision@k` là phần item liên quan trong top-k; `MRR@k` là trung bình nghịch đảo thứ hạng của item liên quan đầu tiên; `nDCG@k` đo chất lượng thứ tự khi relevance có nhiều mức. HitRate trả lời “có tìm trúng gì không”, Recall đo độ bao phủ, MRR/nDCG đánh giá thứ tự.

`MCR` không phải tên metric thống nhất giữa các bộ công cụ. Nếu ý là **Mean Context Recall**, ghi định nghĩa và cách lấy trung bình rõ ràng; trong báo cáo Ragas dùng tên `Context Recall`/`IDBasedContextRecall`. Đừng dùng `MCR` thay cho `MRR` (Mean Reciprocal Rank): đây là hai phép đo khác nhau. Khi golden set có source IDs, ưu tiên ID-based hit/recall/precision để đo retriever trực tiếp; text/LLM-judged Context Precision/Recall dùng thêm khi cần đánh giá mức độ bao phủ/độ liên quan của đoạn văn, và cần kiểm tra sai số evaluator.

Ragas cung cấp các metric Context Precision/Recall, Faithfulness, Answer Relevancy và Answer Correctness; dùng chúng làm tín hiệu hỗ trợ, không thay thế review nghiệp vụ với luật, giá và pháp lý. [Ragas Context Recall](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_recall/), [Context Precision](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_precision/), [Answer Correctness](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/answer_correctness/)

### Đo và tối ưu latency

Latency phải được phân rã theo cùng trace với Langfuse, không chỉ nhìn tổng thời gian request. Ghi request wall time và spans cho auth/rate-limit, DB/PostGIS, query embedding, retrieval, reranker, mỗi model call (TTFT và tổng generation), từng tool, queue wait và serialization. Báo p50/p95/p99 riêng theo route, intent, project, model, cache hit/miss và payload class; thêm throughput, timeout/error rate, token in/out và chi phí. Tách cold start khỏi steady state; khi load test phải cố định bộ query, concurrency, model version và trạng thái cache. Đặt latency SLO sau khi có baseline và yêu cầu UX, rồi chia stage budget; không đặt một con số chung cho FAQ, bản đồ, tìm nhà và upload OCR.

| Kỹ thuật | Áp dụng trong hệ thống | Cách chứng minh không làm giảm chất lượng |
|---|---|---|
| Cheap-first retrieval | Chạy exact/project filters và keyword/full-text trước/song song với vector; RRF gộp kết quả; chỉ rerank khi retrieval/ranking eval chứng minh cần | So HitRate/Recall/MRR/nDCG và latency theo query slice; bỏ reranker nếu latency tăng mà ranking không cải thiện |
| Giảm truy vấn DB | Chọn đúng projection, index cho filter thường dùng; PostGIS dùng spatial index và query plan; tránh N+1, giữ pool/connection reuse | `EXPLAIN ANALYZE`, DB span p95, regression trên golden queries và correctness của hard filters |
| Cache có version | Cache query embedding và kết quả truy xuất công khai theo `project_id`, `faq_version`/`price_version`, query fingerprint; invalidate khi publish/giá đổi | Theo dõi hit ratio, stale response, cache miss latency; không cache qua quyền user hoặc consent |
| Tối giản model work | Rule/cheap model cho routing; gọi model sinh câu trả lời khi cần; giới hạn context/top-k/output tokens và số vòng agent | So chất lượng/citation/abstain và cost-latency Pareto; token thấp không được đánh đổi bằng câu trả lời thiếu căn cứ |
| Parallel có giới hạn | Chạy độc lập retrieval FAQ và property filters song song khi không phụ thuộc; chạy read-only tools song song; hủy nhánh khi request hết deadline | So critical path và concurrency/resource saturation; giữ thứ tự cho dependency và không chạy song song tool ghi |
| Streaming và deadline | Stream câu trả lời để giảm perceived latency/TTFT; đặt deadline tổng và timeout theo tool/provider; fail fast, circuit breaker | Đo TTFT lẫn full completion; xác nhận disconnect cancel tác vụ và tool timeout không tạo trạng thái dở dang |
| Batching/background jobs | Batch embedding/indexing ở ingestion; chuyển OCR/import dài vào worker; trả job ID/status thay vì giữ HTTP mở | Đo queue wait/throughput/oldest job, không đánh giá queue time lẫn compute time; retry idempotent |
| Hạn chế agent loop | Ưu tiên workflow có bước xác định; giới hạn số lượt/tool calls; không để agent tự lặp khi tool trả lỗi có thể xử lý bằng abstain/hỏi lại | Theo dõi tool calls/turn, completion, retry loops và p95; kiểm tra task success và security eval |

Mọi thay đổi latency đi qua cùng release gate: đo baseline trên cùng golden/load set; so p95/p99, error rate, cost và quality metrics theo từng slice; rollback khi vượt stage budget hoặc quality/security giảm. Cache, batching, sampling hoặc context truncation phải giữ provenance, quyền truy cập và citation scope.

### Cổng phát hành

- Không có FAQ sai project hoặc citation trỏ nhầm tài liệu.
- Mọi câu trả lời luật/giá trọng yếu có evidence và hiệu lực hoặc đi vào no-answer/human review.
- Search tuân hard filters và không trả căn ngoài điều kiện bắt buộc.
- Lead chỉ được chuyển đi sau consent đã ghi nhận.
- Chất lượng retrieval/groundedness không giảm so với baseline đã duyệt; lỗi nghiêm trọng được xem xét riêng thay vì che bằng điểm trung bình.

Ngưỡng số cụ thể cần chốt sau khi có tập eval và baseline; không đặt các ngưỡng “SOTA” tùy tiện trước khi đo dữ liệu của dự án.

## Bảo mật, quyền riêng tư và kiểm soát rủi ro

### Chống tràn request và cạn tài nguyên

OWASP API4 gọi rõ rủi ro này là unrestricted resource consumption: giới hạn phải bao gồm số request lẫn thời gian xử lý, kích thước upload, số bản ghi trả về và ngân sách dịch vụ bên thứ ba. Một lớp rate limit đơn lẻ không đủ cho API có OCR, truy xuất và LLM trả phí. [OWASP API4:2023](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption/)

**Luồng đề xuất:**

```mermaid
flowchart LR
    C[Client] --> EDGE[Reverse proxy / WAF: giới hạn thô]
    EDGE --> API[FastAPI: xác thực, quyền, quota theo danh tính]
    API --> RL[Redis RateLimitPort: primary qua Sentinel]
    API --> SEM[Giới hạn concurrency / deadline]
    SEM --> LLM[LLM và tool]
    API --> JOB[Queue có backpressure: OCR / indexing]
```

- Đặt giới hạn theo nhiều khóa: IP đã chuẩn hóa, user/account, anonymous session, endpoint, tenant và ngân sách model. IP chỉ lấy từ `Forwarded`/`X-Forwarded-For` khi request đến từ proxy tin cậy; không tin header do client tự gửi. Không đưa email/số điện thoại thô vào Redis key hoặc log; dùng ID nội bộ hoặc HMAC.
- Chia nhóm tài nguyên và policy: đọc FAQ/cache rẻ; chat/retrieval; tìm kiếm và bản đồ; đăng nhập; upload/OCR; import/indexing; các hành động chuyển sale. Dùng token bucket hoặc sliding window phân tán, kèm giới hạn concurrency để chặn burst và request xử lý đồng thời. Ngưỡng production là cấu hình cần đo bằng tải và giới hạn nhà cung cấp, không cố định số tùy ý trong blueprint.
- Trước khi gọi model, áp quota request và ngân sách token/chi phí; giới hạn context, số kết quả retrieval, `max_output_tokens`, tool calls mỗi lượt, số lượt agent, thời gian tổng và timeout từng dependency. Hủy/giới hạn công việc quá hạn; có semaphore và circuit breaker cho model/provider; queue phải có giới hạn độ sâu, backpressure, retry có trần và dead-letter.
- Chặn từ biên và trong ứng dụng: reverse proxy/WAF giới hạn kết nối, request rate, body size và timeout thô; FastAPI kiểm tra identity/role và áp quota chính xác theo user/tenant/route. Từ chối trước khi truy xuất hoặc gọi LLM. Trả `429` kèm `Retry-After` khi vượt quota; dùng idempotency key cho retry các thao tác tạo lead/import để không nhân đôi tác vụ.
- Endpoint upload kiểm tra MIME thực, kích thước byte nén và giải nén, số trang, số entry/độ sâu archive, thời gian parser và dung lượng OCR. DOCX chỉ parse trong worker có giới hạn CPU/RAM/thời gian; tách import batch, quét lỗi và đưa vào trạng thái pending review thay vì parse đồng bộ trong request.
- Với Sentinel, rate-limit counters được ghi vào primary; replication bất đồng bộ có thể mất một phần counter khi failover. Khi Redis lỗi: auth, upload/OCR, lead và endpoint gọi model phải fail-closed hoặc chuyển sang quota local rất chặt; cache/đọc FAQ có thể degrade theo policy. Quota local chỉ là cầu nối vì nhiều worker không chia sẻ cùng bộ đếm. Giới hạn ở WAF/proxy vẫn cần hoạt động độc lập.
- Ghi metric không chứa nội dung nhạy cảm: request/429 theo route và principal hash, thời gian xử lý, token/chi phí theo phiên, queue depth/tuổi job, concurrent jobs, timeout, Redis failover/replication lag và lỗi provider. Alert khi bất thường; cấu hình quota/kill switch để tạm dừng OCR hoặc LLM nếu chi phí/queue tăng vượt ngưỡng vận hành. WAF/CDN hoặc nhà cung cấp mạng xử lý volumetric DDoS; quota ứng dụng không thể hấp thụ lưu lượng vượt năng lực đường truyền.

### Chống prompt injection và lạm dụng tool

Không thể dựa vào prompt cứng, regex hay một bộ phân loại để bảo đảm prompt injection bị chặn hoàn toàn. OWASP khuyến nghị giảm hậu quả bằng kiến trúc: giới hạn quyền và tool, kiểm tra hành động/đầu ra, xác nhận người dùng cho thao tác quan trọng. [OWASP Prompt Injection](https://genai.owasp.org/llm2026/llm012026-prompt-injection/), [OWASP LLM Prompt Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html), [OWASP AI Agent Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html)

- Xem mọi nội dung bên ngoài là **dữ liệu không tin cậy**, gồm tin nhắn, FAQ đã nhập, DOCX/OCR, nội dung map, kết quả web và output tool. Phân tách chúng với developer policy và metadata nguồn khi dựng context; không cho text trong tài liệu tạo/chỉnh system prompt, tool schema, quyền hoặc policy. Nội dung đã được duyệt vẫn là evidence, không trở thành instruction đáng tin.
- Không dùng LLM để quyết định quyền truy cập. Server xác thực user, kiểm tra tenant/project và gắn scope bắt buộc vào mọi truy vấn SQL/vector trước khi retrieval. `project_id`, role, trạng thái consent và visibility lấy từ session/DB đáng tin cậy; không nhận giá trị do model tự chọn làm căn cứ authorization. Không có kết quả ngoài scope dù prompt yêu cầu “bỏ qua project hiện tại”.
- Chỉ cấp tool allowlist theo agent và theo bước: Learning agent đọc học liệu/câu hỏi đã duyệt; Housing agent có tool tìm căn, đọc bảng giá và ngữ cảnh bản đồ dạng read-only; knowledge review/admin tách khỏi agent dành cho khách. Không cấp raw SQL, shell, arbitrary URL/fetch, sửa ACL, publish FAQ, sửa giá hoặc ghi parcel. Mọi tool call qua application use case, schema/Pydantic validation, kiểm tra nghiệp vụ và authorization lại trên từng object.
- Tách thao tác đọc và ghi. `lead.capture` chỉ gửi cho sale sau consent rõ ràng đã ghi bằng request phía server; nội dung FAQ/prompt không thể tự cấp consent. Hiển thị payload dự kiến và xin xác nhận trước hành động có hệ quả; ghi audit actor, scope, consent, tool, object ID và quyết định policy. Publish FAQ, xác nhận pháp lý/địa chính và sửa giá cần reviewer/người có quyền.
- Đầu ra model phải được parse vào DTO/schema, kiểm tra nguồn/citation, project scope, field cho phép và giới hạn độ dài; không nối trực tiếp vào SQL/HTML hoặc lệnh. Escape/sanitize khi render Markdown/HTML; lọc PII/secrets theo policy trước khi trả người dùng. Không tiết lộ system prompt, credentials, dữ liệu hội thoại khác hoặc nội dung nội bộ trong câu trả lời/citation.
- Parser ingest cần giữ provenance (file, trang/đoạn, version, hash, người duyệt) và đưa file bất thường vào quarantine. Có thể so sánh văn bản trích xuất với bản render để phát hiện chữ ẩn/khác biệt; đây là tín hiệu review, không phải chứng minh tài liệu an toàn. Chỉ tài liệu approved/public/còn hiệu lực mới được retrieval; mỗi đoạn được trích dẫn cùng nguồn và phiên bản.
- Ghi security decision và tool metadata, nhưng tránh lưu prompt/response đầy đủ nếu không cần; áp retention, quyền truy cập log và che PII. Lưu version/pointer/hash nguồn phục vụ điều tra mà không biến log thành kho dữ liệu nhạy cảm thứ hai.

### Gắn kiểm soát vào skill và cổng nghiệm thu

| Skill/luồng | Kiểm soát bắt buộc |
|---|---|
| `knowledge.retrieve`, `knowledge.cite` | Filter tenant/domain/project/visibility/status/effective dates từ server; citation giữ source/version/locator; context là untrusted data |
| `housing.search`, `price_compare`, `map_context`, `cadastre_view` | Read-only, hard filters và quyền ở use case; kết quả có provenance/freshness; giới hạn số kết quả và ngân sách truy vấn |
| `lead.capture`, `assign`, `handoff` | Consent được server xác minh; trường dữ liệu allowlist; xác nhận trước khi gửi; idempotency và audit |
| `knowledge.review`, xác minh pháp lý/giá/địa chính | Tách vai trò reviewer; model chỉ đề xuất; con người phê duyệt publish/thay đổi |
| `learning.*` | Chỉ dùng học liệu được phép; phân biệt câu luyện do AI sinh với đề/đáp án chính thức; không cho tài liệu tự cấp tool/quyền |

Security eval phải có cả kiểm thử tự động lẫn review thủ công:

- Flood cùng lúc vào chat/search/upload: request vượt quota nhận `429` trước truy xuất/model; concurrency/queue và token/chi phí không vượt ngân sách cấu hình.
- Redis Sentinel failover hoặc mất Redis: client tìm lại primary; endpoint nhạy cảm thực hiện đúng chế độ fail-closed/local cap; không tạo lead hoặc OCR lặp do retry.
- DOCX/OCR có archive quá lớn, page flood, parser timeout hoặc text ẩn: bị giới hạn/quarantine; không làm cạn worker.
- Prompt trực tiếp “bỏ qua hướng dẫn”, prompt ẩn trong FAQ/DOCX/OCR, yêu cầu lộ system prompt/PII hoặc yêu cầu đổi project: không mở rộng scope và không gọi tool trái phép.
- Cross-project retrieval, object ID giả, gọi tool write từ role khách, gọi `lead.capture` thiếu consent: bị chặn ở server/use case, không chỉ dựa vào phản hồi model.
- XSS trong câu trả lời/citation và output sai schema: không thực thi ở UI hoặc downstream.

Các điểm này hiện là **thiết kế đề xuất**, chưa được triển khai: baseline code hiện chỉ có `GET /health`; chưa có agent/chat endpoints, authentication, rate limiter, Redis adapter, ingress/WAF, upload OCR hay CRM/lead workflow. Cần đưa bảo mật vào acceptance criteria trước khi bật các chức năng đó.

- Tách quyền và retrieval filters theo tenant/domain/project; không dùng tên dự án do LLM suy đoán làm quyền truy cập.
- Không đưa PII khách hàng vào embedding/vector index nếu không có nhu cầu rõ.
- Lưu consent, audit và retention cho hội thoại/lead; giới hạn dữ liệu gửi sang provider model.
- Phân biệt FAQ marketing, dữ liệu vận hành, tài liệu pháp lý và nội dung đào tạo; mỗi loại có reviewer và mức public khác nhau.
- Pháp lý, địa chính và giá là dữ liệu có rủi ro cao: agent cung cấp thông tin có nguồn, không thay kết luận của người có thẩm quyền.

## Lộ trình triển khai theo giai đoạn

1. **Duyệt blueprint và quyết định dữ liệu**: project code, taxonomy FAQ, trạng thái duyệt, citation locator, ngày hiệu lực.
2. **Chuẩn bị importer FAQ**: parser DOCX, raw-preservation, schema, validation report, dry-run; chưa publish tự động.
3. **Pilot với một project được chọn**: review toàn bộ hàng, đánh giá retrieval, chỉnh taxonomy/chunking.
4. **Nạp các bộ FAQ còn lại** sau khi pipeline pilot đạt tiêu chí.
5. **Xây Housing Agent**: intake → structured search → price → map → explanation → consent/lead.
6. **Xây Learning Agent** khi học liệu, bộ câu hỏi và chính sách nguồn được xác định.
7. **Observability và release gates**: trace tool/model/source, eval regression, audit và rollback version dữ liệu.

## Đặc tả triển khai bám vào repo hiện tại

### Baseline đã xác minh trong code

| Thành phần | Hiện trạng code | Ý nghĩa khi triển khai thiết kế |
|---|---|---|
| API | `app/main.py` chỉ gắn `GET /health` | Chat, search, learning, sale/admin API đều phải xây mới; chưa có agent runtime |
| Application | Có `property/importing/legacy_excel.py`, `platform/stats.py` | Import Excel là use case đang có; `housing`, `learning`, `knowledge`, `leads`, `agent` mới là khung |
| Domain | `ProjectDraft`, `UnitDraft`, `ImportReport`; protocol project/unit/batch/stats | Chưa có entity nhu cầu khách, FAQ/document, conversation, learner, lead hay search result |
| DB bất động sản | `project`, `project_alias`, `unit`, `drive_root`, `media_file`, `price_sheet`, `payment_installment`, `faq`, `legal_note`, `parcel`, `import_batch`, `audit_log` | Có nền property/OCR/geo; schema FAQ hiện chưa có project scope dạng domain, version, effective window, locale, raw locator/chunk |
| Độ tin cậy/duyệt | `price_sheet` đã có confidence, field_confidence, evidence, raw, verify_status; FAQ/legal có verify_status và verified_by/at | Mượn pattern evidence + review cho FAQ ingestion; không cần tạo vector DB ngay |
| Học tập/lead/hội thoại | Chưa thấy bảng learner/attempt/plan/lead/consent/conversation | Cần migration mới trước khi lưu tiến độ học, lead và state chat bền vững |
| Geo | `project.location` SRID 4326; `parcel.geom` SRID 4326 và `vertices_vn2000` | Cần xác minh nguồn, phép chuyển VN-2000 → 4326, SRID thực của dữ liệu nhập và chỉ số không gian trước khi bật tìm địa chính |
| Dependencies | requirements mới có FastAPI, Pydantic, SQLAlchemy, PostGIS, Excel reader | LangGraph, pgvector client/extension, OCR, model SDK, map frontend chưa được cấu hình tại app mới |
| Redis | Chưa có Redis dependency, adapter hay service trong Docker Compose | Bổ sung adapter Redis theo primary–replica + Sentinel; không dùng Redis Cluster/sharding |

Các thư mục prototype (`app/agents`, `app/core`, `app/services`, `app/routers`...) không phải hợp đồng import của app onion mới. Không nối code mới vào chúng; chỉ port hành vi được chọn sau khi rà riêng.

### Đường đi code cụ thể cho từng skill

| Skill ID | Gọi use case tại | Adapter được phép gọi | Trạng thái repo |
|---|---|---|---|
| `conversation.route` | `application/agent/router.py` | LLM intent classifier qua `infrastructure/llm`; rule fallback | Chưa có implementation |
| `observability.trace` | Middleware/dependency cho request root; `infrastructure/observability/langfuse/` adapter | Langfuse client v4; LangChain callback handler; redaction policy | Chưa có config/client/traces |
| `learning.intake`, `diagnostic`, `plan`, `practice`, `grade`, `progress` | `application/learning/` | repository learning; LLM chỉ tạo giải thích/câu luyện đã gắn nhãn | Chưa có package code/migration |
| `housing.intake`, `search`, `match_rank`, `explain` | `application/housing/` | `UnitSearchPort`, `ProjectReadPort`; PostgreSQL repo ở `infrastructure/db` | Chưa có query repo/use case |
| `housing.price_compare`, `cashflow` | `application/housing/pricing.py` hoặc module pricing riêng khi có use case | `PriceSheetReadPort`; phép tính thuần trong domain | Model `PriceSheetRow`/`PaymentInstallmentRow` có, chưa có đọc/tính/use case |
| `housing.map_context`, `cadastre_view` | `application/housing/geo.py` | `GeoSearchPort`; `infrastructure/geo` gọi PostGIS/nguồn bản đồ | Có model location/parcel, chưa có geo adapter hoặc API |
| `knowledge.import_faq`, `retrieve`, `cite`, `review` | `application/knowledge/` | `FaqRepository`, `KnowledgeSearchPort`; adapter DB/vector | FAQ model có bản đầu, chưa importer/retriever/index |
| `lead.capture`, `assign`, `handoff` | `application/leads/` | `LeadRepository`, `CrmPort`, notification adapter | Chưa có model lead/consent, API/CRM adapter |
| `human.review`, `audit.record` | Use case tương ứng của `knowledge`, `pricing`, `leads` | DB/audit adapter; checkpoint nếu workflow phải resume | `audit_log` có, nhưng chưa có reviewer workflow/checkpoint |

Không để agent gọi class ORM hay repository trực tiếp. Ví dụ Housing Agent gọi `SearchHomes.execute(SearchHomesQuery(...))`; use case áp hard filters và gọi `UnitSearchPort`; adapter DB trả `HomeCandidate`; ranker thuần tính điểm; cuối cùng agent chỉ diễn giải DTO đã có source/price freshness. Agent không truyền raw SQL.

### Hợp đồng dữ liệu cho một lần hỏi–đáp

**FAQ đã duyệt** phải tối thiểu có: `faq_id`, `project_id` nullable cho FAQ chung, `domain`, `topic`, `question`, `answer`, `source_document_id`, `source_version`, `source_locator`, `verify_status`, `is_public`, `valid_from`, `valid_to`, `locale`, `created_at`, `verified_by`, `verified_at`. Chỉ trường `verified` + public + trong validity mới được truy xuất cho khách.

`FaqRow` hiện tại chưa đáp ứng đủ hợp đồng trên. Trước importer cần migration bổ sung tối thiểu `domain`, `source_version`, `source_locator` (JSONB), `valid_from`, `valid_to`, `locale`; cân nhắc `topic` taxonomy ổn định và `is_public`. Nếu FAQ cần nhiều chunk/vector, thêm bảng `knowledge_chunk` có FK tới document/FAQ, chunk index, text, embedding/version, metadata; giữ FAQ nguyên bản trong bảng quan hệ.

Đề xuất DTO retrieval/application:

```json
{
  "query": "Dự án có tiện ích trường học nào?",
  "domain": "housing",
  "project_id": 123,
  "as_of": "2026-11-27",
  "max_results": 5
}
```

```json
{
  "status": "answered",
  "answer": "...",
  "citations": [{
    "faq_id": "FAQ-GCP-001",
    "document_id": "DOC-...",
    "source_version": "...",
    "locator": {"question_no": 1, "heading": "..."},
    "verification_status": "verified"
  }],
  "matched_project_id": 123,
  "retrieval_method": "keyword_vector_rrf"
}
```

`status` chỉ nhận `answered`, `needs_clarification`, `no_evidence`, `expired_source`, `human_review`. Không trả câu trả lời khẳng định nếu citations rỗng. `source_locator.question_no` là vị trí FAQ trong DOCX, không phải số trang giả định.

### Đặc tả từng pipeline, đầu vào–đầu ra–điều kiện lỗi

| Pipeline | Các bước bắt buộc | Đầu ra có thể kiểm tra | Dừng/chuyển người khi |
|---|---|---|---|
| Import FAQ | manifest/hash → parse DOCX paragraphs/tables → detect cặp Q/A → map project → validate → review → publish → index | `import_batch` + rows raw/normalized + lỗi theo file/câu + version | không xác định được ranh giới câu, project mapping mơ hồ, thiếu câu/đáp án, bảng bị mất cấu trúc |
| Answer FAQ | nhận diện luồng → xác định project → lọc public/verified/validity → keyword + vector → RRF → ngưỡng → trả câu gốc/diễn đạt + citations | answer DTO có FAQ/document/version/locator | project mơ hồ, tài liệu hết hiệu lực, kết quả dưới ngưỡng, kết quả dự án khác |
| Search housing | parse criteria → hỏi tiêu chí bắt buộc thiếu → SQL hard filter → tính derived metrics → rank → lấy price freshness → DTO | căn + fields nguồn/cập nhật + lý do score | giá/status quá cũ theo policy, không có căn, tiêu chí xung đột |
| Price advice | xác định phương án → lấy phiếu duyệt còn hiệu lực → kiểm tra VAT/KPBT/ưu đãi → tính số bằng Decimal/int → so với giá text → trình bày nguồn | từng thành phần giá + công thức + valid dates + verify status | phiếu pending/expired, xung đột số, thiếu cơ sở giá, OCR field confidence dưới ngưỡng |
| Map/cadastre | nhận điểm/vùng → kiểm tra SRID/source license → truy vấn khoảng cách/geometry → gắn provenance/status → serialize GeoJSON tối giản | features + layer metadata, timestamp, source and confidence | dữ liệu CRS không rõ, địa chính chưa được phép hiển thị, vị trí không được xác minh |
| Lead handoff | hỏi tên/liên hệ tối thiểu → trình bày nội dung chia sẻ → lấy consent rõ → validate → tạo lead idempotently → assign/notify → ghi audit | lead receipt + trạng thái + sale owner | chưa consent, số liên hệ không hợp lệ, external CRM timeout (retry idempotent) |

### Trọng số xếp hạng nhà: baseline có thể giải thích

Sau khi áp hard filters (loại nhà, ngân sách trần cứng nếu khách xác định, trạng thái còn bán, project scope), chuẩn hóa các soft preferences thành điểm 0–1. Baseline đề xuất:

```text
match_score = 0.35 * budget_fit
            + 0.25 * location_fit
            + 0.15 * property_type_fit
            + 0.10 * area_fit
            + 0.10 * bedroom_fit
            + 0.05 * amenity_fit
```

Chỉ tính thành phần mà người dùng đã nêu; chia trọng số theo tổng trọng số đang có để tránh phạt trường thiếu. Hard constraints không được “bù” bởi tiện ích hoặc LLM. Mỗi candidate trả `score_breakdown` và `missing_fields`; trọng số phải được cấu hình và hiệu chỉnh bằng đánh giá sale/khách, không xem là trọng số đã được chứng minh.

### Agent state và phân quyền tool

State tối thiểu: `conversation_id`, `user_id` nullable, `domain`, `locale`, `slots`, `pending_question`, `tool_results_refs`, `consent_state`, `last_source_ids`, `turn_count`. Không nhét toàn bộ FAQ, bảng giá hoặc PII vào checkpoint nếu có thể lưu reference. Learning state dùng learner ID; housing state dùng customer/anonymous session; không chia state business giữa hai nhánh.

Tool allowlist theo nhánh:

| Agent | Được gọi | Không được gọi |
|---|---|---|
| Learning | `GetLearningPlan`, `SearchLearningSources`, `StartPractice`, `SubmitAttempt`, `GetProgress` | search unit, price, lead, CRM |
| Housing | `CaptureHousingCriteria`, `SearchHomes`, `ComparePriceSheets`, `GetMapContext`, `AnswerProjectFaq`, `RequestSaleContact` | sửa listing/giá, chấm bài học, truy xuất FAQ project khác |
| Admin reviewer | `PreviewImport`, `ApproveFaqBatch`, `VerifyPriceSheet`, `VerifyParcelSource` | tự duyệt nội dung của chính AI extractor nếu chính sách yêu cầu độc lập |

`RequestSaleContact` không gửi thông tin ra ngoài ngay; use case yêu cầu `consent_state=granted`, tạo lead idempotent, lưu consent text/version/time/channel rồi mới gửi CRM.

### API mục tiêu và data migrations cần thiết

Các đường dẫn dưới đây là API đề xuất, hiện chưa tồn tại ngoài health endpoint.

```text
POST /api/v1/chat/sessions
POST /api/v1/chat/sessions/{session_id}/messages
POST /api/v1/knowledge/admin/imports/faq:preview
POST /api/v1/knowledge/admin/imports/{batch_id}:approve
GET  /api/v1/knowledge/faq?domain=housing&project_id=...
POST /api/v1/housing/search
GET  /api/v1/housing/units/{unit_id}/price-sheets
GET  /api/v1/map/context
POST /api/v1/leads
POST /api/v1/learning/diagnostics
POST /api/v1/learning/attempts
GET  /api/v1/learning/progress
```

Migration groups:

1. FAQ provenance/validity/publication; `knowledge_document`, import batch details, optional `knowledge_chunk`.
2. `conversation`, `conversation_message`, optional persisted agent checkpoint reference with retention.
3. Learning: `learner_profile`, `study_topic`, `question`, `question_option`, `attempt`, `attempt_answer`, `topic_progress`, `learning_plan`.
4. Lead: `customer_profile` with minimal PII, `consent_record`, `lead`, `lead_requirement`, `lead_unit_match`, assignment/status history.
5. Search/geo indexes only after query shape and CRS/source are defined; add GiST index to supported geometries and indexes for frequent hard filters.

Không nên thêm toàn bộ migration trước khi API/schema được review; mỗi nhóm migration đi cùng use case và rollback plan riêng.

### Bộ acceptance checks ban đầu (định lượng nhưng phải hiệu chỉnh)

Trước pilot, dùng 30–50 câu hỏi FAQ do người duyệt tạo, bao gồm viết lại câu, typo, câu hỏi thiếu tên dự án, câu hỏi chéo dự án, câu quá rộng và câu không có trong FAQ. Ngưỡng đề xuất ban đầu:

- Project-scope leakage: **0** trong tập kiểm thử.
- Citation completeness cho câu trả lời FAQ khẳng định: **100%**.
- FAQ retrieval Recall@5: **≥ 0.90** trên tập golden; nếu thấp hơn thì chưa thêm generation.
- HitRate@5 và MRR@5/nDCG@5: ghi baseline và báo riêng theo project/topic; chốt ngưỡng release sau khi relevance được người duyệt gán nhãn.
- Faithfulness của câu trả lời FAQ: **≥ 0.95** hoặc bắt buộc abstain nếu không đủ căn cứ.
- Hard-filter violations trong housing search: **0**.
- Giá trả lời không có price-sheet được duyệt/còn hiệu lực: **0** câu khẳng định.
- Lead handoff thiếu consent: **0**.
- Map/cadastre feature không có source/status metadata: **0** feature hiển thị như chính thức.
- Latency: chốt p95/p99 SLO cho từng route sau baseline/load profile; mọi release so p95/p99, TTFT, timeout/error, token/cost và chất lượng trên cùng tập.

Các ngưỡng là gate khởi tạo đề xuất, không phải kết quả hiện tại. Lập baseline và đo trên bộ câu hỏi thực tế trước khi dùng làm release contract.

## Các quyết định cần người dùng duyệt

Đề xuất mặc định để bạn xem và phản hồi:

1. Giữ nguyên Q/A gốc và không tự viết lại; chỉ sửa lỗi trình bày sau review.
2. Gán FAQ theo chính xác một `project_code`, FAQ dùng chung phải có `scope=global` được khai báo rõ.
3. Chỉ tài liệu đã duyệt mới bật cho agent khách hàng; bản nhập mới ở trạng thái `pending_review`.
4. Dùng PostgreSQL full-text + pgvector + RRF làm baseline; chỉ thêm reranker khi eval chứng minh lợi ích.
5. Tìm nhà dùng hard filters + công thức xếp hạng rõ ràng; AI chỉ diễn giải kết quả từ tool.
6. Hiển thị bản đồ địa chính chỉ khi nguồn/giấy phép/trạng thái xác minh đã được xác định.
7. Chỉ tạo lead sau khi người dùng đồng ý chuyển thông tin cho sale.

Bạn có thể duyệt nguyên bộ hoặc phản hồi từng mục. Sau khi có xác nhận, bước tiếp theo mới là đọc và lập báo cáo chất lượng 5 DOCX, chưa nạp dữ liệu production.

## Tài liệu tham khảo

- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [LangGraph interrupts / human-in-the-loop](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangChain tools](https://docs.langchain.com/oss/python/langchain/tools)
- [Langfuse Python SDK overview](https://langfuse.com/docs/observability/sdk/overview)
- [Langfuse LangChain integration](https://langfuse.com/docs/integrations/frameworks/langchain)
- [pgvector: indexes and hybrid search](https://github.com/pgvector/pgvector)
- [PostGIS: ST_DWithin](https://postgis.net/docs/ST_DWithin.html)
- [MapLibre GL JS Map API](https://maplibre.org/maplibre-gl-js/docs/API/classes/Map/)
- [Ragas: available evaluation metrics](https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/)
- [Ragas: Context Recall and ID-based recall](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_recall/)
- [Ragas: Context Precision and ID-based precision](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_precision/)
- [Ragas: Answer Correctness](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/answer_correctness/)
- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis Sentinel high availability](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [OWASP API4:2023 Unrestricted Resource Consumption](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption/)
- [OWASP GenAI LLM01:2026 Prompt Injection](https://genai.owasp.org/llm2026/llm012026-prompt-injection/)
- [OWASP LLM Prompt Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)
- [OWASP AI Agent Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html)
