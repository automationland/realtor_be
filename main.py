"""
FastAPI Main Application Entry Point
File này chỉ chịu trách nhiệm "lắp ráp" (assemble) ứng dụng.
"""
import logging
from fastapi import FastAPI
# from fastapi.middleware.cors import CORSMiddleware

from core.lifespan import lifespan 
# from routers import chat, listings, schedule, admin 

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [%(levelname)s] - %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    lifespan=lifespan, 
)

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"], 
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )


logger.info("Attaching routers...")
# app.include_router(chat.router, tags=["Chat"])
# app.include_router(listings.router, tags=["Listings"])
# app.include_router(schedule.router, tags=["Schedule"])
# app.include_router(admin.router, tags=["Admin"])
logger.info("All routers attached.")