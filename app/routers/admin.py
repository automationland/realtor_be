"""
Admin Router - /api/v1/admin/*
Administrative operations
"""

from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])

# TODO: Implement stats, data update, logs endpoints

