from langchain_core.tools import tool
from typing import Optional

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
        from app.services.apartment_service import apartment_service
        
        # Search using PostgreSQL
        results = apartment_service.search_apartments(
            khu_vuc=district,
            so_phong_ngu=bedrooms,
            gia_ban_max=price_max,
            dien_tich_min=area_min,
            limit=5
        )

        if not results:
            return "Không tìm thấy căn hộ nào phù hợp với yêu cầu của bạn."

        response_lines = ["Tìm thấy các căn hộ sau:"]
        for apartment in results:
            # Format price properly
            price = apartment.gia_ban
            if price:
                price_str = f"{price / 1_000_000_000:.2f} tỷ" if price >= 1_000_000_000 else f"{price / 1_000_000:.0f} triệu"
            else:
                price_str = "Chưa có giá"
            
            # Format area
            area = apartment.dien_tich or 0
            
            # Extract basic info
            code = apartment.ma_can or 'N/A'
            project = apartment.du_an or 'N/A'
            rooms = apartment.so_phong_ngu or '?'
            location = apartment.khu_vuc or 'N/A'
            
            line = f"- [{code}] {project} - {rooms}PN - {area}m2 - {price_str} ({location})"
            if apartment.view:
                line += f" - View: {apartment.view}"
            response_lines.append(line)

        return "\n".join(response_lines)

    except Exception as e:
        return f"Lỗi khi tìm kiếm: {str(e)}"
