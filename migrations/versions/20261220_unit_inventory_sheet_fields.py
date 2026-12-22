"""unit: fields from the inventory sheet (loan/TTTĐ price, fund flags, last seen, Drive, platforms)

Revision ID: 20261220_unit_sheet
Revises: 20261219_merge_parcel
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '20261220_unit_sheet'
down_revision = '20261219_merge_parcel'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('unit', sa.Column('loan_price', sa.BigInteger(), nullable=True))
    op.add_column('unit', sa.Column('tttd_price', sa.BigInteger(), nullable=True))
    op.add_column(
        'unit',
        sa.Column('fund_flags', postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
    )
    op.add_column('unit', sa.Column('source_last_seen_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('unit', sa.Column('drive_folder_id', sa.Text(), nullable=True))
    op.add_column('unit', sa.Column('project_drive_id', sa.Text(), nullable=True))
    op.add_column('unit', sa.Column('drive_status', sa.Text(), nullable=True))
    op.add_column('unit', sa.Column('drive_file_id', sa.Text(), nullable=True))
    op.add_column('unit', sa.Column('source_drive_id', sa.Text(), nullable=True))
    op.add_column(
        'unit',
        sa.Column('listed_on', postgresql.ARRAY(sa.Text()), server_default=sa.text("'{}'::text[]"), nullable=False),
    )
    op.create_index('ix_unit_drive_folder_id', 'unit', ['drive_folder_id'])


def downgrade() -> None:
    op.drop_index('ix_unit_drive_folder_id', table_name='unit')
    for column in (
        'listed_on',
        'source_drive_id',
        'drive_file_id',
        'drive_status',
        'project_drive_id',
        'drive_folder_id',
        'source_last_seen_at',
        'fund_flags',
        'tttd_price',
        'loan_price',
    ):
        op.drop_column('unit', column)
