"""
Qdrant Service - Vector database for conversation memory

Handles:
- Conversation history storage
- Semantic search for relevant memories
- Context retrieval
- Memory cleanup
"""

import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import pytz
from qdrant_client import QdrantClient
from qdrant_client.http.models import (
    Distance, VectorParams, PointStruct, 
    Filter, FieldCondition, MatchValue, Range
)
from config.settings import QDRANT_CONFIG
from services.gemini_service import GeminiService

# Vietnam timezone
VIETNAM_TZ = pytz.timezone('Asia/Ho_Chi_Minh')

class QdrantService:
    """Service for managing conversation memory in Qdrant"""
    
    def __init__(self):
        """Initialize Qdrant service"""
        self.config = QDRANT_CONFIG
        self.client = None
        self.gemini_service = GeminiService()
        self._initialize_client()
    
    def _initialize_client(self):
        """Initialize Qdrant client and ensure collection exists"""
        try:
            self.client = QdrantClient(
                url=self.config["url"],
                api_key=self.config["api_key"]
            )
            
            # Ensure collection exists
            self._ensure_collection()
            
            print("✅ Qdrant client initialized")
            
        except Exception as e:
            print(f"❌ Error initializing Qdrant: {e}")
            self.client = None
    
    def _ensure_collection(self):
        """Ensure collection exists, create if not"""
        try:
            collection_name = self.config["collection_name"]
            
            # Check if collection exists
            try:
                self.client.get_collection(collection_name)
                print(f"✅ Collection '{collection_name}' exists")
            except Exception:
                # Create collection
                self.client.create_collection(
                    collection_name=collection_name,
                    vectors_config=VectorParams(
                        size=768,  # Gemini embedding size
                        distance=Distance.COSINE
                    )
                )
                print(f"✅ Created collection '{collection_name}'")
                
                # Create indexes
                self._create_indexes()
                
        except Exception as e:
            print(f"❌ Error ensuring collection: {e}")
    
    def _create_indexes(self):
        """Create indexes for efficient querying"""
        try:
            collection_name = self.config["collection_name"]
            
            # Index for user_id
            self.client.create_payload_index(
                collection_name=collection_name,
                field_name="user_id",
                field_schema="keyword"
            )
            
            # Index for session_id
            self.client.create_payload_index(
                collection_name=collection_name,
                field_name="session_id",
                field_schema="keyword"
            )
            
            # Index for timestamp
            self.client.create_payload_index(
                collection_name=collection_name,
                field_name="timestamp_unix",
                field_schema="integer"
            )
            
            print("✅ Created Qdrant indexes")
            
        except Exception as e:
            print(f"⚠️  Warning: Could not create indexes: {e}")
    
    def add_conversation_memory(
        self,
        text: str,
        user_id: str,
        session_id: str,
        role: str = "user",
        metadata: Optional[Dict] = None
    ) -> bool:
        """
        Store conversation message in Qdrant
        
        Args:
            text: Message text
            user_id: User identifier
            session_id: Session identifier
            role: Message role (user/assistant)
            metadata: Additional metadata
            
        Returns:
            Success status
        """
        if not self.client:
            print("⚠️  Qdrant client not available")
            return False
        
        try:
            # Generate embedding
            embedding = self.gemini_service.embed_text(text)
            
            if not embedding:
                print("⚠️  Could not generate embedding")
                return False
            
            # Prepare payload
            current_time = datetime.now(VIETNAM_TZ)
            payload = {
                "text": text,
                "user_id": user_id,
                "session_id": session_id,
                "role": role,
                "timestamp": current_time.isoformat(),
                "timestamp_unix": int(current_time.timestamp()),
                "date": current_time.strftime("%Y-%m-%d"),
                "time": current_time.strftime("%H:%M:%S"),
            }
            
            # Add metadata if provided
            if metadata:
                payload.update(metadata)
            
            # Create point
            point = PointStruct(
                id=int(uuid.uuid4().int >> 64),
                vector=embedding,
                payload=payload
            )
            
            # Upsert to Qdrant
            self.client.upsert(
                collection_name=self.config["collection_name"],
                points=[point]
            )
            
            return True
            
        except Exception as e:
            print(f"❌ Error adding memory to Qdrant: {e}")
            return False
    
    def get_conversation_context(
        self,
        user_id: str,
        session_id: str,
        limit: int = 5
    ) -> List[Dict]:
        """
        Retrieve conversation context for user/session
        
        Args:
            user_id: User identifier
            session_id: Session identifier
            limit: Number of conversation pairs to retrieve
            
        Returns:
            List of conversation messages
        """
        if not self.client:
            return []
        
        try:
            # Build filter
            filters = [
                FieldCondition(key="user_id", match=MatchValue(value=user_id)),
                FieldCondition(key="session_id", match=MatchValue(value=session_id))
            ]
            
            # Scroll through collection
            scroll_result = self.client.scroll(
                collection_name=self.config["collection_name"],
                scroll_filter=Filter(must=filters),
                limit=limit * 2,  # Get more to ensure pairs
                with_payload=True,
                with_vectors=False
            )
            
            # Sort by timestamp
            conversations = sorted(
                scroll_result[0],
                key=lambda x: x.payload.get("timestamp_unix", 0)
            )
            
            # Extract and format
            context = []
            for conv in conversations:
                context.append({
                    "role": conv.payload.get("role"),
                    "text": conv.payload.get("text"),
                    "timestamp": conv.payload.get("timestamp"),
                })
            
            return context[-limit*2:]  # Return last N messages
            
        except Exception as e:
            print(f"❌ Error getting conversation context: {e}")
            return []
    
    def search_relevant_memories(
        self,
        query: str,
        user_id: str,
        limit: int = 5
    ) -> List[Dict]:
        """
        Search for semantically similar memories
        
        Args:
            query: Query text
            user_id: User identifier
            limit: Number of results
            
        Returns:
            List of relevant memories with scores
        """
        if not self.client:
            return []
        
        try:
            # Generate query embedding
            query_embedding = self.gemini_service.embed_text(query)
            
            if not query_embedding:
                return []
            
            # Search
            search_result = self.client.search(
                collection_name=self.config["collection_name"],
                query_vector=query_embedding,
                query_filter=Filter(
                    must=[FieldCondition(key="user_id", match=MatchValue(value=user_id))]
                ),
                limit=limit
            )
            
            # Format results
            memories = []
            for result in search_result:
                memories.append({
                    "text": result.payload.get("text"),
                    "role": result.payload.get("role"),
                    "timestamp": result.payload.get("timestamp"),
                    "score": result.score
                })
            
            return memories
            
        except Exception as e:
            print(f"❌ Error searching memories: {e}")
            return []
    
    def cleanup_old_memories(self, days: int = 30):
        """
        Clean up memories older than specified days
        
        Args:
            days: Number of days to keep
        """
        if not self.client:
            return
        
        try:
            cutoff_time = datetime.now(VIETNAM_TZ) - timedelta(days=days)
            
            self.client.delete(
                collection_name=self.config["collection_name"],
                points_selector=Filter(
                    must=[FieldCondition(
                        key="timestamp_unix",
                        range=Range(lt=int(cutoff_time.timestamp()))
                    )]
                )
            )
            
            print(f"✅ Cleaned up memories older than {days} days")
            
        except Exception as e:
            print(f"❌ Error cleaning up memories: {e}")
    
    def health_check(self) -> bool:
        """Check if Qdrant service is healthy"""
        try:
            if not self.client:
                return False
            
            # Try to get collection info
            self.client.get_collection(self.config["collection_name"])
            return True
            
        except Exception as e:
            print(f"❌ Qdrant health check failed: {e}")
            return False

