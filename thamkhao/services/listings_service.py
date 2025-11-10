"""
Listings Service - Business logic for real estate listings

Handles:
- CRUD operations for listings
- Search with filters
- Integration with MongoDB and Qdrant
- Data synchronization with Google Sheets
"""

from typing import Dict, Any, List, Optional
from services.mongo_service import MongoService
from services.qdrant_service import QdrantService

class ListingsService:
    """Service for managing real estate listings"""
    
    def __init__(self):
        """Initialize listings service"""
        self.mongo_service = MongoService()
        self.qdrant_service = QdrantService()
    
    async def search(
        self,
        filters: Dict[str, Any],
        limit: int = 10
    ) -> List[Dict]:
        """
        Search listings with filters
        
        Args:
            filters: Search filters
            limit: Maximum results
            
        Returns:
            List of matching listings
        """
        try:
            # Search in MongoDB
            results = await self.mongo_service.search_listings(
                filters=filters,
                limit=limit
            )
            
            return results
            
        except Exception as e:
            print(f"❌ Error searching listings: {e}")
            return []
    
    async def get_by_id(self, listing_id: str) -> Optional[Dict]:
        """
        Get specific listing by ID
        
        Args:
            listing_id: Listing identifier
            
        Returns:
            Listing data or None
        """
        try:
            listing = await self.mongo_service.get_listing(listing_id)
            return listing
            
        except Exception as e:
            print(f"❌ Error getting listing: {e}")
            return None
    
    async def get_all(
        self,
        skip: int = 0,
        limit: int = 10
    ) -> List[Dict]:
        """
        Get all listings with pagination
        
        Args:
            skip: Number to skip
            limit: Maximum results
            
        Returns:
            List of listings
        """
        try:
            # Get from MongoDB
            results = await self.mongo_service.search_listings(
                filters={},
                skip=skip,
                limit=limit
            )
            
            return results
            
        except Exception as e:
            print(f"❌ Error getting all listings: {e}")
            return []
    
    async def create(self, listing_data: Dict) -> str:
        """
        Create new listing
        
        Args:
            listing_data: Listing information
            
        Returns:
            Created listing ID
        """
        try:
            # Validate data
            # TODO: Add validation logic
            
            # Create in MongoDB
            listing_id = await self.mongo_service.create_listing(listing_data)
            
            # TODO: Optionally index in Qdrant for semantic search
            
            return listing_id
            
        except Exception as e:
            print(f"❌ Error creating listing: {e}")
            raise
    
    async def update(self, listing_id: str, update_data: Dict) -> bool:
        """
        Update existing listing
        
        Args:
            listing_id: Listing ID to update
            update_data: Updated fields
            
        Returns:
            Success status
        """
        try:
            success = await self.mongo_service.update_listing(
                listing_id=listing_id,
                update_data=update_data
            )
            
            return success
            
        except Exception as e:
            print(f"❌ Error updating listing: {e}")
            return False
    
    async def delete(self, listing_id: str) -> bool:
        """
        Delete listing
        
        Args:
            listing_id: Listing ID to delete
            
        Returns:
            Success status
        """
        try:
            success = await self.mongo_service.delete_listing(listing_id)
            return success
            
        except Exception as e:
            print(f"❌ Error deleting listing: {e}")
            return False
    
    async def update_data(
        self,
        source: str,
        data: Any
    ) -> Dict[str, Any]:
        """
        Update listings data from external source
        
        Args:
            source: Data source (google_sheets, csv, etc.)
            data: Data to import
            
        Returns:
            Import results
        """
        try:
            # TODO: Implement data import logic
            # - Validate incoming data
            # - Transform to standard format
            # - Bulk upsert to MongoDB
            # - Update Qdrant indexes if needed
            
            updated_count = 0
            
            return {
                "success": True,
                "updated_count": updated_count,
                "source": source
            }
            
        except Exception as e:
            print(f"❌ Error updating data: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def health_check(self) -> Dict[str, bool]:
        """Check health of listings service dependencies"""
        return {
            "mongo": self.mongo_service.health_check(),
            "qdrant": self.qdrant_service.health_check()
        }

