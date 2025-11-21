"""
Data Management Router - File upload and processing endpoints
Handles Excel to JSON conversion and Qdrant data uploads
"""

import json
import logging
import os
from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.concurrency import run_in_threadpool
from typing import Optional
from pathlib import Path
from pydantic import BaseModel

from services.data_service import DataService, DataServiceError
from services.qdrant_service import QdrantService
from services.embedding_service import get_embedding_service

# Configure logger
logger = logging.getLogger("data_management")
logger.setLevel(logging.INFO)

router = APIRouter(prefix="/api/v1/data", tags=["data-management"])

# Initialize services
data_service = DataService()
qdrant_service = QdrantService()

# Response models
class ScanDataResponse(BaseModel):
    message: str
    batch_id: Optional[str]
    total_records: int
    json_file: Optional[str]
    preview: list
    error: Optional[str]

class UploadDataResponse(BaseModel):
    success: bool
    total_records: int
    uploaded: int
    collection: str
    source_file: Optional[str]
    error: Optional[str] = None

class BatchInfoResponse(BaseModel):
    batch_id: str
    source_file: str
    total_records: int
    json_file: str


@router.post("/scan", response_model=ScanDataResponse)
async def scan_data(
    file: UploadFile = File(...),
    sheet_name: Optional[str] = None
):
    """
    Upload and process Excel file to JSON
    
    Both Excel and JSON files are saved in: upload/YYYY/MM/DD/
    
    - **file**: Excel file (.xlsx, .xls) to process
    - **sheet_name**: Optional sheet name to process (case-insensitive). If not provided, uses first sheet.
    
    Returns processing results with list of records
    
    Examples:
    - sheet_name="Sheet1" or "sheet1" (case-insensitive)
    - sheet_name=None (uses first sheet)
    """
    try:
        # Validate file type
        if not file.filename.lower().endswith(('.xlsx', '.xls')):
            raise HTTPException(
                status_code=400,
                detail="Only Excel files (.xlsx, .xls) are supported"
            )
        
        # Validate file size (max 50MB)
        file_content = await file.read()
        if len(file_content) > 50 * 1024 * 1024:
            raise HTTPException(
                status_code=400,
                detail="File size exceeds 50MB limit"
            )
        
        # Process Excel file with optional sheet name in a separate thread
        result = await run_in_threadpool(
            data_service.process_excel_upload,
            file_content=file_content,
            filename=file.filename,
            sheet_name=sheet_name
        )
        
        if result["error"] is None:
            return ScanDataResponse(**result)
        else:
            raise HTTPException(status_code=500, detail=f"Processing failed: {result['error']}")
    
    except HTTPException:
        raise
    except DataServiceError as e:
        raise HTTPException(status_code=400, detail=e.message)
    except Exception as e:
        logger.error(f"Error in scan_data: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")


@router.post("/upload-json", response_model=UploadDataResponse)
async def upload_json_to_qdrant(
    file: UploadFile = File(...),
    collection_name: Optional[str] = None
):
    """
    Upload JSON file to Qdrant vector database
    
    This endpoint:
    1. Validates JSON structure
    2. Generates embeddings using Vietnamese_Embedding model
    3. Uploads to Qdrant with proper indexing
    
    - **file**: JSON file generated from scan_data endpoint
    - **collection_name**: Optional target collection name (defaults to env QDRANT_COLLECTION)
    
    Returns upload results with success/failure counts
    """
    try:
        # Validate file type
        if not file.filename.lower().endswith('.json'):
            raise HTTPException(
                status_code=400,
                detail="Only JSON files are supported"
            )
        
        # Validate file size (max 100MB)
        file_content = await file.read()
        if len(file_content) > 100 * 1024 * 1024:
            raise HTTPException(
                status_code=400,
                detail="File size exceeds 100MB limit"
            )
        
        # Parse JSON content
        try:
            json_data = json.loads(file_content.decode('utf-8'))
        except json.JSONDecodeError as e:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid JSON format: {str(e)}"
            )
        
        # Validate JSON structure
        if not data_service.validate_json_structure(json_data):
            raise HTTPException(
                status_code=400,
                detail="Invalid JSON structure. Expected format: {'batch_id': '...', 'data': [...]}"
            )
        
        # Save JSON temporarily
        import tempfile
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as tmp:
            json.dump(json_data, tmp, ensure_ascii=False, indent=2)
            tmp_path = tmp.name
        
        try:
            # Upload to Qdrant in a separate thread
            logger.info(f"Starting upload to Qdrant for file: {file.filename}")
            
            result = await run_in_threadpool(
                qdrant_service.upload_from_json,
                json_path=tmp_path,
                collection_name=collection_name
            )
            
            if result['success']:
                return UploadDataResponse(**result)
            else:
                error_msg = result.get('error', 'Upload failed')
                raise HTTPException(status_code=500, detail=f"Upload failed: {error_msg}")
        
        finally:
            # Clean up temp file
            try:
                os.unlink(tmp_path)
            except:
                pass
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in upload_json_to_qdrant: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.get("/collection-info")
async def get_collection_info(collection_name: Optional[str] = None):
    """
    Get information about a Qdrant collection
    
    - **collection_name**: Optional collection name (defaults to env QDRANT_COLLECTION)
    
    Returns collection statistics
    """
    try:
        if collection_name is None:
            collection_name = os.getenv("QDRANT_COLLECTION", "real_estate_listings")
        
        count = await run_in_threadpool(
            qdrant_service.count,
            collection_name
        )
        
        return {
            "collection_name": collection_name,
            "total_points": count,
            "url": qdrant_service.url
        }
    
    except Exception as e:
        logger.error(f"Error getting collection info: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get collection info: {str(e)}")


@router.delete("/cleanup")
async def cleanup_old_files(days: int = 7):
    """
    Clean up old uploaded and processed files
    
    - **days**: Files older than this many days will be deleted (default: 7)
    """
    try:
        await run_in_threadpool(data_service.cleanup_old_files, days)
        return {
            "success": True,
            "message": f"Cleaned up files older than {days} days"
        }
    
    except Exception as e:
        logger.error(f"Error cleaning up files: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Cleanup failed: {str(e)}")
