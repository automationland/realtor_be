"""Add the CCMG learning question bank, law sources, and quiz progress."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '20261205_learning_module'
down_revision = '20261127_upload_jobs'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'learning_question',
        sa.Column('id', sa.Text(), nullable=False),
        sa.Column('dataset_code', sa.Text(), nullable=False),
        sa.Column('question', sa.Text(), nullable=False),
        sa.Column('options', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('correct_label', sa.String(length=8), nullable=True),
        sa.Column('correct_answer', sa.Text(), nullable=False),
        sa.Column('topic_raw', sa.Text(), nullable=True),
        sa.Column('explanation', sa.Text(), nullable=True),
        sa.Column('term', sa.Text(), nullable=True),
        sa.Column('term_content', sa.Text(), nullable=True),
        sa.Column('reference', sa.Text(), nullable=True),
        sa.Column('duplicate_group', sa.String(length=64), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('quality_flags', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column('source_file', sa.Text(), nullable=False),
        sa.Column('source_snapshot', sa.Text(), server_default='2026-11-24', nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_learning_question_dataset_code', 'learning_question', ['dataset_code'])
    op.create_index('ix_learning_question_duplicate_group', 'learning_question', ['duplicate_group'])
    op.create_index('ix_learning_question_is_active', 'learning_question', ['is_active'])
    op.create_index('ix_learning_question_active_dataset', 'learning_question', ['is_active', 'dataset_code'])

    op.create_table(
        'learning_law_chunk',
        sa.Column('id', sa.Text(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('law_id', sa.Text(), nullable=True),
        sa.Column('law_no', sa.Text(), nullable=True),
        sa.Column('law_title', sa.Text(), nullable=True),
        sa.Column('effective_date', sa.Text(), nullable=True),
        sa.Column('expiry_date', sa.Text(), nullable=True),
        sa.Column('article_no', sa.Integer(), nullable=True),
        sa.Column('exact_citation', sa.Text(), nullable=True),
        sa.Column('chunk_type', sa.Text(), nullable=True),
        sa.Column('metadata_json', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column('source_file', sa.Text(), nullable=False),
        sa.Column('source_snapshot', sa.Text(), server_default='2026-11-24', nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_learning_law_chunk_law_id', 'learning_law_chunk', ['law_id'])

    op.create_table(
        'learning_session',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('mode', sa.Text(), server_default='practice', nullable=False),
        sa.Column('status', sa.Text(), server_default='active', nullable=False),
        sa.Column('question_ids', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('cursor', sa.Integer(), server_default='0', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_learning_session_status', 'learning_session', ['status'])

    op.create_table(
        'learning_attempt',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('session_id', sa.String(length=36), nullable=False),
        sa.Column('question_id', sa.Text(), nullable=False),
        sa.Column('selected_label', sa.String(length=8), nullable=False),
        sa.Column('is_correct', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['session_id'], ['learning_session.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['question_id'], ['learning_question.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_learning_attempt_session_id', 'learning_attempt', ['session_id'])
    op.create_index('ix_learning_attempt_question_id', 'learning_attempt', ['question_id'])
    op.create_index('ix_learning_attempt_session', 'learning_attempt', ['session_id', 'created_at'])


def downgrade() -> None:
    op.drop_index('ix_learning_attempt_session', table_name='learning_attempt')
    op.drop_index('ix_learning_attempt_question_id', table_name='learning_attempt')
    op.drop_index('ix_learning_attempt_session_id', table_name='learning_attempt')
    op.drop_table('learning_attempt')
    op.drop_index('ix_learning_session_status', table_name='learning_session')
    op.drop_table('learning_session')
    op.drop_index('ix_learning_law_chunk_law_id', table_name='learning_law_chunk')
    op.drop_table('learning_law_chunk')
    op.drop_index('ix_learning_question_active_dataset', table_name='learning_question')
    op.drop_index('ix_learning_question_is_active', table_name='learning_question')
    op.drop_index('ix_learning_question_duplicate_group', table_name='learning_question')
    op.drop_index('ix_learning_question_dataset_code', table_name='learning_question')
    op.drop_table('learning_question')
