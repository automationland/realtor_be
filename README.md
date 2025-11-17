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
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt


```

## Chạy ứng dụng

```bash
# Development
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Production
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

Truy cập:

- API Docs: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- Health Check: http://localhost:8000/api/v1/health

## Flow

User → Chat Router → Sales Agent → NLU Pipeline → Handler → Services → Response
