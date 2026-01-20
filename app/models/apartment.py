"""
Apartment Model - SQLAlchemy model for apartment data
"""
from sqlalchemy import Column, Integer, String, Float, BigInteger, Text, Index
from sqlalchemy.dialects.postgresql import JSONB
from app.core.database import Base


class Apartment(Base):
    """Apartment model for storing real estate listings"""
    __tablename__ = "apartments"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    
    # Basic info
    ma_can = Column(String(100), unique=True, index=True, nullable=False, comment="Mã căn hộ (unique)")
    toa = Column(String(50), index=True, comment="Tòa nhà")
    tang = Column(Integer, comment="Tầng")
    can = Column(String(20), comment="Số căn")
    
    # Location
    khu_vuc = Column(String(100), index=True, comment="Khu vực/Quận")
    du_an = Column(String(200), index=True, comment="Tên dự án")
    
    # Room info
    so_phong_ngu = Column(Integer, index=True, comment="Số phòng ngủ")
    so_phong_wc = Column(Integer, comment="Số phòng WC")
    
    # Area
    dien_tich = Column(Float, index=True, comment="Diện tích (m2)")
    dien_tich_tim_tuong = Column(Float, comment="Diện tích tim tường (m2)")
    
    # Direction & View
    huong = Column(String(50), comment="Hướng")
    view = Column(String(200), comment="View")
    
    # Price (stored in VND)
    gia_ban = Column(BigInteger, index=True, comment="Giá bán (VND)")
    gia_thue = Column(BigInteger, comment="Giá thuê (VND)")
    gia_net = Column(BigInteger, comment="Giá net (VND)")
    gia_bao_khach = Column(BigInteger, comment="Giá báo khách (VND)")
    
    # Status & Furniture
    tinh_trang = Column(String(100), comment="Tình trạng")
    nhu_cau = Column(String(100), index=True, comment="Nhu cầu (Bán/Thuê)")
    noi_that = Column(String(200), comment="Nội thất")
    
    # Contact info
    khach_hang = Column(String(200), comment="Tên khách hàng")
    dien_thoai = Column(String(100), comment="Điện thoại")
    email = Column(String(200), comment="Email")
    
    # Additional info
    ghi_chu = Column(Text, comment="Ghi chú")
    ngay_update = Column(String(50), comment="Ngày cập nhật")
    
    # Metadata - store original JSON for safety
    original_data = Column(JSONB, comment="Dữ liệu JSON gốc")
    batch_id = Column(String(100), index=True, comment="Batch ID từ file upload")
    source_file = Column(String(500), comment="File nguồn")

    # Indexes for common queries
    __table_args__ = (
        Index('idx_location_price', 'khu_vuc', 'gia_ban'),
        Index('idx_rooms_area', 'so_phong_ngu', 'dien_tich'),
        Index('idx_project_status', 'du_an', 'nhu_cau'),
    )

    def __repr__(self):
        return f"<Apartment {self.ma_can} - {self.khu_vuc} - {self.so_phong_ngu}PN>"
