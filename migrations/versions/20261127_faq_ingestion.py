"""Add source provenance and vector-ingestion state for housing FAQs.

Revision ID: 20261127_faq_ingest
Revises: e84ec1297518
Create Date: 2026-11-27
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '20261127_faq_ingest'
down_revision = 'e84ec1297518'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'knowledge_document',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('project_id', sa.BigInteger(), nullable=False),
        sa.Column('source_filename', sa.Text(), nullable=False),
        sa.Column('source_sha256', sa.String(length=64), nullable=False),
        sa.Column('source_version', sa.Text(), server_default='unversioned', nullable=False),
        sa.Column('status', sa.Text(), server_default='pending_review', nullable=False),
        sa.Column('expected_faq_count', sa.Integer(), nullable=True),
        sa.Column('extracted_faq_count', sa.Integer(), nullable=False),
        sa.Column('review_notes', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending_review', 'approved', 'rejected', 'superseded')",
            name='ck_knowledge_document_status',
        ),
        sa.ForeignKeyConstraint(['project_id'], ['project.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('project_id', 'source_sha256', name='uq_knowledge_document_project_hash'),
    )
    op.create_index('ix_knowledge_document_project_id', 'knowledge_document', ['project_id'])
    op.create_index('ix_knowledge_document_status', 'knowledge_document', ['status'])

    op.add_column('faq', sa.Column('domain', sa.Text(), server_default='housing', nullable=False))
    op.add_column('faq', sa.Column('document_id', sa.BigInteger(), nullable=True))
    op.add_column('faq', sa.Column('section_no', sa.SmallInteger(), nullable=True))
    op.add_column('faq', sa.Column('question_no', sa.SmallInteger(), nullable=True))
    op.add_column('faq', sa.Column('raw_question', sa.Text(), nullable=True))
    op.add_column('faq', sa.Column('raw_answer', sa.Text(), nullable=True))
    op.add_column('faq', sa.Column('source_locator', postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column('faq', sa.Column('content_sha256', sa.String(length=64), nullable=True))
    op.add_column('faq', sa.Column('qdrant_point_id', sa.String(length=36), nullable=True))
    op.add_column('faq', sa.Column('embedding_model', sa.Text(), nullable=True))
    op.add_column('faq', sa.Column('embedding_revision', sa.Text(), nullable=True))
    op.add_column('faq', sa.Column('embedding_status', sa.Text(), server_default='pending', nullable=False))
    op.add_column('faq', sa.Column('embedding_error', sa.Text(), nullable=True))
    op.add_column('faq', sa.Column('embedded_at', sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key(
        'fk_faq_document_id_knowledge_document',
        'faq',
        'knowledge_document',
        ['document_id'],
        ['id'],
        ondelete='RESTRICT',
    )
    op.create_check_constraint(
        'ck_faq_embedding_status',
        'faq',
        "embedding_status IN ('pending', 'indexed', 'failed')",
    )
    op.create_index('ix_faq_document_id', 'faq', ['document_id'])
    op.create_index('ix_faq_content_sha256', 'faq', ['content_sha256'])
    op.create_index('ix_faq_embedding_status', 'faq', ['embedding_status'])
    op.create_index('ix_faq_public_verified', 'faq', ['is_public', 'verify_status', 'project_id'])


def downgrade() -> None:
    op.drop_index('ix_faq_public_verified', table_name='faq')
    op.drop_index('ix_faq_embedding_status', table_name='faq')
    op.drop_index('ix_faq_content_sha256', table_name='faq')
    op.drop_index('ix_faq_document_id', table_name='faq')
    op.drop_constraint('ck_faq_embedding_status', 'faq', type_='check')
    op.drop_constraint('fk_faq_document_id_knowledge_document', 'faq', type_='foreignkey')
    for column in (
        'embedded_at',
        'embedding_error',
        'embedding_status',
        'embedding_revision',
        'embedding_model',
        'qdrant_point_id',
        'content_sha256',
        'source_locator',
        'raw_answer',
        'raw_question',
        'question_no',
        'section_no',
        'document_id',
        'domain',
    ):
        op.drop_column('faq', column)
    op.drop_index('ix_knowledge_document_status', table_name='knowledge_document')
    op.drop_index('ix_knowledge_document_project_id', table_name='knowledge_document')
    op.drop_table('knowledge_document')
