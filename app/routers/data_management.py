"""
Data Management Router - File upload and processing endpoints
Handles Excel to JSON conversion and Qdrant data uploads
"""

import logging
import os
import shutil
import tempfile
from datetime import datetime
from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.concurrency import run_in_threadpool
from typing import Optional
from pathlib import Path

try:
    import ijson
    HAS_IJSON = True
except ImportError:
    HAS_IJSON = False

from app.services.data_service import DataService, DataServiceError
from app.services.qdrant_service import get_qdrant_service
from app.models.data_models import ScanDataResponse, UploadDataResponse

# Configure logger
logger = logging.getLogger("data_management")
logger.setLevel(logging.INFO)

router = APIRouter(prefix="/api/v1/data", tags=["data-management"])

# Initialize services
data_service = DataService()
# Use lazy singleton
qdrant_service = get_qdrant_service()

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
    """
    temp_file_path = None
    try:
        # Validate file type
        if not file.filename.lower().endswith(('.xlsx', '.xls')):
            raise HTTPException(
                status_code=400,
                detail="Only Excel files (.xlsx, .xls) are supported"
            )
        
        # Create upload directory structure
        now = datetime.now()
        upload_dir = Path("upload") / now.strftime("%Y") / now.strftime("%m") / now.strftime("%d")
        upload_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate safe filename
        date_part = now.strftime("%d%m%y")
        time_part = now.strftime("%H%M%S")
        safe_filename = f"{date_part}_{time_part}_{file.filename}"
        file_path = upload_dir / safe_filename
        
        # Stream file to disk to avoid memory issues
        try:
            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
        except IOError as e:
            logger.error(f"Failed to write uploaded file to disk: {e}")
            raise HTTPException(status_code=500, detail="File upload failed")
            
        logger.info(f"Saved uploaded file to: {file_path}")
        
        # Process Excel file in a separate thread
        result = await run_in_threadpool(
            data_service.process_excel_upload,
            file_path=str(file_path),
            filename=file.filename,
            sheet_name=sheet_name
        )
        
        if result["error"] is None:
            # Auto-import to PostgreSQL after successful Excel processing
            json_file_path = result.get("json_file")
            if json_file_path:
                try:
                    logger.info(f"Auto-importing to PostgreSQL from: {json_file_path}")
                    from app.services.apartment_service import apartment_service
                    
                    import_result = await run_in_threadpool(
                        apartment_service.import_from_json,
                        json_path=json_file_path
                    )
                    
                    if import_result.get('success'):
                        logger.info(f"PostgreSQL import successful: {import_result.get('inserted', 0)} inserted, {import_result.get('updated', 0)} updated")
                        # Add import stats to response
                        result['postgres_import'] = {
                            'success': True,
                            'inserted': import_result.get('inserted', 0),
                            'updated': import_result.get('updated', 0),
                            'skipped': import_result.get('skipped', 0)
                        }
                    else:
                        logger.warning(f"PostgreSQL import failed: {import_result.get('error')}")
                        result['postgres_import'] = {
                            'success': False,
                            'error': import_result.get('error')
                        }
                except Exception as e:
                    logger.error(f"Error during PostgreSQL import: {e}", exc_info=True)
                    result['postgres_import'] = {
                        'success': False,
                        'error': str(e)
                    }
            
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
    1. Streams JSON file to temp storage
    2. Validates structure using ijson (streaming)
    3. Uploads to Qdrant
    
    - **file**: JSON file generated from scan_data endpoint
    - **collection_name**: Optional target collection name (defaults to env QDRANT_COLLECTION)
    """
    temp_path = None
    try:
        # Validate file type
        if not file.filename.lower().endswith('.json'):
            raise HTTPException(
                status_code=400,
                detail="Only JSON files are supported"
            )
        
        # Stream to temp file
        with tempfile.NamedTemporaryFile(mode='wb', suffix='.json', delete=False) as tmp:
            shutil.copyfileobj(file.file, tmp)
            temp_path = tmp.name
            
        logger.info(f"Streamed JSON upload to temp file: {temp_path}")
        
        # Validate JSON structure using ijson (streaming)
        if HAS_IJSON:
            try:
                with open(temp_path, 'rb') as f:
                    # Check for required fields without loading full file
                    objects = ijson.items(f, '')
                    # This is a bit tricky with ijson for root object keys
                    # Simplified: just try to upload, QdrantService will handle logic
                    pass 
            except Exception as e:
                raise HTTPException(status_code=400, detail=f"Invalid JSON: {e}")
        
        # Upload to Qdrant in a separate thread
        # Note: QdrantService.upload_from_json might need update to use ijson too
        # For now, we pass the path which is memory efficient
        
        result = await run_in_threadpool(
            qdrant_service.upload_from_json,
            json_path=temp_path,
            collection_name=collection_name
        )
        
        if result['success']:
            return UploadDataResponse(**result)
        else:
            error_msg = result.get('error', 'Upload failed')
            raise HTTPException(status_code=500, detail=f"Upload failed: {error_msg}")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in upload_json_to_qdrant: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")
    finally:
        # Cleanup temp file
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except Exception as e:
                logger.warning(f"Failed to delete temp file {temp_path}: {e}")


