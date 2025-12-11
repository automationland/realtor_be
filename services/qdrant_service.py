import logging
import os
from dotenv import load_dotenv
load_dotenv()   
from typing import List, Dict, Any, Optional, Union
from qdrant_client import QdrantClient, models
from qdrant_client.http.models import Distance, VectorParams, PointStruct


# Configure logger
logger = logging.getLogger("qdrant_service")
logger.setLevel(logging.INFO)

class QdrantService:
    """
    Service for interacting with Qdrant Vector Database.
    Handles collection management, point upsertion, and searching.
    """

    def __init__(self, url: Optional[str] = None, api_key: Optional[str] = None):
        """
        Initialize Qdrant service configuration.
        Note: Client is initialized lazily on first use.
        
        Args:
            url: Qdrant URL (default: from env QDRANT_URL or http://localhost:6333)
            api_key: API key for Qdrant Cloud (default: from env QDRANT_API_KEY)
        """
        self.url = url or os.getenv("QDRANT_URL", "http://localhost:6333")
        self.api_key = api_key or os.getenv("QDRANT_API_KEY")
        self.collection_name = os.getenv("QDRANT_COLLECTION", "real_estate_ai")
        self._client = None

    @property
    def client(self) -> QdrantClient:
        """Lazy load Qdrant client."""
        if self._client is None:
            self._initialize_client()
        return self._client

    def _initialize_client(self):
        """Initialize Qdrant client connection."""
        try:
            # Increase timeout for large uploads (default is 5 seconds)
            self._client = QdrantClient(
                url=self.url, 
                api_key=self.api_key,
                timeout=60  # 60 seconds timeout
            )
            logger.info(f"✓ Connected to Qdrant at {self.url}")
        except Exception as e:
            logger.error(f"Failed to connect to Qdrant: {e}")
            raise e

    def create_collection_if_not_exists(self, collection_name: str, vector_size: int = 768, distance: Distance = Distance.COSINE):
        """
        Create a collection if it doesn't exist.
        
        Args:
            collection_name: Name of the collection
            vector_size: Dimension of the vectors (default: 768 for mpnet-base)
            distance: Distance metric (default: Cosine)
        """
        try:
            collections = self.client.get_collections()
            exists = any(c.name == collection_name for c in collections.collections)
            
            if not exists:
                self.client.create_collection(
                    collection_name=collection_name,
                    vectors_config=VectorParams(size=vector_size, distance=distance)
                )
                logger.info(f"Created collection '{collection_name}' with vector size {vector_size}")
            else:
                # Validate existing collection vector size
                collection_info = self.client.get_collection(collection_name)
                if collection_info.config.params.vectors.size != vector_size:
                    logger.warning(
                        f"Collection '{collection_name}' exists but has vector size "
                        f"{collection_info.config.params.vectors.size}, expected {vector_size}. "
                        "This might cause upsert errors."
                    )
                logger.info(f"Collection '{collection_name}' already exists")
        except Exception as e:
            logger.error(f"Error creating collection {collection_name}: {e}")
            raise e

    def upsert_points(self, collection_name: str, points: List[PointStruct], wait: bool = False):
        """
        Upsert points (vectors + payload) into the collection.
        
        Args:
            collection_name: Target collection
            points: List of PointStruct objects
            wait: Whether to wait for the operation to complete (default: False for performance)
        """
        try:
            operation_info = self.client.upsert(
                collection_name=collection_name,
                wait=wait,
                points=points
            )
            status = operation_info.status if hasattr(operation_info, 'status') else 'unknown'
            logger.info(f"Upserted {len(points)} points to '{collection_name}'. Status: {status}")
            return operation_info
        except Exception as e:
            logger.error(f"Error upserting points to {collection_name}: {e}")
            raise e

    def create_payload_index(self, collection_name: str, field_name: str, field_schema: Optional[models.PayloadSchemaType] = None):
        """
        Create an index for a payload field to optimize filtering.
        Checks if index already exists to avoid errors.
        """
        try:
            # Check if index exists (this is a bit tricky with Qdrant API, usually just try/except is fine, 
            # but we can check collection info)
            collection_info = self.client.get_collection(collection_name)
            if field_name in collection_info.payload_schema:
                logger.info(f"Index for field '{field_name}' already exists in '{collection_name}'")
                return

            self.client.create_payload_index(
                collection_name=collection_name,
                field_name=field_name,
                field_schema=field_schema
            )
            logger.info(f"Created index for field '{field_name}' in '{collection_name}'")
        except Exception as e:
            # Log warning instead of error for index creation issues as it's often non-critical
            logger.warning(f"Could not create index for {field_name} in {collection_name}: {e}")

    def add_missing_indexes(self, collection_name: str):
        """
        Add missing indexes to existing collection.
        Useful for upgrading existing collections.
        """
        logger.info(f"Adding missing indexes to collection '{collection_name}'")

        # Define all required indexes
        required_indexes = [
            ('ma_can', models.PayloadSchemaType.KEYWORD),  # Index for exact match apartment code
            ('toa', models.PayloadSchemaType.KEYWORD),
            ('tang', models.PayloadSchemaType.INTEGER),
            ('so_phong_ngu', models.PayloadSchemaType.INTEGER),
            ('nhu_cau', models.PayloadSchemaType.KEYWORD),
            ('du_an', models.PayloadSchemaType.KEYWORD),
            ('khu_vuc', models.PayloadSchemaType.KEYWORD),  # Index for location/district
            ('gia_ban', models.PayloadSchemaType.INTEGER),
            ('dien_tich', models.PayloadSchemaType.FLOAT),
            ('text_representation', models.PayloadSchemaType.TEXT),
        ]

        for field_name, field_type in required_indexes:
            try:
                self.create_payload_index(collection_name, field_name, field_type)
            except Exception as e:
                logger.warning(f"Failed to add index for {field_name}: {e}")

        logger.info(f"Finished adding indexes to '{collection_name}'")

    def _enrich_record_with_location(self, record: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Enrich record with derived location information.
        PRESERVES existing khu_vuc if already present in record.

        Args:
            record: Individual apartment record
            data: Full data dict with metadata

        Returns:
            Enriched record with khu_vuc field
        """
        enriched = record.copy()

        # IMPORTANT: Preserve existing khu_vuc if already set
        if enriched.get('khu_vuc'):
            logger.debug(f"Preserving existing khu_vuc: {enriched['khu_vuc']}")
            return enriched

        # Try to derive khu_vuc from filename
        filename = data.get('source_file', '').lower()

        # Location mapping based on filename patterns
        location_mappings = {
            'sky89': 'Quận 7',
            'q7riverside': 'Quận 7',
            'riverpanorama': 'Quận 7',
            'q7': 'Quận 7',
            'q.7': 'Quận 7',
            'quận 7': 'Quận 7',
            'q9': 'Quận 9',
            'vinq9': 'Quận 9',
            'thủ đức': 'Thủ Đức',
            'thu duc': 'Thủ Đức',
            'td': 'Thủ Đức',
            'bình thạnh': 'Bình Thạnh',
            'binh thanh': 'Bình Thạnh',
            'bt': 'Bình Thạnh',
            'gò vấp': 'Gò Vấp',
            'go vap': 'Gò Vấp',
            'gv': 'Gò Vấp',
            'tân bình': 'Tân Bình',
            'tan binh': 'Tân Bình',
            'tb': 'Tân Bình',
            'tân phú': 'Tân Phú',
            'tan phu': 'Tân Phú',
            'tp': 'Tân Phú',
            'phú nhuận': 'Phú Nhuận',
            'phu nhuan': 'Phú Nhuận',
            'pn': 'Phú Nhuận',
        }

        # Extract location from filename
        for pattern, location in location_mappings.items():
            if pattern in filename:
                enriched['khu_vuc'] = location
                logger.debug(f"Derived khu_vuc '{location}' from filename: {filename}")
                return enriched

        # If no location found in filename, try to extract from project name
        du_an = str(record.get('du_an', '')).lower()
        for pattern, location in location_mappings.items():
            if pattern in du_an:
                enriched['khu_vuc'] = location
                logger.debug(f"Derived khu_vuc '{location}' from du_an: {du_an}")
                return enriched

        return enriched

    def upload_from_json(self, json_path: str, collection_name: Optional[str] = None, embedding_model: Optional[Any] = None, batch_size: int = 100):
        """
        Upload apartment data from JSON file to Qdrant.
        Uses batch encoding for performance.
        
        Args:
            json_path: Path to JSON file (output from data_service.py)
            collection_name: Target collection name (default: from env QDRANT_COLLECTION)
            embedding_model: Optional embedding model (if None, uses default from EmbeddingService)
            batch_size: Number of records to process in one batch (default: 100)
        
        Returns:
            Dict with upload statistics
        """
        import json
        from pathlib import Path
        import uuid
        try:
            import ijson
            HAS_IJSON = True
        except ImportError:
            HAS_IJSON = False
            logger.warning("ijson not found, falling back to standard json load")
        
        try:
            # Load JSON data first
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            if 'data' not in data or not isinstance(data['data'], list):
                raise ValueError("Invalid JSON structure: missing 'data' array")

            records = data['data']
            total_records = len(records)
            logger.info(f"Loaded {total_records} records from {json_path}")

            # Get collection name from env if not provided
            target_collection = collection_name or self.collection_name

            # Initialize embedding service if not provided
            if embedding_model is None:
                from .embedding_service import get_embedding_service
                embedding_model = get_embedding_service()
                logger.info(f"Using default embedding model: {embedding_model.model_name}")

            # Get vector dimension from embedding model
            vector_size = embedding_model.vector_dimension
            
            # Create collection if not exists
            self.create_collection_if_not_exists(target_collection, vector_size=vector_size)

            # Create indexes for important fields
            important_fields = [
                ('ma_can', models.PayloadSchemaType.KEYWORD),  # Index for exact match apartment code
                ('toa', models.PayloadSchemaType.KEYWORD),
                ('tang', models.PayloadSchemaType.INTEGER),
                ('so_phong_ngu', models.PayloadSchemaType.INTEGER),
                ('nhu_cau', models.PayloadSchemaType.KEYWORD),
                ('du_an', models.PayloadSchemaType.KEYWORD),
                ('khu_vuc', models.PayloadSchemaType.KEYWORD),  # Index for location/district
                ('gia_ban', models.PayloadSchemaType.INTEGER),  # For range filter
                ('dien_tich', models.PayloadSchemaType.FLOAT),  # For range filter
                ('text_representation', models.PayloadSchemaType.TEXT),  # For text search
            ]
            
            for field_name, field_type in important_fields:
                self.create_payload_index(target_collection, field_name, field_type)
            
            # Process records
            total_uploaded = 0
            current_batch_records = []
            total_records = 0
            
            def generate_text_representation(record):
                # Generate text representation for embedding
                text_parts = []
                
                # Add apartment code and location
                if record.get('ma_can'):
                    text_parts.append(f"Ma can: {record['ma_can']}")
                if record.get('toa'):
                    text_parts.append(f"Toa: {record['toa']}")
                if record.get('tang'):
                    text_parts.append(f"Tang: {record['tang']}")

                # Add room info
                if record.get('so_phong_ngu'):
                    text_parts.append(f"{record['so_phong_ngu']} phong ngu")
                if record.get('so_phong_wc'):
                    text_parts.append(f"{record['so_phong_wc']} phong WC")

                # Add area
                if record.get('dien_tich'):
                    text_parts.append(f"Dien tich: {record['dien_tich']} m2")

                # Add price
                if record.get('gia_ban'):
                    price = record['gia_ban']
                    if isinstance(price, dict):
                        if price.get('min') and price.get('max'):
                            text_parts.append(f"Gia: {price['min']//1000000}-{price['max']//1000000} trieu")
                        elif price.get('max'):
                            text_parts.append(f"Gia: duoi {price['max']//1000000} trieu")
                    elif isinstance(price, (int, float)):
                        text_parts.append(f"Gia: {price//1000000} trieu")

                # Add direction and view
                if record.get('huong'):
                    text_parts.append(f"Huong: {record['huong']}")
                if record.get('view'):
                    text_parts.append(f"View: {record['view']}")

                # Add furniture status
                if record.get('noi_that'):
                    text_parts.append(f"Noi that: {record['noi_that']}")

                # Add demand status
                if record.get('nhu_cau'):
                    text_parts.append(f"Nhu cau: {record['nhu_cau']}")
                
                return ". ".join(text_parts)

            def process_batch(records_batch):
                nonlocal total_uploaded
                if not records_batch:
                    return

                # 1. Prepare texts for batch encoding
                texts_to_encode = []
                for record in records_batch:
                    text_rep = generate_text_representation(record)
                    record['text_representation'] = text_rep # Store in record for payload
                    texts_to_encode.append(text_rep)

                # 2. Batch encode
                try:
                    vectors = embedding_model.encode_batch(texts_to_encode, batch_size=len(texts_to_encode), show_progress=False)
                except Exception as e:
                    logger.error(f"Error encoding batch: {e}")
                    return

                # 3. Create PointStructs
                points = []
                for i, record in enumerate(records_batch):
                    point_id = str(uuid.uuid4())

                    # Enrich record with derived fields
                    enriched_record = self._enrich_record_with_location(record, data)

                    # Sanitize payload (remove None values or very large fields if needed)
                    # For now, we keep it simple but ensure no complex objects that can't be serialized
                    payload = {k: v for k, v in enriched_record.items() if v is not None}

                    point = PointStruct(
                        id=point_id,
                        vector=vectors[i].tolist(), # Convert numpy to list for Qdrant
                        payload=payload
                    )
                    points.append(point)

                # 4. Upsert batch
                self.upsert_points(target_collection, points, wait=False)
                total_uploaded += len(points)
                logger.info(f"Uploaded {total_uploaded} points...")

            # Process all records in batches
            for record in records:
                current_batch_records.append(record)
                if len(current_batch_records) >= batch_size:
                    process_batch(current_batch_records)
                    current_batch_records = []

            # Process remaining records
            if current_batch_records:
                process_batch(current_batch_records)
            
            return {
                'success': True,
                'total_records': total_records,
                'uploaded': total_uploaded,
                'collection': collection_name,
                'source_file': json_path
            }
            
        except Exception as e:
            logger.error(f"Error uploading from JSON: {e}", exc_info=True)
            return {
                'success': False,
                'error': str(e)
            }


    def search(
        self,
        query_text: Optional[str] = None,
        query_vector: Optional[List[float]] = None,
        limit: int = 5,
        score_threshold: float = 0.5,
        filters: Optional[Dict[str, Any]] = None,
        collection_name: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar points in Qdrant.
        
        Args:
            query_text: Text query (will be embedded using EmbeddingService if vector not provided)
            query_vector: Optional pre-computed vector
            limit: Max results
            score_threshold: Min similarity score
            filters: Metadata filters (dict of field->value or complex filter)
            collection_name: Target collection
            
        Returns:
            List of matches with payload and score
        """
        try:
            target_collection = collection_name or self.collection_name
            
            # Prepare vector
            vector = query_vector
            if vector is None and query_text:
                from services.embedding_service import get_embedding_service
                emb_service = get_embedding_service()
                vector = emb_service.encode(query_text).flatten().tolist()
                
            if vector is None:
                raise ValueError("Must provide either query_text or query_vector")

            # Prepare filters
            query_filter = None
            if filters:
                # Convert simple dict to Qdrant Filter
                # Note: This is a simplified filter builder. 
                # For complex logic, pass a proper models.Filter object in `filters` if supported,
                # or here we presume simple key-value matching or ranges
                conditions = []
                for key, value in filters.items():
                    if isinstance(value, dict) and ('gt' in value or 'lt' in value or 'gte' in value or 'lte' in value):
                        # Range filter
                        conditions.append(models.FieldCondition(
                            key=key,
                            range=models.Range(**value)
                        ))
                    elif isinstance(value, list):
                        # Match any (OR)
                        conditions.append(models.FieldCondition(
                            key=key,
                            match=models.MatchAny(any=value)
                        ))
                    else:
                        # Exact match
                        conditions.append(models.FieldCondition(
                            key=key,
                            match=models.MatchValue(value=value)
                        ))
                
                if conditions:
                    query_filter = models.Filter(must=conditions)

            # Execute search
            results = self.client.search(
                collection_name=target_collection,
                query_vector=vector,
                query_filter=query_filter,
                limit=limit,
                score_threshold=score_threshold,
                with_payload=True
            )
            
            # Format results
            matches = []
            for hit in results:
                match = hit.payload
                match['score'] = hit.score
                match['id'] = hit.id
                matches.append(match)
                
            return matches

        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []

    def get_point(self, point_id: Union[str, int], collection_name: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Get a specific point by ID.
        """
        try:
            target_collection = collection_name or self.collection_name
            results = self.client.retrieve(
                collection_name=target_collection,
                ids=[point_id],
                with_payload=True
            )
            
            if results:
                point = results[0]
                data = point.payload
                data['id'] = point.id
                return data
            return None
            
        except Exception as e:
            logger.error(f"Get point failed: {e}")
            return None

    def scroll(self, limit: int = 10, offset: Optional[Union[str, int]] = None, collection_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Scroll through points (listing).
        """
        try:
            target_collection = collection_name or self.collection_name
            results, next_offset = self.client.scroll(
                collection_name=target_collection,
                limit=limit,
                offset=offset,
                with_payload=True
            )
            
            items = []
            for point in results:
                data = point.payload
                data['id'] = point.id
                items.append(data)
                
            return items
        except Exception as e:
            logger.error(f"Scroll failed: {e}")
            return []


# Singleton instance
_qdrant_service_instance = None

def get_qdrant_service(url: Optional[str] = None, api_key: Optional[str] = None) -> QdrantService:
    """
    Get or create singleton QdrantService instance.
    
    Args:
        url: Qdrant URL
        api_key: Qdrant API Key
        
    Returns:
        QdrantService instance
    """
    global _qdrant_service_instance
    
    if _qdrant_service_instance is None:
        _qdrant_service_instance = QdrantService(url=url, api_key=api_key)
    
    return _qdrant_service_instance
