"""
Formatters - Data formatting utilities

Handles formatting of various data types for display
"""

import pandas as pd
from typing import Dict, Any, List

def format_apartment_results(results: List[Dict], max_results: int = 5) -> str:
    """
    Format apartment search results for display
    
    Args:
        results: List of apartment data
        max_results: Maximum number to display
        
    Returns:
        Formatted string for display
    """
    if not results:
        return "❌ Không tìm thấy căn hộ nào phù hợp với yêu cầu của bạn."
    
    formatted = []
    for i, apt in enumerate(results[:max_results], 1):
        # Extract basic information
        ma_can = apt.get('ma_can', 'N/A')
        toa = apt.get('toa', 'N/A')
        tang = apt.get('tang', 'N/A')
        phong_ngu = apt.get('so_phong_ngu', 'N/A')
        huong = apt.get('huong', 'Không rõ')
        view = apt.get('view', 'Không rõ')
        dien_tich = apt.get('dien_tich', 'N/A')
        gia_ban = apt.get('gia_ban', 0)
        gia_net = apt.get('gia_net', 0)
        gia_thue = apt.get('gia_thue', 0)
        noi_that = apt.get('noi_that', 'Không rõ')
        nhu_cau = apt.get('nhu_cau', 'Không rõ')
        ghi_chu = apt.get('ghi_chu', '')
        
        # Format the result
        result = f"🏠 {i}. Căn {ma_can} (Tòa {toa}, Tầng {tang})\n"
        result += f"   • {phong_ngu} phòng ngủ – Hướng: {huong}, View: {view}\n"
        result += f"   • Diện tích: {dien_tich} m²\n"
        
        # Price information
        if gia_ban and gia_ban > 0:
            result += f"   • Giá bán: {gia_ban:,.0f} triệu VNĐ\n"
        if gia_net and gia_net > 0:
            result += f"   • Giá net: {gia_net:,.0f} triệu VNĐ\n"
        if gia_thue and gia_thue > 0:
            result += f"   • Giá thuê: {gia_thue:,.0f} triệu VNĐ/tháng\n"
        
        result += f"   • Nội thất: {noi_that}\n"
        result += f"   • Nhu cầu: {nhu_cau}"
        
        # Add note if available
        if ghi_chu and str(ghi_chu).strip():
            result += f"\n   • Ghi chú: {ghi_chu}"
        
        formatted.append(result)
    
    # Add summary
    summary = f"\n\n📊 Tìm thấy {len(results)} căn hộ phù hợp. "
    summary += f"Hiển thị {min(max_results, len(results))} căn đầu tiên."
    
    return "\n\n".join(formatted) + summary

def format_price(price: float) -> str:
    """
    Format price in Vietnamese style
    
    Args:
        price: Price in millions VND
        
    Returns:
        Formatted price string
    """
    if price >= 1000:
        return f"{price/1000:.1f} tỷ VNĐ"
    else:
        return f"{price:.0f} triệu VNĐ"

def format_area(area: float) -> str:
    """
    Format area
    
    Args:
        area: Area in m²
        
    Returns:
        Formatted area string
    """
    return f"{area:.1f} m²"

def format_appointment(appointment: Dict) -> str:
    """
    Format appointment information
    
    Args:
        appointment: Appointment data
        
    Returns:
        Formatted appointment string
    """
    datetime_str = appointment.get('datetime', '').strftime("%d/%m/%Y %H:%M")
    apt_type = appointment.get('appointment_type', 'Không rõ')
    status = appointment.get('status', 'scheduled')
    
    result = f"📅 Lịch hẹn: {datetime_str}\n"
    result += f"   • Loại: {apt_type}\n"
    result += f"   • Trạng thái: {status}\n"
    
    if appointment.get('listing_id'):
        result += f"   • Căn hộ: {appointment.get('listing_id')}\n"
    
    if appointment.get('notes'):
        result += f"   • Ghi chú: {appointment.get('notes')}\n"
    
    return result

def format_error_message(error: Exception) -> str:
    """
    Format error message for user display
    
    Args:
        error: Exception object
        
    Returns:
        User-friendly error message
    """
    # Map technical errors to user-friendly messages
    error_messages = {
        "ConnectionError": "Không thể kết nối đến hệ thống. Vui lòng thử lại sau.",
        "TimeoutError": "Yêu cầu quá thời gian chờ. Vui lòng thử lại.",
        "ValidationError": "Dữ liệu không hợp lệ. Vui lòng kiểm tra lại.",
    }
    
    error_type = type(error).__name__
    return error_messages.get(error_type, "Đã xảy ra lỗi. Vui lòng thử lại sau.")

def format_search_summary(filters: Dict, results_count: int) -> str:
    """
    Format search summary
    
    Args:
        filters: Applied filters
        results_count: Number of results
        
    Returns:
        Formatted summary string
    """
    summary = f"🔍 Tìm thấy {results_count} kết quả"
    
    filter_parts = []
    if filters.get('so_phong_ngu'):
        filter_parts.append(f"{filters['so_phong_ngu']} phòng ngủ")
    if filters.get('gia_ban'):
        if 'min' in filters['gia_ban'] and 'max' in filters['gia_ban']:
            filter_parts.append(f"giá {filters['gia_ban']['min']}-{filters['gia_ban']['max']} triệu")
        elif 'min' in filters['gia_ban']:
            filter_parts.append(f"giá từ {filters['gia_ban']['min']} triệu")
        elif 'max' in filters['gia_ban']:
            filter_parts.append(f"giá dưới {filters['gia_ban']['max']} triệu")
    if filters.get('huong'):
        filter_parts.append(f"hướng {', '.join(filters['huong'])}")
    
    if filter_parts:
        summary += f" với: {', '.join(filter_parts)}"
    
    return summary

