from langchain_core.tools import tool
from typing import Optional

@tool
def book_appointment(listing_id: str, date: str, time: str, name: str, phone: str) -> str:
    """
    Đặt lịch xem căn hộ.
    
    Args:
        listing_id: Mã căn hộ muốn xem.
        date: Ngày muốn xem (DD/MM/YYYY).
        time: Giờ muốn xem (HH:MM).
        name: Tên khách hàng.
        phone: Số điện thoại liên hệ.

    Returns:
        Thông báo xác nhận đặt lịch.
    """
    # TODO: Implement database saving logic here
    # For now, we return a success confirmation
    return f"Đã nhận yêu cầu đặt lịch xem căn {listing_id} vào lúc {time} ngày {date}. Nhân viên sẽ liên hệ số {phone} của anh/chị {name} để xác nhận sớm nhất."
