"""init schema v0

Revision ID: e84ec1297518
Revises: 
Create Date: 2026-11-24 07:22:58.618740
"""
from alembic import op
import sqlalchemy as sa
import geoalchemy2
from geoalchemy2 import Geometry
from sqlalchemy.dialects import postgresql

revision = 'e84ec1297518'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS postgis')
    op.create_table('audit_log',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('actor', sa.Text(), nullable=False),
    sa.Column('action', sa.Text(), nullable=False),
    sa.Column('entity', sa.Text(), nullable=False),
    sa.Column('entity_id', sa.Text(), nullable=True),
    sa.Column('before', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('after', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('import_batch',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('kind', sa.Text(), nullable=False),
    sa.Column('file_name', sa.Text(), nullable=True),
    sa.Column('started_by', sa.Text(), nullable=True),
    sa.Column('rows_ok', sa.Integer(), server_default='0', nullable=False),
    sa.Column('rows_error', sa.Integer(), server_default='0', nullable=False),
    sa.Column('report', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_geospatial_table('project',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('code', sa.Text(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('kind', sa.Text(), nullable=True),
    sa.Column('developer', sa.Text(), nullable=True),
    sa.Column('address', sa.Text(), nullable=True),
    sa.Column('ward', sa.Text(), nullable=True),
    sa.Column('province', sa.Text(), nullable=True),
    sa.Column('old_address', sa.Text(), nullable=True),
    sa.Column('location', Geometry(geometry_type='POINT', srid=4326, spatial_index=False, from_text='ST_GeomFromEWKT', name='geometry'), nullable=True),
    sa.Column('location_checked', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('is_public', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code')
    )
    op.create_geospatial_index('idx_project_location', 'project', ['location'], unique=False, postgresql_using='gist', postgresql_ops={})
    op.create_table('faq',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('code', sa.Text(), nullable=False),
    sa.Column('project_id', sa.BigInteger(), nullable=True),
    sa.Column('topic', sa.Text(), nullable=False),
    sa.Column('question', sa.Text(), nullable=False),
    sa.Column('answer', sa.Text(), nullable=False),
    sa.Column('source_doc', sa.Text(), nullable=True),
    sa.Column('verify_status', sa.Text(), server_default='Chưa xác minh', nullable=False),
    sa.Column('verified_by', sa.Text(), nullable=True),
    sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('recheck_at', sa.Date(), nullable=True),
    sa.Column('is_public', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['project.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code')
    )
    op.create_index(op.f('ix_faq_project_id'), 'faq', ['project_id'], unique=False)
    op.create_table('project_alias',
    sa.Column('alias_norm', sa.Text(), nullable=False),
    sa.Column('alias', sa.Text(), nullable=False),
    sa.Column('project_id', sa.BigInteger(), nullable=True),
    sa.Column('source', sa.Text(), nullable=True),
    sa.Column('approved_by', sa.Text(), nullable=True),
    sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['project_id'], ['project.id'], ),
    sa.PrimaryKeyConstraint('alias_norm')
    )
    op.create_table('unit',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('project_id', sa.BigInteger(), nullable=False),
    sa.Column('code', sa.Text(), nullable=False),
    sa.Column('zone', sa.Text(), nullable=True),
    sa.Column('block', sa.Text(), nullable=True),
    sa.Column('floor', sa.Integer(), nullable=True),
    sa.Column('unit_type', sa.Text(), nullable=False),
    sa.Column('unit_type_raw', sa.Text(), nullable=True),
    sa.Column('bedrooms', sa.SmallInteger(), nullable=True),
    sa.Column('directions', postgresql.ARRAY(sa.Text()), nullable=True),
    sa.Column('area_net', sa.Numeric(precision=10, scale=2), nullable=True),
    sa.Column('area_gross', sa.Numeric(precision=10, scale=2), nullable=True),
    sa.Column('land_area', sa.Numeric(precision=10, scale=2), nullable=True),
    sa.Column('build_area', sa.Numeric(precision=10, scale=2), nullable=True),
    sa.Column('list_price', sa.BigInteger(), nullable=True),
    sa.Column('early_price', sa.BigInteger(), nullable=True),
    sa.Column('price_per_m2', sa.BigInteger(), sa.Computed('list_price / NULLIF(COALESCE(area_net, land_area), 0)', persisted=True), nullable=True),
    sa.Column('price_flag', sa.Text(), server_default='ok', nullable=False),
    sa.Column('status', sa.Text(), nullable=False),
    sa.Column('handover', sa.Text(), nullable=True),
    sa.Column('bank_support', sa.Text(), nullable=True),
    sa.Column('policy', sa.Text(), nullable=True),
    sa.Column('doc_link', sa.Text(), nullable=True),
    sa.Column('source', sa.Text(), nullable=False),
    sa.Column('source_ref', sa.Text(), nullable=True),
    sa.Column('source_recorded_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('is_public', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('internal_note', sa.Text(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['project.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('project_id', 'code')
    )
    op.create_index(op.f('ix_unit_list_price'), 'unit', ['list_price'], unique=False)
    op.create_index('ix_unit_search', 'unit', ['project_id', 'status', 'unit_type'], unique=False)
    op.create_table('drive_root',
    sa.Column('root_id', sa.Text(), nullable=False),
    sa.Column('link_type', sa.Text(), nullable=False),
    sa.Column('unit_id', sa.BigInteger(), nullable=True),
    sa.Column('status', sa.Text(), server_default='new', nullable=False),
    sa.Column('file_count', sa.Integer(), nullable=True),
    sa.Column('synced_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['unit_id'], ['unit.id'], ),
    sa.PrimaryKeyConstraint('root_id')
    )
    op.create_table('legal_note',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('project_id', sa.BigInteger(), nullable=False),
    sa.Column('unit_id', sa.BigInteger(), nullable=True),
    sa.Column('content', sa.Text(), nullable=False),
    sa.Column('doc_number', sa.Text(), nullable=True),
    sa.Column('doc_date', sa.Date(), nullable=True),
    sa.Column('link', sa.Text(), nullable=True),
    sa.Column('verify_status', sa.Text(), server_default='Chưa xác minh', nullable=False),
    sa.Column('verified_by', sa.Text(), nullable=True),
    sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('recheck_at', sa.Date(), nullable=True),
    sa.Column('is_public', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['project.id'], ),
    sa.ForeignKeyConstraint(['unit_id'], ['unit.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_legal_note_project_id'), 'legal_note', ['project_id'], unique=False)
    op.create_geospatial_table('parcel',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('unit_id', sa.BigInteger(), nullable=True),
    sa.Column('sheet_no', sa.Text(), nullable=True),
    sa.Column('parcel_no', sa.Text(), nullable=True),
    sa.Column('area_cert', sa.Numeric(precision=10, scale=2), nullable=True),
    sa.Column('central_meridian', sa.Text(), nullable=True),
    sa.Column('zone_width', sa.Text(), nullable=True),
    sa.Column('vertices_vn2000', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('geom', Geometry(geometry_type='POLYGON', srid=4326, spatial_index=False, from_text='ST_GeomFromEWKT', name='geometry'), nullable=True),
    sa.Column('area_calc', sa.Numeric(precision=10, scale=2), nullable=True),
    sa.Column('road_boundary_m', sa.Numeric(precision=6, scale=2), nullable=True),
    sa.Column('land_use', sa.Text(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['unit_id'], ['unit.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_geospatial_index('idx_parcel_geom', 'parcel', ['geom'], unique=False, postgresql_using='gist', postgresql_ops={})
    op.create_index(op.f('ix_parcel_unit_id'), 'parcel', ['unit_id'], unique=False)
    op.create_table('media_file',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('drive_file_id', sa.Text(), nullable=True),
    sa.Column('root_id', sa.Text(), nullable=True),
    sa.Column('path', sa.Text(), nullable=True),
    sa.Column('project_id', sa.BigInteger(), nullable=True),
    sa.Column('unit_id', sa.BigInteger(), nullable=True),
    sa.Column('name', sa.Text(), nullable=True),
    sa.Column('mime', sa.Text(), nullable=True),
    sa.Column('size', sa.BigInteger(), nullable=True),
    sa.Column('modified_time', sa.DateTime(timezone=True), nullable=True),
    sa.Column('md5', sa.Text(), nullable=True),
    sa.Column('storage_path', sa.Text(), nullable=True),
    sa.Column('kind', sa.Text(), server_default='unknown', nullable=False),
    sa.Column('kind_confidence', sa.Numeric(precision=4, scale=3), nullable=True),
    sa.Column('status', sa.Text(), server_default='new', nullable=False),
    sa.Column('error', sa.Text(), nullable=True),
    sa.Column('is_public', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['project.id'], ),
    sa.ForeignKeyConstraint(['root_id'], ['drive_root.root_id'], ),
    sa.ForeignKeyConstraint(['unit_id'], ['unit.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('drive_file_id')
    )
    op.create_index(op.f('ix_media_file_kind'), 'media_file', ['kind'], unique=False)
    op.create_index(op.f('ix_media_file_project_id'), 'media_file', ['project_id'], unique=False)
    op.create_index(op.f('ix_media_file_status'), 'media_file', ['status'], unique=False)
    op.create_index(op.f('ix_media_file_unit_id'), 'media_file', ['unit_id'], unique=False)
    op.create_table('price_sheet',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('unit_id', sa.BigInteger(), nullable=True),
    sa.Column('media_file_id', sa.BigInteger(), nullable=True),
    sa.Column('unit_code_read', sa.Text(), nullable=True),
    sa.Column('sheet_type', sa.Text(), nullable=False),
    sa.Column('price_before_vat', sa.BigInteger(), nullable=True),
    sa.Column('vat_rate', sa.Numeric(precision=5, scale=2), nullable=True),
    sa.Column('vat_amount', sa.BigInteger(), nullable=True),
    sa.Column('maintenance_fee', sa.BigInteger(), nullable=True),
    sa.Column('land_use_fee', sa.BigInteger(), nullable=True),
    sa.Column('discount_pct', sa.Numeric(precision=5, scale=2), nullable=True),
    sa.Column('discount_amount', sa.BigInteger(), nullable=True),
    sa.Column('total_price', sa.BigInteger(), nullable=True),
    sa.Column('net_price', sa.BigInteger(), nullable=True),
    sa.Column('deposit', sa.BigInteger(), nullable=True),
    sa.Column('loan_bank', sa.Text(), nullable=True),
    sa.Column('loan_max_pct', sa.Numeric(precision=5, scale=2), nullable=True),
    sa.Column('interest_support_months', sa.SmallInteger(), nullable=True),
    sa.Column('grace_months', sa.SmallInteger(), nullable=True),
    sa.Column('valid_from', sa.Date(), nullable=True),
    sa.Column('valid_to', sa.Date(), nullable=True),
    sa.Column('check_status', sa.Text(), server_default='pending', nullable=False),
    sa.Column('check_note', sa.Text(), nullable=True),
    sa.Column('confidence', sa.Numeric(precision=4, scale=3), nullable=True),
    sa.Column('field_confidence', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('evidence', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('extractor', sa.Text(), nullable=False),
    sa.Column('extra', postgresql.JSONB(astext_type=sa.Text()), server_default='{}', nullable=False),
    sa.Column('raw', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('verify_status', sa.Text(), server_default='Chưa xác minh', nullable=False),
    sa.Column('verified_by', sa.Text(), nullable=True),
    sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['media_file_id'], ['media_file.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['unit_id'], ['unit.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_price_sheet_media_file_id'), 'price_sheet', ['media_file_id'], unique=False)
    op.create_index(op.f('ix_price_sheet_unit_id'), 'price_sheet', ['unit_id'], unique=False)
    op.create_table('payment_installment',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('price_sheet_id', sa.BigInteger(), nullable=False),
    sa.Column('seq', sa.SmallInteger(), nullable=False),
    sa.Column('label', sa.Text(), nullable=True),
    sa.Column('due_text', sa.Text(), nullable=True),
    sa.Column('due_date', sa.Date(), nullable=True),
    sa.Column('pct', sa.Numeric(precision=5, scale=2), nullable=True),
    sa.Column('amount', sa.BigInteger(), nullable=True),
    sa.ForeignKeyConstraint(['price_sheet_id'], ['price_sheet.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_payment_installment_price_sheet_id'), 'payment_installment', ['price_sheet_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_payment_installment_price_sheet_id'), table_name='payment_installment')
    op.drop_table('payment_installment')
    op.drop_index(op.f('ix_price_sheet_unit_id'), table_name='price_sheet')
    op.drop_index(op.f('ix_price_sheet_media_file_id'), table_name='price_sheet')
    op.drop_table('price_sheet')
    op.drop_index(op.f('ix_media_file_unit_id'), table_name='media_file')
    op.drop_index(op.f('ix_media_file_status'), table_name='media_file')
    op.drop_index(op.f('ix_media_file_project_id'), table_name='media_file')
    op.drop_index(op.f('ix_media_file_kind'), table_name='media_file')
    op.drop_table('media_file')
    op.drop_index(op.f('ix_parcel_unit_id'), table_name='parcel')
    op.drop_geospatial_index('idx_parcel_geom', table_name='parcel', postgresql_using='gist', column_name='geom')
    op.drop_geospatial_table('parcel')
    op.drop_index(op.f('ix_legal_note_project_id'), table_name='legal_note')
    op.drop_table('legal_note')
    op.drop_table('drive_root')
    op.drop_index('ix_unit_search', table_name='unit')
    op.drop_index(op.f('ix_unit_list_price'), table_name='unit')
    op.drop_table('unit')
    op.drop_table('project_alias')
    op.drop_index(op.f('ix_faq_project_id'), table_name='faq')
    op.drop_table('faq')
    op.drop_geospatial_index('idx_project_location', table_name='project', postgresql_using='gist', column_name='location')
    op.drop_geospatial_table('project')
    op.drop_table('import_batch')
    op.drop_table('audit_log')
