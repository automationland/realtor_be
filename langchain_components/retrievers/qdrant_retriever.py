"""
Qdrant Retriever for LangChain
==============================
Integrates with existing QdrantService using query_points API.
Supports async operations via run_in_threadpool.

Features:
- Async-compatible retriever
- Filter building from slot filters
- Uses query_points (not search) per Qdrant best practices
"""

import os
from typing import List, Dict, Any, Optional
from functools import lru_cache

from langchain_core.retrievers import BaseRetriever
from langchain_core.documents import Document
from langchain_core.callbacks import CallbackManagerForRetrieverRun
from pydantic import Field, PrivateAttr
from starlette.concurrency import run_in_threadpool

from qdrant_client import models

from utils.logger import get_logger

logger = get_logger(__name__)


class QdrantApartmentRetriever(BaseRetriever):
    """
    Custom retriever for apartment listings from Qdrant.
    
    Uses query_points API for flexible search with filters.
    Async-safe via run_in_threadpool for sync Qdrant client calls.
    
    Usage:
        retriever = get_apartment_retriever()
        docs = await retriever.aretrieve("2PN Q7 dưới 3 tỷ", filters={"so_phong_ngu": 2})
    """
    
    collection_name: str = Field(
        default_factory=lambda: os.getenv("QDRANT_COLLECTION", "real_estate_listings")
    )
    top_k: int = Field(default=5, description="Number of results to return")
    score_threshold: float = Field(default=0.3, description="Minimum similarity score")
    
    # Private attributes (not serialized)
    _qdrant_service: Any = PrivateAttr(default=None)
    _embedding_service: Any = PrivateAttr(default=None)
    
    def __init__(self, **data):
        super().__init__(**data)
        self._initialize_services()
    
    def _initialize_services(self):
        """Lazy initialize services."""
        if self._qdrant_service is None:
            from services.qdrant_service import get_qdrant_service
            self._qdrant_service = get_qdrant_service()
            logger.debug(f"Initialized QdrantService for collection: {self.collection_name}")
        
        if self._embedding_service is None:
            from services.embedding_service import get_embedding_service
            self._embedding_service = get_embedding_service()
            logger.debug(f"Initialized EmbeddingService: {self._embedding_service.model_name}")
    
    def _build_qdrant_filter(self, filters: Dict[str, Any]) -> Optional[models.Filter]:
        """
        Build Qdrant filter from slot filters.

        Supports:
        - Exact match (so_phong_ngu, toa)
        - Text match (du_an, khu_vuc)
        - Range filters (gia_ban, dien_tich)
        """
        """
        Build Qdrant filter from slot filters.
        
        Supports:
        - Exact match (so_phong_ngu, toa)
        - Text match (du_an, khu_vuc)
        - Range filters (gia_ban, dien_tich)
        """
        if not filters:
            return None
        
        conditions = []
        
        # Exact match filters
        if filters.get("so_phong_ngu"):
            conditions.append(
                models.FieldCondition(
                    key="so_phong_ngu",
                    match=models.MatchValue(value=int(filters["so_phong_ngu"]))
                )
            )
        
        if filters.get("toa"):
            conditions.append(
                models.FieldCondition(
                    key="toa",
                    match=models.MatchValue(value=filters["toa"])
                )
            )
        
        if filters.get("tang"):
            conditions.append(
                models.FieldCondition(
                    key="tang",
                    match=models.MatchValue(value=int(filters["tang"]))
                )
            )
        
        # Text match filters (partial match)
        if filters.get("du_an"):
            conditions.append(
                models.FieldCondition(
                    key="du_an",
                    match=models.MatchText(text=filters["du_an"])
                )
            )
        
        if filters.get("khu_vuc"):
            # Filter by khu_vuc field directly (more efficient than text search)
            conditions.append(
                models.FieldCondition(
                    key="khu_vuc",
                    match=models.MatchValue(value=filters["khu_vuc"])
                )
            )
        
        if filters.get("ma_can"):
            conditions.append(
                models.FieldCondition(
                    key="ma_can",
                    match=models.MatchValue(value=filters["ma_can"])
                )
            )
        
        # Range filters - Price
        if filters.get("gia_ban_max") or filters.get("gia_ban_min"):
            range_filter = {}
            if filters.get("gia_ban_max"):
                range_filter["lte"] = float(filters["gia_ban_max"])
            if filters.get("gia_ban_min"):
                range_filter["gte"] = float(filters["gia_ban_min"])
            
            if range_filter:
                conditions.append(
                    models.FieldCondition(
                        key="gia_ban",
                        range=models.Range(**range_filter)
                    )
                )
        
        # Range filters - Area
        if filters.get("dien_tich_max") or filters.get("dien_tich_min"):
            range_filter = {}
            if filters.get("dien_tich_max"):
                range_filter["lte"] = float(filters["dien_tich_max"])
            if filters.get("dien_tich_min"):
                range_filter["gte"] = float(filters["dien_tich_min"])
            
            if range_filter:
                conditions.append(
                    models.FieldCondition(
                        key="dien_tich",
                        range=models.Range(**range_filter)
                    )
                )
        
        # Direction filter
        if filters.get("huong"):
            huong_list = filters["huong"]
            if isinstance(huong_list, str):
                huong_list = [huong_list]
            
            if huong_list:
                conditions.append(
                    models.FieldCondition(
                        key="huong",
                        match=models.MatchAny(any=huong_list)
                    )
                )
        
        if conditions:
            qdrant_filter = models.Filter(must=conditions)
            # Debug: Log the filter structure
            logger.debug(f"Qdrant filter built: {qdrant_filter}")
            # Log JSON representation for debugging
            self._log_filter_as_json(qdrant_filter, filters)
            return qdrant_filter

        return None

    def _log_filter_as_json(self, qdrant_filter: models.Filter, original_filters: Dict[str, Any]):
        """Log filter as JSON for debugging purposes."""
        try:
            # Convert to dict representation
            filter_dict = {"must": []}

            for condition in qdrant_filter.must:
                cond_dict = {}

                if hasattr(condition, 'match') and condition.match:
                    # Handle MatchValue, MatchText, MatchAny
                    if hasattr(condition.match, 'value'):
                        cond_dict = {"match": {condition.key: condition.match.value}}
                    elif hasattr(condition.match, 'text'):
                        cond_dict = {"match": {condition.key: condition.match.text}}
                    elif hasattr(condition.match, 'any'):
                        cond_dict = {"match": {condition.key: {"any": condition.match.any}}}

                elif hasattr(condition, 'range') and condition.range:
                    # Handle Range
                    range_dict = {}
                    if hasattr(condition.range, 'gte') and condition.range.gte is not None:
                        range_dict["gte"] = condition.range.gte
                    if hasattr(condition.range, 'lte') and condition.range.lte is not None:
                        range_dict["lte"] = condition.range.lte
                    if range_dict:
                        cond_dict = {"range": {condition.key: range_dict}}

                if cond_dict:
                    filter_dict["must"].append(cond_dict)

            logger.debug(f"Filter as JSON: {filter_dict}")
            logger.debug(f"Original filters: {original_filters}")

        except Exception as e:
            logger.warning(f"Could not log filter as JSON: {e}")

    def convert_filter_to_json(self, filters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert slot filters to Qdrant JSON filter format.

        Example:
            Input: {"so_phong_ngu": 2, "gia_ban_max": 3000000000, "huong": ["Đông"]}

            Output: {
                "must": [
                    {"match": {"so_phong_ngu": 2}},
                    {"range": {"gia_ban": {"lte": 3000000000}}},
                    {"match": {"huong": {"any": ["Đông"]}}}
                ]
            }

        Args:
            filters: Slot filters from STM

        Returns:
            Qdrant JSON filter format
        """
        qdrant_filter = self._build_qdrant_filter(filters)
        if not qdrant_filter:
            return {"must": []}

        try:
            filter_dict = {"must": []}

            for condition in qdrant_filter.must:
                cond_dict = {}

                if hasattr(condition, 'match') and condition.match:
                    # Handle different match types
                    if hasattr(condition.match, 'value'):
                        cond_dict = {"match": {condition.key: condition.match.value}}
                    elif hasattr(condition.match, 'text'):
                        cond_dict = {"match": {condition.key: condition.match.text}}
                    elif hasattr(condition.match, 'any'):
                        cond_dict = {"match": {condition.key: {"any": condition.match.any}}}

                elif hasattr(condition, 'range') and condition.range:
                    # Handle Range
                    range_dict = {}
                    if hasattr(condition.range, 'gte') and condition.range.gte is not None:
                        range_dict["gte"] = condition.range.gte
                    if hasattr(condition.range, 'lte') and condition.range.lte is not None:
                        range_dict["lte"] = condition.range.lte
                    if range_dict:
                        cond_dict = {"range": {condition.key: range_dict}}

                if cond_dict:
                    filter_dict["must"].append(cond_dict)

            return filter_dict

        except Exception as e:
            logger.error(f"Error converting filter to JSON: {e}")
            return {"must": []}
    
    def _format_apartment_content(self, payload: Dict) -> str:
        """Format apartment payload into readable content for LLM."""
        parts = []
        
        if payload.get("ma_can"):
            parts.append(f"Mã căn: {payload['ma_can']}")
        if payload.get("toa"):
            parts.append(f"Tòa: {payload['toa']}")
        if payload.get("tang"):
            parts.append(f"Tầng: {payload['tang']}")
        if payload.get("so_phong_ngu"):
            parts.append(f"Số phòng ngủ: {payload['so_phong_ngu']}")
        if payload.get("so_phong_wc"):
            parts.append(f"Số phòng WC: {payload['so_phong_wc']}")
        if payload.get("dien_tich"):
            parts.append(f"Diện tích: {payload['dien_tich']} m²")
        
        # Format price
        if payload.get("gia_ban"):
            price = payload["gia_ban"]
            if isinstance(price, (int, float)) and price > 0:
                if price >= 1_000_000_000:
                    parts.append(f"Giá: {price/1_000_000_000:.2f} tỷ VNĐ")
                else:
                    parts.append(f"Giá: {price/1_000_000:,.0f} triệu VNĐ")
        
        if payload.get("huong"):
            parts.append(f"Hướng: {payload['huong']}")
        if payload.get("view"):
            parts.append(f"View: {payload['view']}")
        if payload.get("noi_that"):
            parts.append(f"Nội thất: {payload['noi_that']}")
        if payload.get("nhu_cau"):
            parts.append(f"Tình trạng: {payload['nhu_cau']}")
        if payload.get("du_an"):
            parts.append(f"Dự án: {payload['du_an']}")
        
        return " | ".join(parts) if parts else "Không có thông tin"
    
    def _search_sync(
        self, 
        query: str, 
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Document]:
        """
        Synchronous search using query_points.
        Called via run_in_threadpool for async safety.
        """
        self._initialize_services()
        
        try:
            # Generate query embedding
            query_vector = self._embedding_service.encode(query)
            
            # Handle numpy array
            if hasattr(query_vector, 'tolist'):
                query_vector = query_vector.tolist()
            
            # Handle batch dimension
            if isinstance(query_vector, list) and len(query_vector) > 0:
                if isinstance(query_vector[0], list):
                    query_vector = query_vector[0]
            
            # Build filter
            qdrant_filter = self._build_qdrant_filter(filters or {})
            
            logger.debug(f"Searching with filter: {qdrant_filter}")
            
            # Use query_points API
            results = self._qdrant_service.client.query_points(
                collection_name=self.collection_name,
                query=query_vector,
                query_filter=qdrant_filter,
                limit=self.top_k,
                with_payload=True,
            )
            
            # Convert to Documents
            documents = []
            
            # Handle QueryResponse structure
            points = results.points if hasattr(results, 'points') else results
            
            for point in points:
                payload = point.payload or {}
                score = point.score if hasattr(point, 'score') else 0.0
                
                # Skip low score results
                if score < self.score_threshold:
                    continue
                
                # Build content string
                content = self._format_apartment_content(payload)
                
                doc = Document(
                    page_content=content,
                    metadata={
                        **payload,
                        "score": score,
                        "point_id": str(point.id) if hasattr(point, 'id') else None
                    }
                )
                documents.append(doc)
            
            logger.info(f"Found {len(documents)} apartments matching query")
            return documents
            
        except Exception as e:
            logger.error(f"Error searching apartments: {e}", exc_info=True)
            return []
    
    def _get_relevant_documents(
        self, 
        query: str, 
        *, 
        run_manager: CallbackManagerForRetrieverRun,
    ) -> List[Document]:
        """
        Sync method required by BaseRetriever.
        Use aretrieve() for async operations.
        """
        return self._search_sync(query, filters=None)
    
    async def _aget_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun,
    ) -> List[Document]:
        """
        Async retrieval - delegates to sync via threadpool.
        """
        return await run_in_threadpool(self._search_sync, query, None)
    
    async def aretrieve(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Document]:
        """
        Async retrieve with custom filters.
        
        Args:
            query: Search query text
            filters: Optional slot filters
        
        Returns:
            List of Document objects with apartment data
        
        Example:
            docs = await retriever.aretrieve(
                "căn 2 phòng ngủ",
                filters={"so_phong_ngu": 2, "gia_ban_max": 3000000000}
            )
        """
        return await run_in_threadpool(self._search_sync, query, filters)
    
    def retrieve_sync(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Document]:
        """
        Synchronous retrieve with custom filters.
        Use for non-async contexts.
        """
        return self._search_sync(query, filters)
    
    async def get_by_ma_can(self, ma_can: str) -> Optional[Document]:
        """
        Get specific apartment by ma_can.
        
        Args:
            ma_can: Apartment code
        
        Returns:
            Document or None if not found
        """
        docs = await self.aretrieve(
            f"mã căn {ma_can}",
            filters={"ma_can": ma_can}
        )
        return docs[0] if docs else None


# ============================================================================
# SINGLETON
# ============================================================================

_retriever_instance: Optional[QdrantApartmentRetriever] = None


def get_apartment_retriever(
    top_k: int = 5,
    score_threshold: float = 0.3
) -> QdrantApartmentRetriever:
    """
    Get singleton apartment retriever instance.
    
    Args:
        top_k: Number of results to return
        score_threshold: Minimum similarity score
    
    Returns:
        QdrantApartmentRetriever instance
    """
    global _retriever_instance
    
    if _retriever_instance is None:
        _retriever_instance = QdrantApartmentRetriever(
            top_k=top_k,
            score_threshold=score_threshold
        )
        logger.info(f"Initialized QdrantApartmentRetriever (top_k={top_k})")
    
    return _retriever_instance


def reset_retriever():
    """Reset retriever instance (for testing)."""
    global _retriever_instance
    _retriever_instance = None

