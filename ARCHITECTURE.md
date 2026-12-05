# Module boundaries

This repository uses a layered architecture with business modules inside each layer. A feature should be implemented in its owning module instead of growing a cross-cutting `services/` package.

## Business modules

| Module | Owns | Must not own |
|---|---|---|
| `property` | projects, units, inventory import and unit attributes | customer conversation or sale workflow |
| `housing` | housing needs, search criteria, matching and recommendations | OCR/provider code or direct SQL |
| `learning` | learner profile, study plan, practice attempts and progress | housing lead data |
| `knowledge` | FAQ, legal/learning sources, citations, validity and review rules | arbitrary agent conversation state |
| `leads` | consented customer requirements, assignment and sale handoff | property source-of-truth fields |
| `platform` | health, statistics, shared operational use cases | product-specific rules |

## Layer ownership

- `app/domain/<module>/`: entities, enums and pure rules. Standard library only.
- `app/application/<module>/`: use cases, orchestration, DTOs and ports consumed by that module.
- `app/infrastructure/<adapter>/`: DB, Drive, OCR, LLM, vector and geo adapters implementing ports. Vendor-specific code stays here.
- `app/interfaces/api/<audience>/`: request/response mapping, authentication and dependency wiring. `app/interfaces/cli/` is the CLI adapter.
- `tests/<level>/<module>/`: tests grouped by the behavior they protect.

The dependency direction is `interfaces -> application -> domain`. Infrastructure depends inward on domain/application contracts and is wired at the application boundary. Domain and application must not import FastAPI, SQLAlchemy, LangGraph, provider SDKs or infrastructure repositories.

## Cross-module communication

Application modules may call another module's public use-case interface when the workflow genuinely spans modules. They must not reach into its private implementation or repository. Prefer an explicit input/output DTO or domain port. Keep learning and housing conversation state and retrieval scopes separate; shared transport and identity do not imply shared business data.

## Current placement

- Excel inventory import: `app/application/property/importing/legacy_excel.py`.
- Data statistics: `app/application/platform/stats.py`.
- Persistence adapters and ORM mappings: `app/infrastructure/db/`.
- Existing authentication, chat and data-management routes live in `app/interfaces/api/{public,admin}/` and use the same application, infrastructure and configuration as newer modules.

The business package layout follows the target design. Most newly-created business packages are scaffolds only; they do not imply the use cases are implemented yet. Existing shared domain types remain in `app/domain/` until they are moved as part of a feature change with all consumers updated.

## Target module map

| Business capability | Domain | Application | Infrastructure | Interface |
|---|---|---|---|---|
| Property inventory | `domain/property` | `application/property` | `infrastructure/db`, `infrastructure/excel` | `api/admin`, `cli` |
| Housing advice | `domain/housing` | `application/housing` | `infrastructure/geo`, `infrastructure/vector` | `api/public` |
| Certification learning | `domain/learning` | `application/learning` | `infrastructure/vector`, `infrastructure/llm` | `api/learning` |
| FAQ and law | `domain/knowledge` | `application/knowledge` | `infrastructure/drive`, `infrastructure/ocr`, `infrastructure/vector` | `api/admin`, `api/public`, `api/learning` |
| Sale lead handoff | `domain/leads` | `application/leads` | `infrastructure/crm`, `infrastructure/db` | `api/sale` |
| Conversation orchestration | shared conversation contracts | `application/agent` | `infrastructure/llm` | `api/public`, `api/learning` |
| Background processing | — | job use cases by module | `infrastructure/jobs` | CLI/worker entrypoint |

## Change checklist

1. Put new business behavior in its owning domain/application module.
2. Add external integrations only through infrastructure adapters.
3. Keep API and CLI layers thin; they call use cases rather than repositories.
4. Record module-specific tests under `tests/unit/<module>/`, `tests/integration/<module>/`, or `tests/eval/<module>/`.
5. For DB schema changes, update ORM models and add an Alembic migration; do not let feature modules import ORM models directly.
