"""poi and poi scan

Revision ID: 20261205_poi
Revises: 20261205_web_listing
Create Date: 2026-12-05 14:00:00
"""
import geoalchemy2
import sqlalchemy as sa
from alembic import op

revision = '20261205_poi'
down_revision = '20261205_web_listing'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'poi',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('source_ref', sa.Text(), nullable=False),
        sa.Column('category', sa.Text(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('address', sa.Text(), nullable=True),
        sa.Column(
            'location',
            geoalchemy2.types.Geometry(geometry_type='POINT', srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column('source', sa.Text(), server_default='osm', nullable=False),
        sa.Column('fetched_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('source_ref'),
    )
    op.create_index('ix_poi_category', 'poi', ['category'])
    op.create_index('ix_poi_geo', 'poi', ['location'], postgresql_using='gist')
    op.execute('CREATE INDEX ix_poi_geog ON poi USING gist ((location::geography))')
    op.create_table(
        'poi_scan',
        sa.Column('project_id', sa.BigInteger(), nullable=False),
        sa.Column('radius_m', sa.Integer(), nullable=False),
        sa.Column('found', sa.Integer(), server_default='0', nullable=False),
        sa.Column('status', sa.Text(), nullable=False),
        sa.Column('scanned_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['project_id'], ['project.id']),
        sa.PrimaryKeyConstraint('project_id'),
    )


def downgrade() -> None:
    op.drop_table('poi_scan')
    op.execute('DROP INDEX IF EXISTS ix_poi_geog')
    op.drop_index('ix_poi_geo', table_name='poi')
    op.drop_index('ix_poi_category', table_name='poi')
    op.drop_table('poi')
