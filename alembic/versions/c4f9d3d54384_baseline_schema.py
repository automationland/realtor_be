"""baseline_schema

Revision ID: c4f9d3d54384
Revises: 
Create Date: 2026-01-20 17:39:35.444418

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c4f9d3d54384'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Create users table
    op.create_table('users',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('username', sa.String(), nullable=False),
        sa.Column('email', sa.String(), nullable=True),
        sa.Column('full_name', sa.String(), nullable=True),
        sa.Column('hashed_password', sa.String(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)
    op.create_index(op.f('ix_users_id'), 'users', ['id'], unique=False)
    op.create_index(op.f('ix_users_username'), 'users', ['username'], unique=True)

    # Create apartments table
    op.create_table('apartments',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('ma_can', sa.String(length=100), nullable=False, comment='Mã căn hộ (unique)'),
        sa.Column('toa', sa.String(length=50), nullable=True, comment='Tòa nhà'),
        sa.Column('tang', sa.Integer(), nullable=True, comment='Tầng'),
        sa.Column('can', sa.String(length=20), nullable=True, comment='Số căn'),
        sa.Column('khu_vuc', sa.String(length=100), nullable=True, comment='Khu vực/Quận'),
        sa.Column('du_an', sa.String(length=200), nullable=True, comment='Tên dự án'),
        sa.Column('so_phong_ngu', sa.Integer(), nullable=True, comment='Số phòng ngủ'),
        sa.Column('so_phong_wc', sa.Integer(), nullable=True, comment='Số phòng WC'),
        sa.Column('dien_tich', sa.Float(), nullable=True, comment='Diện tích (m2)'),
        sa.Column('dien_tich_tim_tuong', sa.Float(), nullable=True, comment='Diện tích tim tường (m2)'),
        sa.Column('huong', sa.String(length=50), nullable=True, comment='Hướng'),
        sa.Column('view', sa.String(length=200), nullable=True, comment='View'),
        sa.Column('gia_ban', sa.BigInteger(), nullable=True, comment='Giá bán (VND)'),
        sa.Column('gia_thue', sa.BigInteger(), nullable=True, comment='Giá thuê (VND)'),
        sa.Column('gia_net', sa.BigInteger(), nullable=True, comment='Giá net (VND)'),
        sa.Column('gia_bao_khach', sa.BigInteger(), nullable=True, comment='Giá báo khách (VND)'),
        sa.Column('tinh_trang', sa.String(length=100), nullable=True, comment='Tình trạng'),
        sa.Column('nhu_cau', sa.String(length=100), nullable=True, comment='Nhu cầu (Bán/Thuê)'),
        sa.Column('noi_that', sa.String(length=200), nullable=True, comment='Nội thất'),
        sa.Column('khach_hang', sa.String(length=200), nullable=True, comment='Tên khách hàng'),
        sa.Column('dien_thoai', sa.String(length=100), nullable=True, comment='Điện thoại'),
        sa.Column('email', sa.String(length=200), nullable=True, comment='Email'),
        sa.Column('ghi_chu', sa.Text(), nullable=True, comment='Ghi chú'),
        sa.Column('ngay_update', sa.String(length=50), nullable=True, comment='Ngày cập nhật'),
        sa.Column('original_data', sa.dialects.postgresql.JSONB(astext_type=sa.Text()), nullable=True, comment='Dữ liệu JSON gốc'),
        sa.Column('batch_id', sa.String(length=100), nullable=True, comment='Batch ID từ file upload'),
        sa.Column('source_file', sa.String(length=500), nullable=True, comment='File nguồn'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_apartments_batch_id'), 'apartments', ['batch_id'], unique=False)
    op.create_index(op.f('ix_apartments_dien_tich'), 'apartments', ['dien_tich'], unique=False)
    op.create_index(op.f('ix_apartments_du_an'), 'apartments', ['du_an'], unique=False)
    op.create_index(op.f('ix_apartments_gia_ban'), 'apartments', ['gia_ban'], unique=False)
    op.create_index(op.f('ix_apartments_id'), 'apartments', ['id'], unique=False)
    op.create_index(op.f('ix_apartments_khu_vuc'), 'apartments', ['khu_vuc'], unique=False)
    op.create_index(op.f('ix_apartments_ma_can'), 'apartments', ['ma_can'], unique=True)
    op.create_index(op.f('ix_apartments_nhu_cau'), 'apartments', ['nhu_cau'], unique=False)
    op.create_index(op.f('ix_apartments_so_phong_ngu'), 'apartments', ['so_phong_ngu'], unique=False)
    op.create_index('idx_location_price', 'apartments', ['khu_vuc', 'gia_ban'], unique=False)
    op.create_index('idx_project_status', 'apartments', ['du_an', 'nhu_cau'], unique=False)
    op.create_index('idx_rooms_area', 'apartments', ['so_phong_ngu', 'dien_tich'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('apartments')
    op.drop_table('users')
