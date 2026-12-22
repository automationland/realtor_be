# CCMG question bank and quiz flow

## Imported scope

The importer reads the bundle's canonical `all_standardized_qa.json` and the 19 JSON files under `01_law_documents/chunks_19_laws`. It does not ingest land-price data, province mapping, snapshot collections, duplicate Qdrant exports, DOCX sources, or evaluation fixtures into the learner's runtime tables. Those bundle sections remain available for separate review and are not mixed into the exam bank.

Every one of the 2,083 canonical Q/A rows is retained with its source fields. Only one row per normalized question is enabled for quizzes when its correct answer is consistently resolvable. Duplicate prompts with conflicting/unresolved answers remain stored with quality flags and are excluded from quiz sampling. Dataset codes such as `CD1`–`CD14` are retained; the stale subject-name mapping in the bundle notes is not used to invent topic labels. Law dates and citations are stored as provided with snapshot `2026-11-24`; they are not represented as current legal advice.

## Local setup and import

The importer is dry-run by default:

```powershell
.\venv\Scripts\python.exe scripts\import_ccmg_bundle.py --bundle D:\automation-land\ccmg_data_bundle.zip
```

After the existing local Postgres and Qdrant services are running and reachable using `deploy/.env`, create only the additive learning tables and import:

```powershell
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe scripts\import_ccmg_bundle.py --bundle D:\automation-land\ccmg_data_bundle.zip --apply
```

The migration adds `learning_question`, `learning_law_chunk`, `learning_session`, and `learning_attempt`. The importer upserts stable source IDs into Postgres and two new Qdrant collections: `realtor_ccmg_questions_v1` and `realtor_ccmg_laws_v1`. It validates vector dimensions and cosine distance; it does not delete, recreate, or write to existing FAQ/property collections. Re-running the same bundle is idempotent for those stable IDs.

The question vectors contain only prompt and options, never the answer or explanation. The learning API fetches answer data from Postgres only after the learner submits an option.

## Quiz API

- `GET /api/v1/learning/catalog`: active quiz counts by dataset code.
- `POST /api/v1/learning/law-search`: semantic retrieval of up to five legal-source excerpts with law/article citations and snapshot dates.
- `POST /api/v1/learning/sessions`: starts a 10-question practice or up-to-50-question exam session.
- `POST /api/v1/learning/sessions/{session_id}/answers`: validates the current question and option, records the attempt, grades deterministically, and returns explanation/citations followed by the next unanswered question.
- `GET /api/v1/learning/sessions/{session_id}/progress`: returns score and current progress.

The current UI routes CCMG/study prompts from the shared chat frame into these routes, shows one multiple-choice question at a time, and does not show the correct answer before a selection. Legal questions in study mode retrieve cited source excerpts from the law collection. Existing housing chat, APIs, and Qdrant collections remain separate.

## Current limitations

- Actual database/vector insertion requires reachable Postgres and Qdrant. Keep the ZIP outside the repository and never commit credentials.
- The bundle's law snapshot needs legal review/currentness checks before being treated as authoritative guidance.
- Legal search returns cited excerpts; it does not generate free-form legal advice or verify current legal amendments.
- Timed exam UX, review-wrong-answers, learner accounts, and evaluation dashboards are follow-up work.
