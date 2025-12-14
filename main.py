"""
FastAPI Main Application Entry Point
Real Estate AI Chatbot Backend
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

import logging
import sys

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        # logging.FileHandler("app.log") # Optional: log to file
    ]
)
logger = logging.getLogger("main")

# --- IMPORT CẤU HÌNH & DATABASE (MỚI) ---
from config.settings import SECURITY
from core.database import engine
from models import user as user_model  # Import để SQLAlchemy nhận diện được bảng User

# --- IMPORT ROUTERS ---
from routers.nlu_router import router as nlu_router
# Lưu ý: Đảm bảo các file chat.py, listings.py... đã tồn tại trong thư mục routers
# Nếu chưa có, hãy tạm thời comment lại để tránh lỗi.
from routers import chat, listings, admin, schedule, data_management
from routers import auth

# Lifespan context manager: Xử lý sự kiện khi Start/Stop server
@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Starting Real Estate AI Chatbot Backend")
    try:
        user_model.Base.metadata.create_all(bind=engine)
        print("Database tables created successfully.")
    except Exception as e:
        print(f"Error creating database tables: {e}")
    yield
    # --- SHUTDOWN ---
    print("Shutting down Real Estate AI Chatbot Backend")

# Create FastAPI app
app = FastAPI(
    title="Real Estate AI Chatbot API",
    description="Backend API for Vietnamese Real Estate AI Chatbot",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # TODO: Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- INCLUDE ROUTERS ---
# Auth Router (Quan trọng: phải trỏ vào biến router bên trong file auth)
app.include_router(auth.router) 

# Các router khác
app.include_router(nlu_router)
app.include_router(chat.router)         
app.include_router(listings.router)     
app.include_router(admin.router)        
app.include_router(schedule.router)
app.include_router(data_management.router)


# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "real-estate-ai-chatbot"}


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information"""
    # Hiển thị trạng thái Auth để dễ debug
    auth_status = "Disabled (Test Mode)" if SECURITY["AUTH_DISABLED"] else "Enabled"
    
    return {
        "message": "Real Estate AI Chatbot Backend API",
        "version": "1.0.0",
        "auth_status": auth_status, # Cho biết Authen đang bật hay tắt
        "docs": "/docs",
        "health": "/health"
    } 