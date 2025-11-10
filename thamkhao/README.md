# 🏠 Real Estate AI Agent - Backend System

[🇻🇳 Tiếng Việt](#tiếng-việt) | [🇬🇧 English](#english)

---

# Tiếng Việt

## 📋 Tổng quan

Hệ thống Backend cho AI Tư vấn Bất động sản thông minh với kiến trúc NLU (Natural Language Understanding) pipeline hoàn chỉnh. Được xây dựng trên FastAPI, tích hợp Gemini AI, Qdrant Vector Database và MongoDB.

### ✨ Tính năng chính

- 🧠 **NLU Pipeline hoàn chỉnh**: Xử lý ngôn ngữ tự nhiên qua 5 giai đoạn
  - Preprocessing: Làm sạch và chuẩn hóa văn bản
  - Intent Classification: Phân loại ý định người dùng
  - Slot Extraction: Trích xuất thông tin thực thể
  - Normalization: Chuẩn hóa giá trị
  - Context Merger: Kết hợp ngữ cảnh hội thoại

- 🏠 **Quản lý Listings**: CRUD và tìm kiếm bất động sản
- 📅 **Quản lý Lịch hẹn**: Tích hợp Google Calendar
- 💬 **Conversation Memory**: Lưu trữ và tìm kiếm ngữ cảnh bằng Qdrant
- 🔍 **Tìm kiếm thông minh**: Hỗ trợ filters phức tạp và semantic search
- 🛡️ **Authentication**: JWT và OAuth2 (tùy chọn cho MVP)

## 🏗️ Kiến trúc

```
backend/
├── main.py                    # FastAPI entry point
├── routers/                   # API endpoints
│   ├── chat.py               # /api/v1/chat (gateway chính)
│   ├── listings.py           # /api/v1/listings/* (search thuần)
│   ├── schedule.py           # /api/v1/appointments/*
│   └── admin.py              # /api/v1/admin/*
├── nlu/                      # NLU Pipeline
│   ├── pipeline.py           # Orchestrator chính
│   ├── preprocess.py         # Tiền xử lý văn bản
│   ├── intent_classifier.py  # Phân loại ý định
│   ├── slot_extractor.py     # Trích xuất thực thể
│   ├── normalizer.py         # Chuẩn hóa giá trị
│   └── context_merger.py     # Kết hợp ngữ cảnh
├── agents/
│   └── sales_agent.py        # Orchestrate: NLU → Handler
├── services/
│   ├── gemini_service.py     # Gemini AI integration
│   ├── qdrant_service.py     # Vector DB cho memory
│   ├── mongo_service.py      # MongoDB operations
│   ├── listings_service.py   # Business logic cho listings
│   ├── calendar_service.py   # Google Calendar API
│   └── auth_service.py       # JWT/OAuth2 (optional)
├── models/
│   ├── schemas.py            # Pydantic schemas (DTOs)
│   └── domain.py             # Domain entities
├── config/
│   └── settings.py           # Configuration
├── utils/
│   ├── formatters.py         # Data formatting
│   └── logger.py             # Logging utilities
├── data/
│   ├── district_aliases.json # Chuẩn hóa địa danh
│   └── property_types.json   # Loại hình BĐS
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## 🔄 Luồng xử lý (Flow)

### 1. Chat Flow với NLU Pipeline

```
User Input
    ↓
[Router: /api/v1/chat]
    ↓
[Sales Agent]
    ↓
[NLU Pipeline]
    ├─→ Preprocessing
    ├─→ Intent Classification
    ├─→ Slot Extraction
    ├─→ Normalization
    └─→ Context Merger
    ↓
[Intent Handler]
    ├─→ search_apartment → ListingsService → MongoDB/Qdrant
    ├─→ book_appointment → CalendarService → Google Calendar
    ├─→ ask_question → GeminiService → AI Response
    └─→ general_conversation → GeminiService → Conversational Reply
    ↓
[Store in Qdrant]
    ↓
[Formatted Response]
    ↓
User
```

### 2. NLU Pipeline Chi tiết

```
"Tìm căn 2 phòng ngủ giá dưới 4 tỷ hướng Nam"
    ↓
[1. Preprocessing]
    → Chuẩn hóa: "tìm căn 2 phòng ngủ giá dưới 4 tỷ hướng nam"
    ↓
[2. Intent Classification]
    → Intent: "search_apartment" (confidence: 0.95)
    ↓
[3. Slot Extraction]
    → Slots: {
        so_phong_ngu: "2",
        gia_ban: "4 tỷ",
        huong: "Nam"
      }
    ↓
[4. Normalization]
    → Normalized: {
        so_phong_ngu: 2,
        gia_ban: {max: 4000},
        huong: "Nam"
      }
    ↓
[5. Context Merger]
    → Merged with previous context (if any)
    ↓
[Search Handler]
    → Query MongoDB/Qdrant với filters
```

## 🚀 Cài đặt

### 1. Yêu cầu hệ thống

- Python 3.10+
- MongoDB (local hoặc cloud)
- Qdrant (local hoặc cloud)
- Gemini API Key

### 2. Clone và cài đặt

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Cấu hình môi trường

Tạo file `.env`:

```env
# API Keys
GEMINI_API_KEY=your_gemini_api_key

# Qdrant
QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=your_api_key
QDRANT_COLLECTION=real_estate_ai

# MongoDB
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB=real_estate_db

# Google Services
GOOGLE_SERVICE_ACCOUNT_FILE=service-account.json
GOOGLE_SPREADSHEET_ID=your_spreadsheet_id
```

### 4. Chạy ứng dụng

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

## 📡 API Endpoints

### Chat API

#### `POST /api/v1/chat`

Endpoint chính xử lý tất cả các loại tương tác.

**Request:**
```json
{
  "message": "Tìm căn 2 phòng ngủ giá dưới 4 tỷ",
  "user_id": "user123",
  "session_id": "session456"
}
```

**Response:**
```json
{
  "message": "🏠 1. Căn A2-15-02 (Tòa A2, Tầng 15)...",
  "success": true,
  "user_id": "user123",
  "session_id": "session456",
  "type": "apartment_search",
  "search_results": [...],
  "filters_used": {...},
  "results_count": 5
}
```

### Listings API

#### `GET /api/v1/listings/search`

Tìm kiếm trực tiếp không qua AI.

**Parameters:**
- `so_phong_ngu`: Số phòng ngủ
- `gia_min`: Giá tối thiểu (triệu VNĐ)
- `gia_max`: Giá tối đa (triệu VNĐ)
- `huong`: Hướng
- `limit`: Số kết quả tối đa

#### `GET /api/v1/listings/{listing_id}`

Lấy thông tin chi tiết căn hộ.

### Appointments API

#### `POST /api/v1/appointments/book`

Đặt lịch hẹn xem nhà hoặc tư vấn.

**Request:**
```json
{
  "user_id": "user123",
  "appointment_type": "viewing",
  "datetime": "2024-12-20T10:00:00",
  "listing_id": "listing456",
  "notes": "Muốn xem vào buổi sáng"
}
```

#### `GET /api/v1/appointments/user/{user_id}`

Lấy tất cả lịch hẹn của người dùng.

### Admin API

#### `GET /api/v1/admin/stats`

Thống kê hệ thống (yêu cầu quyền admin).

#### `POST /api/v1/admin/listings/update`

Cập nhật dữ liệu listings từ nguồn bên ngoài.

## 🧠 NLU Pipeline

### Intent Categories

1. **search_apartment**: Tìm kiếm căn hộ
2. **show_details**: Hiển thị chi tiết
3. **book_appointment**: Đặt lịch hẹn
4. **ask_question**: Câu hỏi chung
5. **general_conversation**: Trò chuyện

### Slot Types

- `so_phong_ngu`: int (Số phòng ngủ)
- `gia_ban`: dict (Giá bán - min/max)
- `huong`: str (Hướng)
- `view`: str (View)
- `dien_tich`: float (Diện tích m²)
- `toa`: str (Tòa nhà)
- `noi_that`: str (Nội thất)

### Context Management

- Lưu trữ 5 cặp hội thoại gần nhất
- Semantic search cho memories liên quan
- Tự động kết hợp context vào slots hiện tại

## 🔧 Development

### Testing

```bash
# Run tests
pytest

# Run with coverage
pytest --cov=.

# Run specific test
pytest tests/test_nlu_pipeline.py
```

### Logging

Logs được lưu trong folder `logs/`:
- `real_estate_ai_YYYYMMDD.log`: Application logs
- Console output: INFO level
- File output: DEBUG level

### Code Structure

- **Routers**: Xử lý HTTP requests
- **Services**: Business logic và integrations
- **Agents**: Orchestration layer
- **NLU**: Natural language processing
- **Models**: Data schemas
- **Utils**: Shared utilities

## 📊 Database Schema

### MongoDB Collections

#### `listings`
```json
{
  "_id": "...",
  "ma_can": "A2-15-02",
  "toa": "A2",
  "tang": "15",
  "so_phong_ngu": 2,
  "gia_ban": 3500,
  "huong": "Nam",
  "created_at": "2024-01-01T00:00:00",
  "updated_at": "2024-01-01T00:00:00"
}
```

#### `users`
```json
{
  "_id": "...",
  "username": "user123",
  "email": "user@example.com",
  "role": "user",
  "created_at": "2024-01-01T00:00:00"
}
```

#### `appointments`
```json
{
  "_id": "...",
  "user_id": "user123",
  "appointment_type": "viewing",
  "datetime": "2024-12-20T10:00:00",
  "listing_id": "listing456",
  "status": "scheduled",
  "created_at": "2024-01-01T00:00:00"
}
```

### Qdrant Collection

#### `real_estate_ai`
```json
{
  "id": "...",
  "vector": [0.1, 0.2, ...],  // 768 dimensions
  "payload": {
    "text": "Tìm căn 2 phòng ngủ",
    "user_id": "user123",
    "session_id": "session456",
    "role": "user",
    "timestamp": "2024-01-01T00:00:00",
    "type": "conversation"
  }
}
```

## 🛡️ Security

- Environment variables cho sensitive data
- JWT tokens cho authentication
- Role-based access control
- Input validation với Pydantic
- SQL injection protection với MongoDB
- Rate limiting (TODO)

## 🚀 Deployment

### Docker

```bash
# Build image
docker build -t real-estate-ai-backend .

# Run container
docker run -p 8000:8000 --env-file .env real-estate-ai-backend
```

### VPS Deployment

1. Setup Python environment
2. Install dependencies
3. Configure systemd service
4. Setup nginx reverse proxy
5. Enable SSL with Let's Encrypt

## 📝 TODO

- [ ] Implement authentication middleware
- [ ] Add rate limiting
- [ ] Implement caching layer
- [ ] Add more comprehensive tests
- [ ] Improve NLU models
- [ ] Add voice input support
- [ ] Implement notifications (email/Zalo)
- [ ] Add analytics dashboard

## 🤝 Contributing

Contributions are welcome! Please follow these steps:

1. Fork the repository
2. Create feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit changes (`git commit -m 'Add AmazingFeature'`)
4. Push to branch (`git push origin feature/AmazingFeature`)
5. Open Pull Request

## 📄 License

This project is licensed under the MIT License.

---

# English

## 📋 Overview

Backend system for Intelligent Real Estate AI Agent with complete NLU (Natural Language Understanding) pipeline. Built on FastAPI, integrated with Gemini AI, Qdrant Vector Database, and MongoDB.

### ✨ Key Features

- 🧠 **Complete NLU Pipeline**: Natural language processing through 5 stages
  - Preprocessing: Text cleaning and normalization
  - Intent Classification: User intent classification
  - Slot Extraction: Entity information extraction
  - Normalization: Value standardization
  - Context Merger: Conversation context integration

- 🏠 **Listings Management**: CRUD and search for real estate
- 📅 **Appointment Management**: Google Calendar integration
- 💬 **Conversation Memory**: Context storage and search with Qdrant
- 🔍 **Smart Search**: Support for complex filters and semantic search
- 🛡️ **Authentication**: JWT and OAuth2 (optional for MVP)

## 🏗️ Architecture

See Vietnamese section for detailed architecture diagram.

## 🔄 Processing Flow

### 1. Chat Flow with NLU Pipeline

```
User Input → Router → Sales Agent → NLU Pipeline
  → Intent Handler → Services → Response
```

### 2. Detailed NLU Pipeline

```
Input Text
  → Preprocessing (normalization)
  → Intent Classification (search_apartment, book_appointment, etc.)
  → Slot Extraction (bedrooms, price, direction, etc.)
  → Normalization (standardize values)
  → Context Merger (integrate conversation history)
  → Handler Execution
```

## 🚀 Installation

### 1. System Requirements

- Python 3.10+
- MongoDB (local or cloud)
- Qdrant (local or cloud)
- Gemini API Key

### 2. Clone and Install

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Environment Configuration

Create `.env` file:

```env
# API Keys
GEMINI_API_KEY=your_gemini_api_key

# Qdrant
QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=your_api_key
QDRANT_COLLECTION=real_estate_ai

# MongoDB
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB=real_estate_db
```

### 4. Run Application

```bash
# Development
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Production
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

Access:
- API Docs: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- Health Check: http://localhost:8000/api/v1/health

## 📡 API Endpoints

See Vietnamese section for detailed API documentation.

### Main Endpoints

- `POST /api/v1/chat` - Main conversational interface
- `GET /api/v1/listings/search` - Direct listing search
- `POST /api/v1/appointments/book` - Book appointments
- `GET /api/v1/health` - Health check
- `GET /api/v1/admin/stats` - System statistics

## 🧠 NLU Pipeline

### Supported Intents

1. **search_apartment**: Search for properties
2. **show_details**: Display details
3. **book_appointment**: Schedule appointments
4. **ask_question**: General questions
5. **general_conversation**: Casual conversation

### Extractable Slots

- `so_phong_ngu`: Number of bedrooms (int)
- `gia_ban`: Sale price (dict with min/max)
- `huong`: Direction (string)
- `view`: View (string)
- `dien_tich`: Area in m² (float)
- `toa`: Building/Tower (string)
- `noi_that`: Furniture status (string)

## 🔧 Development

### Testing

```bash
pytest
pytest --cov=.
```

### Logging

Logs are stored in `logs/` directory with DEBUG level for files and INFO for console.

## 🛡️ Security

- Environment variables for sensitive data
- JWT token authentication
- Role-based access control
- Input validation with Pydantic
- MongoDB injection protection

## 📄 License

MIT License

---

**🏠 Real Estate AI Agent - Production Ready with Complete NLU Pipeline! ✨**

