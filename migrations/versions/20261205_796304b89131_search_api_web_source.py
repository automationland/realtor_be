"""search api web source

Revision ID: 796304b89131
Revises: 20261127_upload_jobs
Create Date: 2026-12-05 04:38:00.923349
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '796304b89131'
down_revision = '20261127_upload_jobs'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('search_log',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('query', sa.Text(), nullable=False),
    sa.Column('parsed', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('parser', sa.Text(), server_default='rule', nullable=False),
    sa.Column('channel', sa.Text(), nullable=True),
    sa.Column('unit_hits', sa.Integer(), nullable=False),
    sa.Column('project_hits', sa.Integer(), nullable=False),
    sa.Column('web_hits', sa.Integer(), server_default='0', nullable=False),
    sa.Column('web_status', sa.Text(), nullable=True),
    sa.Column('took_ms', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('web_source',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('query_norm', sa.Text(), nullable=False),
    sa.Column('project_id', sa.BigInteger(), nullable=True),
    sa.Column('provider', sa.Text(), nullable=False),
    sa.Column('rank', sa.SmallInteger(), server_default='0', nullable=False),
    sa.Column('url', sa.Text(), nullable=False),
    sa.Column('domain', sa.Text(), nullable=True),
    sa.Column('title', sa.Text(), nullable=True),
    sa.Column('snippet', sa.Text(), nullable=True),
    sa.Column('kind', sa.Text(), server_default='other', nullable=False),
    sa.Column('facts', postgresql.JSONB(astext_type=sa.Text()), server_default='{}', nullable=False),
    sa.Column('status', sa.Text(), server_default='suggested', nullable=False),
    sa.Column('fetched_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('reviewed_by', sa.Text(), nullable=True),
    sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['project_id'], ['project.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('query_norm', 'url')
    )
    op.create_index(op.f('ix_web_source_project_id'), 'web_source', ['project_id'], unique=False)
    op.create_index('ix_web_source_query', 'web_source', ['query_norm', 'fetched_at'], unique=False)
    op.create_index(op.f('ix_web_source_status'), 'web_source', ['status'], unique=False)
    op.add_column('project', sa.Column('location_source', sa.Text(), nullable=True))
    op.add_column('project', sa.Column('website', sa.Text(), nullable=True))
    op.add_column('project', sa.Column('map_url', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('project', 'map_url')
    op.drop_column('project', 'website')
    op.drop_column('project', 'location_source')
    op.drop_index(op.f('ix_web_source_status'), table_name='web_source')
    op.drop_index('ix_web_source_query', table_name='web_source')
    op.drop_index(op.f('ix_web_source_project_id'), table_name='web_source')
    op.drop_table('web_source')
    op.drop_table('search_log')
