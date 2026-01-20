"""
FastAPI Main Application Entry Point
Real Estate AI Chatbot Backend
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import os
from dotenv import load_dotenv
import logging
import sys
load_dotenv()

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
from app.config.settings import SECURITY
from app.core.database import engine
from app.models import user as user_model  # Import để SQLAlchemy nhận diện được bảng User

# --- IMPORT ROUTERS ---
from app.routers import auth, chat, listings, admin, schedule, data_management

# Lifespan context manager: Xử lý sự kiện khi Start/Stop server
@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Starting Real Estate AI Chatbot Backend")
    # Database table creation is now handled by Alembic Migrations
    # if ENV != "production":
    #    user_model.Base.metadata.create_all(bind=engine)
    #    print("Database tables created successfully.")
    print("Database managed by Alembic.")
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

ENV = os.getenv("ENV", "dev")
allow_origins = ["*"] if ENV != "production" else [
    # "http://your-frontend.com"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# --- INCLUDE ROUTERS ---
# Auth Router (Quan trọng: phải trỏ vào biến router bên trong file auth)
app.include_router(auth) 

# Các router khác
app.include_router(chat)         
app.include_router(listings)     
app.include_router(admin)        
app.include_router(schedule)
app.include_router(data_management)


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