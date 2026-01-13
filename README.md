# Real Estate AI Agent - Backend

## Structure

```
backend/
├── app/                       # Application Source Code
│   ├── __init__.py
│   ├── main.py                # FastAPI entry
│   ├── prompt_engineering/    # Prompt management
│   │   └── __init__.py
│   ├── core/                  # Core functionality
│   ├── routers/               # API endpoints
│   ├── agents/                # AI Agents
│   ├── services/              # Business Logic
│   ├── models/                # Schemas & Models
│   ├── config/                # Configuration
│   ├── utils/                 # Utilities
│   └── data/                  # (removed)
├── data/                      # Static Data & Resources
│   ├── district_aliases.json
│   ├── property_types.json
│   └── dataset/               # Raw datasets
├── tests/                     # TestsEnvironment variables
├── requirements.txt
└── README.md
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
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Production
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

Truy cập:

- API Docs: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- Health Check: http://localhost:8000/api/v1/health

## Flow

User → Chat Router → Sales Agent → NLU Pipeline → Handler → Services → Response
