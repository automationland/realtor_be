"""web listing parcel

Revision ID: 20261214_web_listing_parcel
Revises: 20261205_route_cache
Create Date: 2026-12-14 12:00:00
"""

import geoalchemy2
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '20261214_web_listing_parcel'
down_revision = '20261205_route_cache'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'web_listing_parcel',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('web_listing_id', sa.BigInteger(), nullable=False),
        sa.Column('method', sa.Text(), nullable=False),
        sa.Column('sheet_no', sa.Text(), nullable=True),
        sa.Column('parcel_no', sa.Text(), nullable=True),
        sa.Column('area_m2', sa.Numeric(10, 2), nullable=True),
        sa.Column(
            'geom',
            geoalchemy2.types.Geometry(geometry_type='POLYGON', srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column('source_image', sa.Text(), nullable=True),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('meta', postgresql.JSONB(astext_type=sa.Text()), server_default='{}', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("method in ('surveyed', 'estimated')", name='ck_web_listing_parcel_method'),
        sa.ForeignKeyConstraint(['web_listing_id'], ['web_listing.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('web_listing_id'),
    )
    op.create_index('ix_web_listing_parcel_geo', 'web_listing_parcel', ['geom'], postgresql_using='gist')


def downgrade() -> None:
    op.drop_index('ix_web_listing_parcel_geo', table_name='web_listing_parcel')
    op.drop_table('web_listing_parcel')