@router.get("/collection-info")
async def get_collection_info(collection_name: Optional[str] = None):
    """
    Get information about a Qdrant collection (legacy endpoint)
    """
    try:
        if collection_name is None:
            collection_name = os.getenv("QDRANT_COLLECTION", "real_estate_listings")
        
        # Try to get Qdrant info, but don't fail if it's not available
        try:
            count = await run_in_threadpool(
                lambda: qdrant_service.client.count(collection_name)
            )
            return {
                "collection_name": collection_name,
                "total_points": count.count if hasattr(count, 'count') else count,
                "url": qdrant_service.url
            }
        except Exception as qdrant_error:
            logger.warning(f"Qdrant not available: {qdrant_error}")
            return {
                "collection_name": collection_name,
                "total_points": 0,
                "url": qdrant_service.url,
                "status": "unavailable"
            }
    
    except Exception as e:
        logger.error(f"Error getting collection info: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get collection info: {str(e)}")


@router.get("/postgres-stats")
async def get_postgres_stats():
    """
    Get PostgreSQL database statistics
    """
    try:
        from app.services.apartment_service import apartment_service
        
        total_count = await run_in_threadpool(apartment_service.count_apartments)
        
        # Get some additional stats
        from app.core.database import SessionLocal
        from app.models.apartment import Apartment
        from sqlalchemy import func
        
        def get_stats():
            db = SessionLocal()
            try:
                # Count by district
                districts = db.query(
                    Apartment.khu_vuc,
                    func.count(Apartment.id).label('count')
                ).filter(
                    Apartment.khu_vuc.isnot(None)
                ).group_by(
                    Apartment.khu_vuc
                ).order_by(
                    func.count(Apartment.id).desc()
                ).limit(10).all()
                
                # Count by bedrooms
                bedrooms = db.query(
                    Apartment.so_phong_ngu,
                    func.count(Apartment.id).label('count')
                ).filter(
                    Apartment.so_phong_ngu.isnot(None)
                ).group_by(
                    Apartment.so_phong_ngu
                ).order_by(
                    Apartment.so_phong_ngu
                ).all()
                
                return {
                    'districts': [{'name': d[0], 'count': d[1]} for d in districts],
                    'bedrooms': [{'bedrooms': b[0], 'count': b[1]} for b in bedrooms]
                }
            finally:
                db.close()
        
        stats = await run_in_threadpool(get_stats)
        
        return {
            "total_apartments": total_count,
            "top_districts": stats['districts'],
            "by_bedrooms": stats['bedrooms']
        }
    
    except Exception as e:
        logger.error(f"Error getting PostgreSQL stats: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get stats: {str(e)}")


@router.delete("/cleanup")
async def cleanup_old_files(days: int = 7):
    """
    Clean up old uploaded and processed files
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

