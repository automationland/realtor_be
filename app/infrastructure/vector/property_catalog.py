"""
Qdrant Service - Handle vector database operations
Refactored to use query_points and Project Settings
"""
import logging
import os
import uuid
import json
from typing import List, Dict, Any, Optional, Union
from qdrant_client import QdrantClient, models
from qdrant_client.http.models import Distance, VectorParams, PointStruct

# Fix imports to match project structure
from app.infrastructure.config import get_settings
from app.infrastructure.logging import get_logger
from app.infrastructure.embeddings.property_catalog import embedding_service

# Initialize Logger
logger = get_logger("qdrant_service")

class QdrantService:
    """
    Service for interacting with Qdrant Vector Database.
    Handles collection management, point upsertion, and searching.
    """

    def __init__(self):
        """Initialize Qdrant client"""
        settings = get_settings()
        self.url = settings.qdrant_url
        self.api_key = settings.qdrant_api_key or None
        self.collection_name = settings.property_qdrant_collection

        try:
            # Increase timeout for large uploads
            self.client = QdrantClient(
                url=self.url,
                api_key=self.api_key,
                timeout=60
            )
            logger.info(f"Connected to Qdrant at {self.url}")
        except Exception as e:
            logger.error(f"Failed to connect to Qdrant: {e}")
            raise e

    def create_collection_if_not_exists(self, collection_name: str, vector_size: int = 768, distance: Distance = Distance.COSINE):
        """Create a collection if it doesn't exist"""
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
                logger.info(f"Collection '{collection_name}' already exists")
        except Exception as e:
            logger.error(f"Error creating collection {collection_name}: {e}")
            raise e

    def upsert_points(self, collection_name: str, points: List[PointStruct]):
        """Upsert points (vectors + payload) into the collection"""
        try:
            operation_info = self.client.upsert(
                collection_name=collection_name,
                wait=True,
                points=points
            )
            logger.info(f"Upserted {len(points)} points to '{collection_name}'. Status: {operation_info.status}")
            return operation_info
        except Exception as e:
            logger.error(f"Error upserting points to {collection_name}: {e}")
            raise e

    def query_points(self, collection_name: str, query: List[float], limit: int = 10, query_filter: Optional[models.Filter] = None, with_payload: bool = True) -> models.QueryResponse:
        """
        Search using query_points API (more flexible)
        """
        try:
            results = self.client.query_points(
                collection_name=collection_name,
                query=query,
                query_filter=query_filter,
                limit=limit,
                with_payload=with_payload,
                # using="default"
            )
            return results
        except Exception as e:
            logger.error(f"Error querying points in {collection_name}: {e}")
            raise e

    def create_payload_index(self, collection_name: str, field_name: str, field_schema: Optional[models.PayloadSchemaType] = None):
        """Create an index for a payload field"""
        try:
            self.client.create_payload_index(
                collection_name=collection_name,
                field_name=field_name,
                field_schema=field_schema
            )
            logger.info(f"Created index for field '{field_name}' in '{collection_name}'")
        except Exception as e:
            logger.error(f"Error creating index for {field_name} in {collection_name}: {e}")
            raise e

    def count(self, collection_name: str) -> int:
        """Return the point count, treating a not-yet-created collection as empty."""
        collections = self.client.get_collections()
        if not any(collection.name == collection_name for collection in collections.collections):
            return 0
        return self.client.count(collection_name=collection_name, exact=True).count

    def _enrich_record_with_location(self, record: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Enrich record with derived location information.
        PRESERVES existing khu_vuc if already present in record.
        """
        enriched = record.copy()

        # IMPORTANT: Preserve existing khu_vuc if already set
        if enriched.get('khu_vuc'):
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

    def upload_from_json(self, json_path: str, collection_name: Optional[str] = None):
        """
        Upload apartment data from JSON file to Qdrant.
        """
        try:
            # Load JSON data
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            if 'data' not in data or not isinstance(data['data'], list):
                raise ValueError("Invalid JSON structure: missing 'data' array")

            records = data['data']
            logger.info(f"Loaded {len(records)} records from {json_path}")

            # Use configured collection if not provided
            target_collection = collection_name or self.collection_name

            # Get vector dimension from embedding service
            vector_size = embedding_service.vector_dimension

            # Create collection if not exists
            self.create_collection_if_not_exists(target_collection, vector_size=vector_size)

            # Create indexes for important fields
            important_fields = [
                ('toa', models.PayloadSchemaType.KEYWORD),
                ('tang', models.PayloadSchemaType.INTEGER),
                ('so_phong_ngu', models.PayloadSchemaType.INTEGER),
                ('nhu_cau', models.PayloadSchemaType.KEYWORD),
                ('du_an', models.PayloadSchemaType.KEYWORD),
                ('gia_ban', models.PayloadSchemaType.INTEGER), # For range filter
                ('dien_tich', models.PayloadSchemaType.FLOAT), # For range filter
                ('khu_vuc', models.PayloadSchemaType.KEYWORD), # Indexed for location
            ]

            for field_name, field_type in important_fields:
                try:
                    self.create_payload_index(target_collection, field_name, field_type)
                except Exception as e:
                    logger.warning(f"Could not create index for {field_name}: {e}")

            # Prepare points for upload
            points = []
            for idx, raw_record in enumerate(records):
                # Enrich record
                record = self._enrich_record_with_location(raw_record, data)

                # Generate text representation for embedding
                text_parts = []

                if record.get('ma_can'): text_parts.append(f"Mã căn: {record['ma_can']}")
                if record.get('toa'): text_parts.append(f"Tòa: {record['toa']}")
                if record.get('tang'): text_parts.append(f"Tầng: {record['tang']}")
                if record.get('so_phong_ngu'): text_parts.append(f"{record['so_phong_ngu']} phòng ngủ")
                if record.get('so_phong_wc'): text_parts.append(f"{record['so_phong_wc']} phòng WC")
                if record.get('dien_tich'): text_parts.append(f"Diện tích: {record['dien_tich']} m²")

                if record.get('gia_ban'):
                    price = record['gia_ban']
                    if isinstance(price, dict):
                        if price.get('min') and price.get('max'):
                            text_parts.append(f"Giá: {price['min']//1000000}-{price['max']//1000000} triệu")
                        elif price.get('max'):
                            text_parts.append(f"Giá: dưới {price['max']//1000000} triệu")
                    elif isinstance(price, (int, float)):
                        text_parts.append(f"Giá: {price//1000000} triệu")

                if record.get('huong'): text_parts.append(f"Hướng: {record['huong']}")
                if record.get('view'): text_parts.append(f"View: {record['view']}")
                if record.get('noi_that'): text_parts.append(f"Nội thất: {record['noi_that']}")
                if record.get('nhu_cau'): text_parts.append(f"Nhu cầu: {record['nhu_cau']}")

                text_representation = ". ".join(text_parts)

                # Generate embedding
                vector = embedding_service.encode([text_representation])[0].tolist()

                # Create point
                point_id = str(uuid.uuid4())
                point = PointStruct(
                    id=point_id,
                    vector=vector,
                    payload={
                        **record,
                        'text_representation': text_representation,
                        'source_file': data.get('source_file'),
                        'batch_id': data.get('batch_id')
                    }
                )
                points.append(point)

            # Upload in batches
            batch_size = 50
            total_uploaded = 0

            for i in range(0, len(points), batch_size):
                batch = points[i:i+batch_size]
                self.upsert_points(target_collection, batch)
                total_uploaded += len(batch)
                logger.info(f"Uploaded batch {i//batch_size + 1}: {total_uploaded}/{len(points)} points")

            return {
                'success': True,
                'total_records': len(records),
                'uploaded': total_uploaded,
                'collection': target_collection,
                'source_file': data.get('source_file')
            }

        except Exception as e:
            logger.error(f"Error uploading from JSON: {e}", exc_info=True)
            return {
                'success': False,
                'error': str(e)
            }

# Singleton Global instance
# Use this in other modules
qdrant_service = QdrantService()

def get_qdrant_service():
    return qdrant_service
