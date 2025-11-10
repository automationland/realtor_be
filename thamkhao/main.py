from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import chat, listings, schedule, admin

app = FastAPI(
    title="Real Estate AI Agent API", 
    version="1.0.0",
    description="Intelligent Real Estate Sales Agent with AI, NLU Pipeline, and Vector Database",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure this properly in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(chat.router)
app.include_router(listings.router)
app.include_router(schedule.router)
app.include_router(admin.router)

@app.get("/")
def root():
    """Root endpoint"""
    return {
        "message": "🏠 Real Estate AI Agent API is running!",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/api/v1/health"
    }

@app.get("/ping")
def ping():
    """Health ping endpoint"""
    return {"status": "pong", "message": "API is responsive"}

if __name__ == "__main__":
    import uvicorn
    print("Starting Real Estate AI Agent API...")
    uvicorn.run(app, host="127.0.0.1", port=8000)

