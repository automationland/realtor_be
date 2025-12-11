from langchain_core.tools import tool
from typing import Dict, Any, List, Optional
from services.qdrant_service import get_qdrant_service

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
        filters = {}
        if price_max:
            filters['gia_ban'] = {'lte': price_max}  # Less than or equal
        if area_min:
            filters['dien_tich'] = {'gte': area_min} # Greater than or equal
        if bedrooms:
            filters['so_phong_ngu'] = bedrooms
        if district:
            filters['khu_vuc'] = district

        qdrant = get_qdrant_service()
        
        # Search using Qdrant (embedding + filters)
        results = qdrant.search(
            query_text=query,
            filters=filters,
            limit=5
        )

        if not results:
            return "Không tìm thấy căn hộ nào phù hợp với yêu cầu của bạn."

        response_lines = ["Tìm thấy các căn hộ sau:"]
        for item in results:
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
