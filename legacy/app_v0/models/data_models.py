"""
Data Models Module
==================

Shared Pydantic models for data management and processing.
"""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel

class ScanDataResponse(BaseModel):
    """Response model for scan data endpoint."""
    message: str
    batch_id: Optional[str]
    total_records: int
    json_file: Optional[str]
    preview: list
    error: Optional[str]

class UploadDataResponse(BaseModel):
    """Response model for upload data endpoint."""
    success: bool
    total_records: int
    uploaded: int
    collection: str
    source_file: Optional[str]
    error: Optional[str] = None

class BatchInfoResponse(BaseModel):
    """Response model for batch info."""
    batch_id: str
    source_file: str
    total_records: int
    json_file: str
