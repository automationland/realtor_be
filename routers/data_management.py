"""
Data Management Router - File upload and processing endpoints
Handles Excel to JSON conversion and Qdrant data uploads
"""

import json
import os
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from fastapi.concurrency import run_in_threadpool
from typing import Optional
from pathlib import Path

from models import ScanDataResponse, UploadDataResponse, BatchInfoResponse
from services.data_service import DataService, DataServiceError
# TODO: Implement qdrant_service for uploading to vector database
# from services.qdrant_service import qdrant_service


router = APIRouter(prefix="/api/v1/data", tags=["data-management"])

# Initialize services
data_service = DataService()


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
        import logging
        logger = logging.getLogger("data_management")
        logger.error(f"Error in scan_data: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")

@router.post("/upload", response_model=UploadDataResponse)
async def upload_data(
    file: UploadFile = File(...),
    collection_name: Optional[str] = None,
    batch_size: int = 100
):
    """
    Upload JSON file to Qdrant vector database

    - **file**: JSON file generated from scan_data endpoint
    - **collection_name**: Optional target collection name (defaults to config)
    - **batch_size**: Number of records to upload per batch (default: 100)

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
        if len(file_content) > 100 * 1024 * 1024:  # 100MB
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

        # TODO: Implement Qdrant upload functionality
        # For now, return a placeholder response
        raise HTTPException(
            status_code=501,
            detail="Qdrant upload not implemented yet. Please implement qdrant_service first."
        )
        
        # Placeholder for future implementation:
        # upload_result = qdrant_service.upload_json_data_to_qdrant(
        #     json_data=json_data,
        #     collection_name=collection_name,
        #     batch_size=batch_size
        # )
        #
        # if upload_result["success"]:
        #     return UploadDataResponse(**upload_result)
        # else:
        #     error_msg = upload_result.get("error", upload_result.get("message", "Upload failed"))
        #     raise HTTPException(status_code=500, detail=f"Upload failed: {error_msg}")

    except HTTPException:
        raise
    except DataServiceError as e:
        raise HTTPException(status_code=400, detail=e.message)
    except Exception as e:
        import logging
        logger = logging.getLogger("data_management")
        logger.error(f"Error in upload_data: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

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
        import logging
        logger = logging.getLogger("data_management")
        logger.error(f"Error cleaning up files: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Cleanup failed: {str(e)}")
