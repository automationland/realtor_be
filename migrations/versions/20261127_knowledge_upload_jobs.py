"""Add document storage metadata and durable knowledge ingestion jobs.

Revision ID: 20261127_upload_jobs
Revises: 20261127_faq_ingest
Create Date: 2026-11-27
"""

from alembic import op
import sqlalchemy as sa

revision = '20261127_upload_jobs'
down_revision = '20261127_faq_ingest'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint('ck_knowledge_document_status', 'knowledge_document', type_='check')
    op.create_check_constraint(
        'ck_knowledge_document_status',
        'knowledge_document',
        "status IN ('queued', 'processing', 'pending_review', 'approved', 'rejected', 'failed', 'superseded')",
    )
    op.add_column('knowledge_document', sa.Column('storage_path', sa.Text(), nullable=True))
    op.add_column('knowledge_document', sa.Column('file_ext', sa.String(length=12), nullable=True))
    op.add_column('knowledge_document', sa.Column('content_type', sa.Text(), nullable=True))
    op.add_column('knowledge_document', sa.Column('parser_version', sa.Text(), nullable=True))
    op.add_column('knowledge_document', sa.Column('processing_error', sa.Text(), nullable=True))
    op.add_column('knowledge_document', sa.Column('processed_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        'knowledge_document',
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    op.create_table(
        'knowledge_ingest_job',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('document_id', sa.BigInteger(), nullable=False),
        sa.Column('status', sa.Text(), server_default='queued', nullable=False),
        sa.Column('attempts', sa.Integer(), server_default='0', nullable=False),
        sa.Column('available_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('lease_until', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_error', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'retry_wait', 'completed', 'dead_letter')",
            name='ck_knowledge_ingest_job_status',
        ),
        sa.ForeignKeyConstraint(['document_id'], ['knowledge_document.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('document_id', name='uq_knowledge_ingest_job_document'),
    )
    op.create_index('ix_knowledge_ingest_job_document_id', 'knowledge_ingest_job', ['document_id'])
    op.create_index('ix_knowledge_ingest_job_status', 'knowledge_ingest_job', ['status'])
    op.create_index('ix_knowledge_ingest_job_available_at', 'knowledge_ingest_job', ['available_at'])


def downgrade() -> None:
    op.drop_index('ix_knowledge_ingest_job_available_at', table_name='knowledge_ingest_job')
    op.drop_index('ix_knowledge_ingest_job_status', table_name='knowledge_ingest_job')
    op.drop_index('ix_knowledge_ingest_job_document_id', table_name='knowledge_ingest_job')
    op.drop_table('knowledge_ingest_job')
    for column in ('updated_at', 'processed_at', 'processing_error', 'parser_version', 'content_type', 'file_ext', 'storage_path'):
        op.drop_column('knowledge_document', column)
    op.drop_constraint('ck_knowledge_document_status', 'knowledge_document', type_='check')
    op.create_check_constraint(
        'ck_knowledge_document_status',
        'knowledge_document',
        "status IN ('pending_review', 'approved', 'rejected', 'superseded')",
    )
