"""Qdrant FAQ vector collection operations."""

from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from app.infrastructure.config import get_settings


class QdrantFaqIndex:
    def __init__(self, dimension: int):
        settings = get_settings()
        self.collection = settings.qdrant_faq_collection
        self.client = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key or None)
        self.dimension = dimension

    @staticmethod
    def point_id(code: str) -> str:
        return str(uuid5(NAMESPACE_URL, f'realtor-faq:{code}'))

    def ensure_collection(self) -> None:
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=models.VectorParams(size=self.dimension, distance=models.Distance.COSINE),
            )
        details = self.client.get_collection(self.collection)
        vectors = details.config.params.vectors
        if isinstance(vectors, dict):
            raise ValueError(f'Collection {self.collection} uses named vectors; expected one unnamed FAQ vector.')
        if vectors.size != self.dimension or vectors.distance != models.Distance.COSINE:
            raise ValueError(
                f'Collection {self.collection} has dimension/distance {vectors.size}/{vectors.distance}; '
                f'configured embedder requires {self.dimension}/COSINE. Collection was not modified.'
            )
        for field in ('project_code', 'domain', 'verify_status'):
            self.client.create_payload_index(
                collection_name=self.collection,
                field_name=field,
                field_schema=models.PayloadSchemaType.KEYWORD,
                wait=True,
            )
        self.client.create_payload_index(
            collection_name=self.collection,
            field_name='is_public',
            field_schema=models.PayloadSchemaType.BOOL,
            wait=True,
        )

    def upsert(self, rows: list[dict], vectors: list[list[float]]) -> None:
        points = [
            models.PointStruct(
                id=row['point_id'],
                vector=vector,
                payload=row['payload'],
            )
            for row, vector in zip(rows, vectors, strict=True)
        ]
        self.client.upsert(collection_name=self.collection, points=points, wait=True)

    def search(self, vector: list[float], project_code: str, limit: int = 8):
        """Search one project only; PostgreSQL remains the authority for publication state."""
        query_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key='domain', match=models.MatchValue(value='housing')
                ),
                models.FieldCondition(
                    key='project_code', match=models.MatchValue(value=project_code)
                ),
            ]
        )
        return self.client.query_points(
            collection_name=self.collection,
            query=vector,
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
        ).points
