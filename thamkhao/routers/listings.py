"""
Listings Router - Pure search endpoints without conversational AI
Direct CRUD and search operations for real estate listings
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List
from models.schemas import ListingResponse, SearchFilter
from services.listings_service import ListingsService

router = APIRouter(prefix="/api/v1/listings", tags=["listings"])

# Initialize listings service
listings_service = ListingsService()

@router.get("/search", response_model=ListingResponse)
async def search_listings(
    so_phong_ngu: Optional[int] = Query(None, description="Number of bedrooms"),
    gia_min: Optional[float] = Query(None, description="Minimum price in millions VND"),
    gia_max: Optional[float] = Query(None, description="Maximum price in millions VND"),
    huong: Optional[str] = Query(None, description="Direction"),
    toa: Optional[str] = Query(None, description="Tower/Building"),
    limit: int = Query(10, description="Maximum results to return")
):
    """
    Direct search endpoint without AI processing
    
    Pure filter-based search for listings
    """
    try:
        # TODO: Implement search logic using listings_service
        # Build filters from query parameters
        filters = SearchFilter(
            so_phong_ngu=so_phong_ngu,
            gia_ban={"min": gia_min, "max": gia_max} if gia_min or gia_max else None,
            huong=[huong] if huong else None,
            toa=toa
        )
        
        # Search listings
        results = await listings_service.search(filters, limit=limit)
        
        return ListingResponse(
            success=True,
            results=results,
            total=len(results)
        )
        
    except Exception as e:
        print(f"Error in search endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{listing_id}")
async def get_listing_by_id(listing_id: str):
    """Get specific listing by ID"""
    try:
        # TODO: Implement get by ID logic
        listing = await listings_service.get_by_id(listing_id)
        
        if not listing:
            raise HTTPException(status_code=404, detail="Listing not found")
        
        return listing
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error getting listing: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/")
async def get_all_listings(
    skip: int = Query(0, description="Number of records to skip"),
    limit: int = Query(10, description="Maximum records to return")
):
    """Get all listings with pagination"""
    try:
        # TODO: Implement get all with pagination
        listings = await listings_service.get_all(skip=skip, limit=limit)
        
        return {
            "success": True,
            "results": listings,
            "skip": skip,
            "limit": limit
        }
        
    except Exception as e:
        print(f"Error getting all listings: {e}")
        raise HTTPException(status_code=500, detail=str(e))

