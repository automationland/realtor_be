# Realtor AI Backend

```
app/
├── domain/            entities, enums, repository ports, domain services (pure Python)
├── application/       use cases: importing, search, knowledge, agent
├── infrastructure/    db (SQLAlchemy, repositories), excel, drive, ocr, llm, geo, vector, config
├── interfaces/        api (public, sale, admin, internal), cli
└── main.py
migrations/            Alembic
tests/                 unit, integration, eval
deploy/                Dockerfile, docker-compose.yml, .env.example
scripts/dev.sh         env | build | up | migrate | revision | test | fmt | cli | logs | deploy
legacy/                previous prototype
```

Dependency rule: `interfaces → infrastructure → application → domain`. `domain` and `application` never import SQLAlchemy, FastAPI or SDKs.

```bash
scripts/dev.sh env && scripts/dev.sh build && scripts/dev.sh up && scripts/dev.sh migrate
scripts/dev.sh cli import-legacy /import/<file>.xlsx
scripts/dev.sh cli stats
scripts/dev.sh test
```
