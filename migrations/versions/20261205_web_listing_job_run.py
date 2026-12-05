"""web listing and job run

Revision ID: 20261205_web_listing
Revises: 796304b89131
Create Date: 2026-12-05 12:00:00
"""
import geoalchemy2
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '20261205_web_listing'
down_revision = '796304b89131'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'web_listing',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('url', sa.Text(), nullable=False),
        sa.Column('domain', sa.Text(), nullable=False),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('snippet', sa.Text(), nullable=True),
        sa.Column('image_urls', postgresql.ARRAY(sa.Text()), server_default='{}', nullable=False),
        sa.Column('kind', sa.Text(), server_default='page', nullable=False),
        sa.Column('project_id', sa.BigInteger(), nullable=True),
        sa.Column('price_vnd', sa.BigInteger(), nullable=True),
        sa.Column('price_text', sa.Text(), nullable=True),
        sa.Column('area_m2', sa.Numeric(10, 2), nullable=True),
        sa.Column('bedrooms', sa.SmallInteger(), nullable=True),
        sa.Column('category', sa.Text(), nullable=True),
        sa.Column('unit_types', postgresql.ARRAY(sa.Text()), server_default='{}', nullable=False),
        sa.Column('directions', postgresql.ARRAY(sa.Text()), server_default='{}', nullable=False),
        sa.Column('address', sa.Text(), nullable=True),
        sa.Column(
            'location',
            geoalchemy2.types.Geometry(geometry_type='POINT', srid=4326, spatial_index=False),
            nullable=True,
        ),
        sa.Column('location_source', sa.Text(), nullable=True),
        sa.Column('provider', sa.Text(), nullable=False),
        sa.Column('query', sa.Text(), nullable=True),
        sa.Column('status', sa.Text(), server_default='unverified', nullable=False),
        sa.Column('first_seen_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('fetched_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['project_id'], ['project.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('url'),
    )
    op.create_index('ix_web_listing_domain', 'web_listing', ['domain'])
    op.create_index('ix_web_listing_project_id', 'web_listing', ['project_id'])
    op.create_index('ix_web_listing_filter', 'web_listing', ['kind', 'status', 'price_vnd'])
    op.create_index('ix_web_listing_geo', 'web_listing', ['location'], postgresql_using='gist')
    op.create_table(
        'job_run',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('trigger', sa.Text(), nullable=False),
        sa.Column('status', sa.Text(), server_default='running', nullable=False),
        sa.Column('stats', postgresql.JSONB(), server_default='{}', nullable=False),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_job_run_name_started', 'job_run', ['name', 'started_at'])


def downgrade() -> None:
    op.drop_index('ix_job_run_name_started', table_name='job_run')
    op.drop_table('job_run')
    op.drop_index('ix_web_listing_geo', table_name='web_listing')
    op.drop_index('ix_web_listing_filter', table_name='web_listing')
    op.drop_index('ix_web_listing_project_id', table_name='web_listing')
    op.drop_index('ix_web_listing_domain', table_name='web_listing')
    op.drop_table('web_listing')
