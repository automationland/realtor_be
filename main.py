"""
FastAPI Main Application Entry Point
Real Estate AI Chatbot Backend
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from routers.nlu_router import router as nlu_router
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


# Import routers
from routers import chat, listings, admin, schedule, data_management

# Lifespan context manager for startup/shutdown events
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("Starting Real Estate AI Chatbot Backend")
    yield
    # Shutdown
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

# Include routers
app.include_router(chat)
app.include_router(listings)
app.include_router(admin)
app.include_router(schedule)
app.include_router(data_management)
app.include_router(nlu_router)

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "real-estate-ai-chatbot"}


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "message": "Real Estate AI Chatbot Backend API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }

