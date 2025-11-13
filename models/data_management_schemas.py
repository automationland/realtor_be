"""
Data Management Schemas - Pydantic models for data upload and processing endpoints
"""

from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional

# ==================== Data Management Schemas ====================

class ScanDataResponse(BaseModel):
    """Response for /data/scan - Excel to JSON conversion"""
    message: str
    batch_id: Optional[str] = None
    total_records: int = 0
    json_file: Optional[str] = None
    preview: List[Dict[str, Any]] = []
    error: Optional[str] = None

class UploadDataResponse(BaseModel):
    """Response for /data/upload - JSON to Qdrant"""
    success: bool
    message: str
    batch_id: Optional[str] = None
    total_records: int = 0
    uploaded_count: int = 0
    failed_count: int = 0
    collection_name: Optional[str] = None
    error: Optional[str] = None

class BatchInfoResponse(BaseModel):
    """Response for /data/batch/{batch_id} - Get batch info"""
    batch_id: str
    source_file: str
    processed_at: str
    total_records: int
    json_file: str
