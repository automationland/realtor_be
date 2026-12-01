# Tests Folder

This folder contains test scripts for the Real Estate AI Backend.

> **Note:** This folder is in `.gitignore` and won't be committed to the repository.

## Quick Start

```bash
cd backend

# Run ALL tests
python -m tests.run_all_tests

# Run only unit tests (fast)
python -m tests.run_all_tests --unit

# Run only integration tests
python -m tests.run_all_tests --integration

# Quick mode - skip slow tests (NLU, E2E)
python -m tests.run_all_tests --quick

# Verbose output
python -m tests.run_all_tests -v
```

---

## 📋 Test Structure

### Unit Tests (Test từng component)

| File | Component | Description |
|------|-----------|-------------|
| `test_data_service.py` | DataService | Excel processing, price/area conversion, column mapping |
| `test_embedding_service.py` | EmbeddingService | Text embedding generation, similarity |
| `test_qdrant_service.py` | QdrantService | Vector DB CRUD, khu_vuc enrichment |
| `test_qdrant_query.py` | QdrantService | Query with filters (khu_vuc, price, rooms) |
| `test_memory.py` | ConversationSTM | Slot management, context tracking |
| `test_decision_chain.py` | DecisionEngine | Action decisions, filter extraction |

### Integration Tests (Test flow)

| File | Flow | Description |
|------|------|-------------|
| `test_nlu_chain.py` | NLU → Slots | Intent detection, slot extraction |
| `test_search_flow.py` | Full E2E | NLU → Decision → Retrieval → Response |
| `test_khu_vuc.py` | Qdrant | khu_vuc field derivation and indexing |

### Utility Scripts

| File | Description |
|------|-------------|
| `add_indexes.py` | Add missing payload indexes to Qdrant |
| `run_all_tests.py` | Master test runner |

---

## 🔧 Running Individual Tests

```bash
cd backend

# Unit tests
python -m tests.test_data_service
python -m tests.test_embedding_service
python -m tests.test_memory
python -m tests.test_decision_chain
python -m tests.test_qdrant_query

# Integration tests
python -m tests.test_nlu_chain
python -m tests.test_search_flow
python -m tests.test_khu_vuc

# Utility
python -m tests.add_indexes
```

---

## 📊 Test Coverage

### Data Processing
- ✅ Price conversion (triệu → VND)
- ✅ Price range → single value (max)
- ✅ Area conversion (string → float)
- ✅ Column detection/mapping
- ✅ ma_can parsing (toa/tang/can extraction)
- ✅ Room extraction from loai_phong

### Embedding Service
- ✅ Single text encoding
- ✅ Batch encoding
- ✅ Vector dimension check
- ✅ Similarity comparison
- ✅ Empty text handling

### Qdrant Service
- ✅ Collection management
- ✅ Point upsert
- ✅ Vector search
- ✅ Filter by khu_vuc
- ✅ Filter by so_phong_ngu
- ✅ Filter by price range
- ✅ Combined filters
- ✅ khu_vuc enrichment from filename

### Memory (STM)
- ✅ Initialization
- ✅ Slot update
- ✅ Slot merge
- ✅ Slot override
- ✅ Message history
- ✅ Context retrieval
- ✅ Slot clearing
- ✅ Dialog state transitions

### NLU Chain
- ✅ search_apartment intent
- ✅ greeting intent
- ✅ Slot extraction (rooms, price, area)
- ✅ Context merge with STM

### Decision Chain
- ✅ SEARCH_LISTINGS action
- ✅ ASK_SLOT action
- ✅ RESPOND action
- ✅ Filter extraction

### Full Flow (E2E)
- ✅ Simple search request
- ✅ Search with filters
- ✅ Multi-turn conversation
- ✅ Session state update
- ✅ Response time check

---

## ➕ Adding New Tests

1. Create `test_<feature>.py` in this folder
2. Add imports:
   ```python
   import os
   import sys
   import io
   
   # Fix Windows encoding
   sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
   
   # Add backend to path
   backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
   sys.path.insert(0, backend_dir)
   ```
3. Create test class with test methods
4. Add `run_all_tests()` method
5. Add `main()` with summary output
6. Register in `run_all_tests.py` (UNIT_TESTS or INTEGRATION_TESTS)

---

## 🐛 Troubleshooting

### UnicodeEncodeError on Windows
Tests include encoding fix at the top. If you still get errors:
```bash
set PYTHONIOENCODING=utf-8
python -m tests.run_all_tests
```

### Module not found
Make sure you're running from `backend/` directory:
```bash
cd backend
python -m tests.test_xxx
```

### Qdrant connection error
Check that Qdrant is running and `.env` has correct credentials:
```
QDRANT_URL=https://xxx.cloud.qdrant.io:6333
QDRANT_API_KEY=xxx
```
