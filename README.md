# Realtor AI Backend

```
app/
├── domain/            entities, repository ports and pure rules
│   ├── property/ housing/ learning/ knowledge/ leads/
├── application/       agent, property import, platform and business use cases
├── infrastructure/    shared configuration, Postgres, Qdrant, embeddings, LLM, OCR
├── interfaces/        FastAPI routes by audience, shared API schemas and CLI
│   └── api/{public,admin,learning,schemas}/
└── main.py
migrations/            Alembic
tests/                 unit, integration, eval
deploy/                Dockerfile, docker-compose.yml, .env.example
scripts/dev.sh         env | build | up | migrate | revision | test | fmt | cli | logs | deploy
```

Dependency rule: `interfaces → application → domain`; infrastructure implements domain ports and is wired at the interface/composition boundary. `domain` and `application` never import SQLAlchemy, FastAPI or vendor SDKs.

Packages mark module ownership; a package scaffold does not mean its feature is implemented. Modules communicate through application services or domain ports, not by importing another module's infrastructure. Shared DB tables are persistence details; cross-module behavior belongs in application use cases. Keep `learning` and `housing` conversation tools and knowledge scopes separate. Add tests under the matching `tests/<level>/<module>/` path.

See [ARCHITECTURE.md](ARCHITECTURE.md) for module ownership and dependency boundaries.

```bash
scripts/dev.sh env && scripts/dev.sh build && scripts/dev.sh up && scripts/dev.sh migrate
scripts/dev.sh cli import-legacy /import/<file>.xlsx
scripts/dev.sh cli stats
scripts/dev.sh test
```

## Frontend local

Giao diện thử nghiệm được phục vụ cùng API, không cần cài Node hoặc mở thêm cổng:

```powershell
docker compose -p realtor --env-file deploy/.env -f deploy/docker-compose.yml up -d --build
```

Mở <http://localhost:8840/ui/>. Tìm nhà gọi `/api/v1/listings/search` qua Gemini Google Search; kho căn nội bộ vẫn pending. Tọa độ và ảnh phụ thuộc dữ liệu nguồn, còn lớp thửa đất hiện là mô phỏng, không phải bản đồ địa chính chính thức. Module học tập mới là scaffold, chưa có API luyện thi hoàn chỉnh.

Các API (`/auth/*`, `/api/v1/chat*`, `/api/v1/data/*`) dùng chung service `api`, cấu hình và adapter Postgres/Qdrant.
