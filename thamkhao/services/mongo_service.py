"""
MongoDB Service - Database operations

Handles:
- MongoDB connection management
- CRUD operations for listings
- User data management
- Appointment storage
- Transaction logging
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
import pymongo
from pymongo import MongoClient
from config.settings import MONGODB_CONFIG

class MongoService:
    """Service for MongoDB operations"""
    
    def __init__(self):
        """Initialize MongoDB service"""
        self.config = MONGODB_CONFIG
        self.client: Optional[MongoClient] = None
        self.db = None
        self._initialize_connection()
    
    def _initialize_connection(self):
        """Initialize MongoDB connection"""
        try:
            # Connect to MongoDB
            self.client = MongoClient(
                self.config["uri"],
                serverSelectionTimeoutMS=5000
            )
            
            # Get database
            self.db = self.client[self.config["database_name"]]
            
            # Test connection
            self.client.server_info()
            
            print("✅ MongoDB connected successfully")
            
        except Exception as e:
            print(f"❌ Error connecting to MongoDB: {e}")
            self.client = None
            self.db = None
    
    def get_collection(self, collection_name: str):
        """Get MongoDB collection"""
        if not self.db:
            raise Exception("MongoDB not connected")
        return self.db[collection_name]
    
    # Listings operations
    async def create_listing(self, listing_data: Dict[str, Any]) -> str:
        """
        Create new listing
        
        Args:
            listing_data: Listing information
            
        Returns:
            Listing ID
        """
        try:
            listings = self.get_collection("listings")
            
            # Add metadata
            listing_data["created_at"] = datetime.now()
            listing_data["updated_at"] = datetime.now()
            
            result = listings.insert_one(listing_data)
            return str(result.inserted_id)
            
        except Exception as e:
            print(f"❌ Error creating listing: {e}")
            raise
    
    async def get_listing(self, listing_id: str) -> Optional[Dict]:
        """Get listing by ID"""
        try:
            listings = self.get_collection("listings")
            listing = listings.find_one({"_id": listing_id})
            return listing
            
        except Exception as e:
            print(f"❌ Error getting listing: {e}")
            return None
    
    async def update_listing(self, listing_id: str, update_data: Dict) -> bool:
        """Update listing"""
        try:
            listings = self.get_collection("listings")
            
            # Add update timestamp
            update_data["updated_at"] = datetime.now()
            
            result = listings.update_one(
                {"_id": listing_id},
                {"$set": update_data}
            )
            
            return result.modified_count > 0
            
        except Exception as e:
            print(f"❌ Error updating listing: {e}")
            return False
    
    async def delete_listing(self, listing_id: str) -> bool:
        """Delete listing"""
        try:
            listings = self.get_collection("listings")
            result = listings.delete_one({"_id": listing_id})
            return result.deleted_count > 0
            
        except Exception as e:
            print(f"❌ Error deleting listing: {e}")
            return False
    
    async def search_listings(
        self,
        filters: Dict[str, Any],
        skip: int = 0,
        limit: int = 10
    ) -> List[Dict]:
        """
        Search listings with filters
        
        Args:
            filters: Search filters
            skip: Number to skip (pagination)
            limit: Maximum results
            
        Returns:
            List of matching listings
        """
        try:
            listings = self.get_collection("listings")
            
            # Build MongoDB query from filters
            query = self._build_query(filters)
            
            # Execute search
            cursor = listings.find(query).skip(skip).limit(limit)
            results = list(cursor)
            
            return results
            
        except Exception as e:
            print(f"❌ Error searching listings: {e}")
            return []
    
    def _build_query(self, filters: Dict[str, Any]) -> Dict:
        """Build MongoDB query from filters"""
        query = {}
        
        # TODO: Implement filter to query conversion
        # Handle different filter types:
        # - Exact matches
        # - Range queries (price, area)
        # - Text search
        # - Array contains
        
        return query
    
    # User operations
    async def create_user(self, user_data: Dict) -> str:
        """Create new user"""
        try:
            users = self.get_collection("users")
            user_data["created_at"] = datetime.now()
            result = users.insert_one(user_data)
            return str(result.inserted_id)
        except Exception as e:
            print(f"❌ Error creating user: {e}")
            raise
    
    async def get_user(self, user_id: str) -> Optional[Dict]:
        """Get user by ID"""
        try:
            users = self.get_collection("users")
            return users.find_one({"_id": user_id})
        except Exception as e:
            print(f"❌ Error getting user: {e}")
            return None
    
    # Appointment operations
    async def create_appointment(self, appointment_data: Dict) -> str:
        """Create new appointment"""
        try:
            appointments = self.get_collection("appointments")
            appointment_data["created_at"] = datetime.now()
            result = appointments.insert_one(appointment_data)
            return str(result.inserted_id)
        except Exception as e:
            print(f"❌ Error creating appointment: {e}")
            raise
    
    async def get_user_appointments(self, user_id: str) -> List[Dict]:
        """Get all appointments for a user"""
        try:
            appointments = self.get_collection("appointments")
            cursor = appointments.find({"user_id": user_id})
            return list(cursor)
        except Exception as e:
            print(f"❌ Error getting appointments: {e}")
            return []
    
    # Conversation logging
    async def log_conversation(self, conversation_data: Dict):
        """Log conversation for analytics"""
        try:
            logs = self.get_collection("conversation_logs")
            conversation_data["timestamp"] = datetime.now()
            logs.insert_one(conversation_data)
        except Exception as e:
            print(f"❌ Error logging conversation: {e}")
    
    # Health check
    def health_check(self) -> bool:
        """Check if MongoDB is healthy"""
        try:
            if not self.client:
                return False
            
            self.client.server_info()
            return True
            
        except Exception as e:
            print(f"❌ MongoDB health check failed: {e}")
            return False
    
    def close(self):
        """Close MongoDB connection"""
        if self.client:
            self.client.close()
            print("✅ MongoDB connection closed")

