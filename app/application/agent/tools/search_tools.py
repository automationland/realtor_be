from langchain_core.tools import tool
from typing import Dict, Any, List, Optional
from qdrant_client import models

from app.infrastructure.vector.property_catalog import get_qdrant_service, qdrant_service # Use the global instance from updated file
from app.infrastructure.embeddings.property_catalog import get_embedding_service, embedding_service

@tool
def search_listings(
    query: str,
    price_max: Optional[int] = None,
    area_min: Optional[int] = None,
    bedrooms: Optional[int] = None,
    district: Optional[str] = None
) -> str:
    """
    Tìm kiếm căn hộ/bất động sản dựa trên các tiêu chí.
    Luôn sử dụng tool này khi người dùng yêu cầu tìm nhà, tìm căn hộ.

    Args:
        query: Câu truy vấn chi tiết của người dùng (VD: "2 phòng ngủ quận 7 giá rẻ").
        price_max: Giá tối đa (VND). VD: 3 tỷ -> 3000000000.
        area_min: Diện tích tối thiểu (m2).
        bedrooms: Số phòng ngủ mong muốn.
        district: Quận/Khu vực (VD: "Quận 7", "Thủ Đức").

    Returns:
        Danh sách các căn hộ phù hợp kèm thông tin tóm tắt.
    """
    try:
        # 1. Build Filter using Qdrant models
        must_filters = []

        if bedrooms is not None:
            must_filters.append(
                models.FieldCondition(
                    key="so_phong_ngu",
                    match=models.MatchValue(value=bedrooms)
                )
            )

        if district:
            must_filters.append(
                models.FieldCondition(
                    key="khu_vuc",
                    match=models.MatchValue(value=district)
                )
            )

        if price_max is not None:
             must_filters.append(
                models.FieldCondition(
                    key="gia_ban",
                    range=models.Range(lte=float(price_max))
                )
            )
            
        if area_min is not None:
             must_filters.append(
                models.FieldCondition(
                    key="dien_tich",
                    range=models.Range(gte=float(area_min))
                )
            )

        query_filter = models.Filter(must=must_filters) if must_filters else None

        # 2. Search using vector (semantic search) + filters
        # Encode query text
        # Use global embedding_service or get_instance
        # The new qdrant_service file imports embedding_service directly.
        
        vector = embedding_service.encode([query])[0].tolist()

        # Search
        results = qdrant_service.query_points(
            collection_name=qdrant_service.collection_name,
            query=vector,
            query_filter=query_filter,
            limit=5
        )

        if not results.points:
            return "Không tìm thấy căn hộ nào phù hợp với yêu cầu của bạn."

        response_lines = ["Tìm thấy các căn hộ sau:"]
        for point in results.points:
            item = point.payload
            
            # Format price properly
            price = item.get('gia_ban', 0)
            price_str = f"{price / 1_000_000_000:.2f} tỷ" if price >= 1_000_000_000 else f"{price / 1_000_000:.0f} triệu"
            
            # Format area
            area = item.get('dien_tich', 0)
            
            # Extract basic info
            code = item.get('ma_can', 'N/A')
            project = item.get('du_an', 'N/A')
            rooms = item.get('so_phong_ngu', '?')
            location = item.get('khu_vuc', 'N/A')
            
            line = f"- [{code}] {project} - {rooms}PN - {area}m2 - {price_str} ({location})"
            if item.get('view'):
                 line += f" - View: {item['view']}"
            response_lines.append(line)

        return "\n".join(response_lines)

    except Exception as e:
        return f"Lỗi khi tìm kiếm: {str(e)}"
