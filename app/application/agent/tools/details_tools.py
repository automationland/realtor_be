from langchain_core.tools import tool
from typing import Dict, Any, List, Optional
from qdrant_client import models

from app.infrastructure.vector.property_catalog import qdrant_service
from app.infrastructure.embeddings.property_catalog import embedding_service

@tool
def get_listing_details(listing_id: str) -> str:
    """
    Lấy thông tin chi tiết của một căn hộ dựa trên ID (Mã căn).
    Dùng khi người dùng muốn xem kỹ hơn về một căn nào đó.

    Args:
        listing_id: Mã căn hộ (VD: "Q7-1234", "B3.12.17").

    Returns:
        Thông tin chi tiết đầy đủ của căn hộ.
    """
    try:
        # Search exact match using scroll
        must_filters = [
            models.FieldCondition(
                key="ma_can",
                match=models.MatchValue(value=listing_id)
            )
        ]
        
        results, _ = qdrant_service.client.scroll(
            collection_name=qdrant_service.collection_name,
            scroll_filter=models.Filter(must=must_filters),
            limit=1
        )

        if not results:
            return f"Không tìm thấy thông tin căn hộ có mã: {listing_id}"

        item = results[0].payload
        
        # Format detailed response
        lines = [f"=== CHI TIẾT CĂN HỘ {item.get('ma_can')} ==="]
        lines.append(f"Dự án: {item.get('du_an')}")
        lines.append(f"Vị trí: {item.get('khu_vuc')}")
        lines.append(f"Thiết kê: {item.get('so_phong_ngu')}PN - {item.get('so_phong_wc', '?')}WC")
        lines.append(f"Diện tích: {item.get('dien_tich')} m2")
        
        price = item.get('gia_ban', 0)
        lines.append(f"Giá bán: {price:,.0f} VND" if price else "Giá bán: Liên hệ")
        
        if item.get('huong'): lines.append(f"Hướng: {item['huong']}")
        if item.get('view'): lines.append(f"View: {item['view']}")
        if item.get('noi_that'): lines.append(f"Nội thất: {item['noi_that']}")
        if item.get('tien_ich'): lines.append(f"Tiện ích: {item['tien_ich']}")
        if item.get('text_representation'): 
             # Show a snippet of description if available
             desc = item['text_representation']
             lines.append(f"Mô tả: {desc[:200]}..." if len(desc) > 200 else f"Mô tả: {desc}")
        
        return "\n".join(lines)

    except Exception as e:
        return f"Lỗi khi lấy chi tiết: {str(e)}"

@tool
def suggest_similar_listings(listing_id: str) -> str:
    """
    Gợi ý các căn hộ tương tự với căn hộ đang xem.

    Args:
        listing_id: Mã căn hộ gốc.

    Returns:
        Danh sách 3 căn hộ tương tự nhất.
    """
    try:
        # 1. Get original item with VECTOR
        must_filters = [
            models.FieldCondition(
                key="ma_can",
                match=models.MatchValue(value=listing_id)
            )
        ]
        
        points, _ = qdrant_service.client.scroll(
            collection_name=qdrant_service.collection_name,
            scroll_filter=models.Filter(must=must_filters),
            limit=1,
            with_vectors=True
        )
        
        if not points:
            return "Không tìm thấy căn hộ gốc để gợi ý."
            
        source_point = points[0]
        # In Qdrant, point.vector can be list or dict depending on config.
        # Assuming simple internal vector here for now.
        source_vector = source_point.vector
        
        if source_vector is None:
             # Fallback if vector retrieval failed (rare if with_vectors=True)
             # Re-encode text if available
             text_rep = source_point.payload.get('text_representation')
             if text_rep:
                 source_vector = embedding_service.encode([text_rep])[0].tolist()
             else:
                 return "Không thể lấy vector của căn hộ gốc."

        # 2. Recommendation search using vector
        results = qdrant_service.query_points(
            collection_name=qdrant_service.collection_name,
            query=source_vector,
            limit=4 # Get 4, exclude self
        )
        
        response_lines = [f"Các căn hộ tương tự {listing_id}:"]
        count = 0
        for point in results.points:
            # Exclude self by ID or ma_can
            if point.id == source_point.id or point.payload.get('ma_can') == listing_id:
                continue
                
            item = point.payload
            price = item.get('gia_ban', 0)
            price_str = f"{price / 1_000_000_000:.2f} tỷ" if price >= 1_000_000_000 else f"{price / 1_000_000:.0f} triệu"
            
            line = f"- [{item.get('ma_can')}] {item.get('du_an')} - {item.get('so_phong_ngu')}PN - {price_str}"
            response_lines.append(line)
            count += 1
            if count >= 3: break
            
        if count == 0:
            return "Không tìm thấy căn hộ tương tự nào khác."
            
        return "\n".join(response_lines)

    except Exception as e:
        return f"Lỗi gợi ý: {str(e)}"

@tool
def compare_listings(listing_ids: List[str]) -> str:
    """
    So sánh 2 hoặc nhiều căn hộ.

    Args:
        listing_ids: Danh sách mã căn hộ cần so sánh (VD: ["Q7-01", "Q7-02"]).

    Returns:
        Bảng so sánh chi tiết.
    """
    if len(listing_ids) < 2:
        return "Cần ít nhất 2 căn hộ để so sánh."
        
    try:
        items = []
        
        # Get details for each item
        for lid in listing_ids:
            must_filters = [
                models.FieldCondition(
                    key="ma_can",
                    match=models.MatchValue(value=lid)
                )
            ]
            points, _ = qdrant_service.client.scroll(
                collection_name=qdrant_service.collection_name,
                scroll_filter=models.Filter(must=must_filters),
                limit=1
            )
            if points:
                items.append(points[0].payload)
        
        if not items:
            return "Không tìm thấy thông tin các căn hộ yêu cầu."

        # Build comparison text
        lines = ["=== SO SÁNH CĂN HỘ ==="]
        
        # Header
        header = f"{'Gía bán':<15} | " + " | ".join([f"{item.get('ma_can', 'N/A'):<10}" for item in items])
        lines.append(header)
        lines.append("-" * len(header))
        
        # Rows to compare
        fields = [
            ('Gía', 'gia_ban', lambda x: f"{x/1000000000:.2f} tỷ" if x else "N/A"),
            ('Diện tích', 'dien_tich', lambda x: f"{x} m2"),
            ('Phòng ngủ', 'so_phong_ngu', lambda x: f"{x} PN"),
            ('Tầng', 'tang', str),
            ('Hướng', 'huong', str),
            ('View', 'view', str)
        ]
        
        for label, key, formatter in fields:
            row_parts = [f"{label:<15}"]
            for item in items:
                val = item.get(key)
                formatted = formatter(val) if val is not None else "N/A"
                row_parts.append(f"{formatted:<10}")
            lines.append(" | ".join(row_parts))
            
        return "\n".join(lines)
    except Exception as e:
        return f"Lỗi so sánh: {str(e)}"
