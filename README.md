# Real Estate AI Agent - Backend

## Structure

```
backend2/
├── main.py                    # FastAPI entry
├── routers/                   # API endpoints
│   ├── chat.py               # /api/v1/chat
│   ├── listings.py           # /api/v1/listings/*
│   ├── schedule.py           # /api/v1/appointments/*
│   └── admin.py              # /api/v1/admin/*
├── nlu/                      # NLU Pipeline
│   ├── pipeline.py
│   ├── preprocess.py
│   ├── intent_classifier.py
│   ├── slot_extractor.py
│   ├── normalizer.py
│   └── context_merger.py
├── agents/
│   └── sales_agent.py
├── services/
│   ├── gemini_service.py
│   ├── qdrant_service.py
│   ├── mongo_service.py
│   ├── listings_service.py
│   ├── calendar_service.py
│   └── auth_service.py
├── models/
│   ├── schemas.py
│   └── domain.py
├── config/
│   └── settings.py
├── utils/
│   ├── formatters.py
│   └── logger.py
└── data/
    ├── district_aliases.json
    └── property_types.json
```

## Setup

```bash
pip install -r requirements.txt
cp env_template.txt .env
# Edit .env with your credentials
uvicorn main:app --reload
```

## Flow

User → Chat Router → Sales Agent → NLU Pipeline → Handler → Services → Response

