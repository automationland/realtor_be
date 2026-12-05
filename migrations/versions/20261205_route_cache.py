"""route cache

Revision ID: 20261205_route_cache
Revises: 20261205_poi
Create Date: 2026-12-05 16:00:00
"""

import geoalchemy2
import sqlalchemy as sa
from alembic import op

revision = '20261205_route_cache'
down_revision = '20261205_poi'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'route_cache',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('mode', sa.Text(), nullable=False),
        sa.Column('from_key', sa.Text(), nullable=False),
        sa.Column('to_key', sa.Text(), nullable=False),
        sa.Column('distance_m', sa.Integer(), nullable=False),
        sa.Column('duration_s', sa.Integer(), nullable=False),
        sa.Column('provider', sa.Text(), nullable=False),
        sa.Column(
            'path',
            geoalchemy2.types.Geometry(geometry_type='LINESTRING', srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column('fetched_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('mode', 'from_key', 'to_key', name='uq_route_cache_key'),
    )


def downgrade() -> None:
    op.drop_table('route_cache')
