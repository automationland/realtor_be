from datetime import date, datetime
from decimal import Decimal

from geoalchemy2 import Geometry
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.db.session import Base

Money = BigInteger
Pct = Numeric(5, 2)
Area = Numeric(10, 2)


def _updated_at():
    return mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


def _created_at():
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ProjectRow(Base):
    __tablename__ = 'project'
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    code: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)
    kind: Mapped[str | None] = mapped_column(Text)
    developer: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    ward: Mapped[str | None] = mapped_column(Text)
    province: Mapped[str | None] = mapped_column(Text)
    old_address: Mapped[str | None] = mapped_column(Text)
    location = mapped_column(Geometry('POINT', srid=4326), nullable=True)
    location_checked: Mapped[bool] = mapped_column(Boolean, server_default='false')
    location_source: Mapped[str | None] = mapped_column(Text)
    website: Mapped[str | None] = mapped_column(Text)
    map_url: Mapped[str | None] = mapped_column(Text)
    is_public: Mapped[bool] = mapped_column(Boolean, server_default='true')
    updated_at: Mapped[datetime] = _updated_at()


class ProjectAliasRow(Base):
    __tablename__ = 'project_alias'
    alias_norm: Mapped[str] = mapped_column(Text, primary_key=True)
    alias: Mapped[str] = mapped_column(Text)
    project_id: Mapped[int | None] = mapped_column(ForeignKey('project.id'))
    source: Mapped[str | None] = mapped_column(Text)
    approved_by: Mapped[str | None] = mapped_column(Text)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UnitRow(Base):
    __tablename__ = 'unit'
    __table_args__ = (
        UniqueConstraint('project_id', 'code'),
        Index('ix_unit_search', 'project_id', 'status', 'unit_type'),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('project.id'))
    code: Mapped[str] = mapped_column(Text)
    zone: Mapped[str | None] = mapped_column(Text)
    block: Mapped[str | None] = mapped_column(Text)
    floor: Mapped[int | None] = mapped_column(Integer)
    unit_type: Mapped[str] = mapped_column(Text)
    unit_type_raw: Mapped[str | None] = mapped_column(Text)
    bedrooms: Mapped[int | None] = mapped_column(SmallInteger)
    directions: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    area_net: Mapped[Decimal | None] = mapped_column(Area)
    area_gross: Mapped[Decimal | None] = mapped_column(Area)
    land_area: Mapped[Decimal | None] = mapped_column(Area)
    build_area: Mapped[Decimal | None] = mapped_column(Area)
    list_price: Mapped[int | None] = mapped_column(Money, index=True)
    early_price: Mapped[int | None] = mapped_column(Money)
    price_per_m2: Mapped[int | None] = mapped_column(
        Money, Computed('list_price / NULLIF(COALESCE(area_net, land_area), 0)', persisted=True)
    )
    price_flag: Mapped[str] = mapped_column(Text, server_default='ok')
    status: Mapped[str] = mapped_column(Text)
    handover: Mapped[str | None] = mapped_column(Text)
    bank_support: Mapped[str | None] = mapped_column(Text)
    policy: Mapped[str | None] = mapped_column(Text)
    doc_link: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text)
    source_ref: Mapped[str | None] = mapped_column(Text)
    source_recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_public: Mapped[bool] = mapped_column(Boolean, server_default='true')
    internal_note: Mapped[str | None] = mapped_column(Text)
    # From the inventory sheet: loan and "TTTĐ" prices, each platform's fund columns
    # ({"SalePro - Quỹ chéo": "x"}), when the platform last listed the unit, and Drive folder ids.
    loan_price: Mapped[int | None] = mapped_column(Money)
    tttd_price: Mapped[int | None] = mapped_column(Money)
    fund_flags: Mapped[dict] = mapped_column(JSONB, server_default='{}')
    source_last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    drive_folder_id: Mapped[str | None] = mapped_column(Text, index=True)
    project_drive_id: Mapped[str | None] = mapped_column(Text)
    # "File nội bộ": the unit's main internal file, usually its info poster (unit code, prices, layout).
    drive_file_id: Mapped[str | None] = mapped_column(Text)
    # The source price-table link when it is a Drive folder (the platform's own photo folder).
    source_drive_id: Mapped[str | None] = mapped_column(Text)
    # The sheet's "Tình trạng link/file Drive" ("Có thư mục; SUCCESS" = photos synced).
    drive_status: Mapped[str | None] = mapped_column(Text)
    # Every platform the sheet lists this unit on; ``source`` is the newest row's platform.
    listed_on: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default='{}')
    updated_at: Mapped[datetime] = _updated_at()


class DriveRootRow(Base):
    __tablename__ = 'drive_root'
    root_id: Mapped[str] = mapped_column(Text, primary_key=True)
    link_type: Mapped[str] = mapped_column(Text)
    unit_id: Mapped[int | None] = mapped_column(ForeignKey('unit.id'))
    status: Mapped[str] = mapped_column(Text, server_default='new')
    file_count: Mapped[int | None] = mapped_column(Integer)
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MediaFileRow(Base):
    __tablename__ = 'media_file'
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    drive_file_id: Mapped[str | None] = mapped_column(Text, unique=True)
    root_id: Mapped[str | None] = mapped_column(ForeignKey('drive_root.root_id'))
    path: Mapped[str | None] = mapped_column(Text)
    project_id: Mapped[int | None] = mapped_column(ForeignKey('project.id'), index=True)
    unit_id: Mapped[int | None] = mapped_column(ForeignKey('unit.id'), index=True)
    name: Mapped[str | None] = mapped_column(Text)
    mime: Mapped[str | None] = mapped_column(Text)
    size: Mapped[int | None] = mapped_column(BigInteger)
    modified_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    md5: Mapped[str | None] = mapped_column(Text)
    storage_path: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text, server_default='unknown', index=True)
    kind_confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))
    status: Mapped[str] = mapped_column(Text, server_default='new', index=True)
    error: Mapped[str | None] = mapped_column(Text)
    is_public: Mapped[bool] = mapped_column(Boolean, server_default='false')
    updated_at: Mapped[datetime] = _updated_at()


class PriceSheetRow(Base):
    __tablename__ = 'price_sheet'
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    unit_id: Mapped[int | None] = mapped_column(ForeignKey('unit.id'), index=True)
    media_file_id: Mapped[int | None] = mapped_column(ForeignKey('media_file.id', ondelete='CASCADE'), index=True)
    unit_code_read: Mapped[str | None] = mapped_column(Text)
    sheet_type: Mapped[str] = mapped_column(Text)
    price_before_vat: Mapped[int | None] = mapped_column(Money)
    vat_rate: Mapped[Decimal | None] = mapped_column(Pct)
    vat_amount: Mapped[int | None] = mapped_column(Money)
    maintenance_fee: Mapped[int | None] = mapped_column(Money)
    land_use_fee: Mapped[int | None] = mapped_column(Money)
    discount_pct: Mapped[Decimal | None] = mapped_column(Pct)
    discount_amount: Mapped[int | None] = mapped_column(Money)
    total_price: Mapped[int | None] = mapped_column(Money)
    net_price: Mapped[int | None] = mapped_column(Money)
    deposit: Mapped[int | None] = mapped_column(Money)
    loan_bank: Mapped[str | None] = mapped_column(Text)
    loan_max_pct: Mapped[Decimal | None] = mapped_column(Pct)
    interest_support_months: Mapped[int | None] = mapped_column(SmallInteger)
    grace_months: Mapped[int | None] = mapped_column(SmallInteger)
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)
    check_status: Mapped[str] = mapped_column(Text, server_default='pending')
    check_note: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))
    field_confidence: Mapped[dict | None] = mapped_column(JSONB)
    evidence: Mapped[dict | None] = mapped_column(JSONB)
    extractor: Mapped[str] = mapped_column(Text)
    extra: Mapped[dict] = mapped_column(JSONB, server_default='{}')
    raw: Mapped[dict | None] = mapped_column(JSONB)
    verify_status: Mapped[str] = mapped_column(Text, server_default='Chưa xác minh')
    verified_by: Mapped[str | None] = mapped_column(Text)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created_at()

    installments: Mapped[list['PaymentInstallmentRow']] = relationship(
        back_populates='sheet', cascade='all, delete-orphan', order_by='PaymentInstallmentRow.seq'
    )


class PaymentInstallmentRow(Base):
    __tablename__ = 'payment_installment'
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    price_sheet_id: Mapped[int] = mapped_column(ForeignKey('price_sheet.id', ondelete='CASCADE'), index=True)
    seq: Mapped[int] = mapped_column(SmallInteger)
    label: Mapped[str | None] = mapped_column(Text)
    due_text: Mapped[str | None] = mapped_column(Text)
    due_date: Mapped[date | None] = mapped_column(Date)
    pct: Mapped[Decimal | None] = mapped_column(Pct)
    amount: Mapped[int | None] = mapped_column(Money)

    sheet: Mapped[PriceSheetRow] = relationship(back_populates='installments')


class KnowledgeDocumentRow(Base):
    __tablename__ = 'knowledge_document'
    __table_args__ = (
        UniqueConstraint('project_id', 'source_sha256'),
        CheckConstraint(
            "status IN ('queued', 'processing', 'pending_review', 'approved', 'rejected', 'failed', 'superseded')",
            name='ck_knowledge_document_status',
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('project.id'), index=True)
    source_filename: Mapped[str] = mapped_column(Text)
    source_sha256: Mapped[str] = mapped_column(String(64))
    source_version: Mapped[str] = mapped_column(Text, server_default='unversioned')
    status: Mapped[str] = mapped_column(Text, server_default='pending_review', index=True)
    storage_path: Mapped[str | None] = mapped_column(Text)
    file_ext: Mapped[str | None] = mapped_column(String(12))
    content_type: Mapped[str | None] = mapped_column(Text)
    parser_version: Mapped[str | None] = mapped_column(Text)
    processing_error: Mapped[str | None] = mapped_column(Text)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expected_faq_count: Mapped[int | None] = mapped_column(Integer)
    extracted_faq_count: Mapped[int] = mapped_column(Integer)
    review_notes: Mapped[list | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class KnowledgeIngestJobRow(Base):
    __tablename__ = 'knowledge_ingest_job'
    __table_args__ = (
        UniqueConstraint('document_id', name='uq_knowledge_ingest_job_document'),
        CheckConstraint(
            "status IN ('queued', 'running', 'retry_wait', 'completed', 'dead_letter')",
            name='ck_knowledge_ingest_job_status',
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey('knowledge_document.id', ondelete='CASCADE'), index=True)
    status: Mapped[str] = mapped_column(Text, server_default='queued', index=True)
    attempts: Mapped[int] = mapped_column(Integer, server_default='0')
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class LearningQuestionRow(Base):
    """Canonical CCMG question bank; raw source fields are retained for audit."""

    __tablename__ = 'learning_question'
    __table_args__ = (Index('ix_learning_question_active_dataset', 'is_active', 'dataset_code'),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    dataset_code: Mapped[str] = mapped_column(Text, index=True)
    question: Mapped[str] = mapped_column(Text)
    options: Mapped[list] = mapped_column(JSONB)
    correct_label: Mapped[str | None] = mapped_column(String(8))
    correct_answer: Mapped[str] = mapped_column(Text)
    topic_raw: Mapped[str | None] = mapped_column(Text)
    explanation: Mapped[str | None] = mapped_column(Text)
    term: Mapped[str | None] = mapped_column(Text)
    term_content: Mapped[str | None] = mapped_column(Text)
    reference: Mapped[str | None] = mapped_column(Text)
    duplicate_group: Mapped[str] = mapped_column(String(64), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default='false', nullable=False, index=True)
    quality_flags: Mapped[list] = mapped_column(JSONB, server_default='[]', nullable=False)
    source_file: Mapped[str] = mapped_column(Text)
    source_snapshot: Mapped[str] = mapped_column(Text, server_default='2026-11-24', nullable=False)
    updated_at: Mapped[datetime] = _updated_at()


class LearningLawChunkRow(Base):
    """Versioned source text used for law citations and future retrieval."""

    __tablename__ = 'learning_law_chunk'

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    content: Mapped[str] = mapped_column(Text)
    law_id: Mapped[str | None] = mapped_column(Text, index=True)
    law_no: Mapped[str | None] = mapped_column(Text)
    law_title: Mapped[str | None] = mapped_column(Text)
    effective_date: Mapped[str | None] = mapped_column(Text)
    expiry_date: Mapped[str | None] = mapped_column(Text)
    article_no: Mapped[int | None] = mapped_column(Integer)
    exact_citation: Mapped[str | None] = mapped_column(Text)
    chunk_type: Mapped[str | None] = mapped_column(Text)
    metadata_json: Mapped[dict] = mapped_column(JSONB, server_default='{}', nullable=False)
    source_file: Mapped[str] = mapped_column(Text)
    source_snapshot: Mapped[str] = mapped_column(Text, server_default='2026-11-24', nullable=False)
    updated_at: Mapped[datetime] = _updated_at()


class LearningSessionRow(Base):
    __tablename__ = 'learning_session'

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    mode: Mapped[str] = mapped_column(Text, server_default='practice', nullable=False)
    status: Mapped[str] = mapped_column(Text, server_default='active', nullable=False, index=True)
    question_ids: Mapped[list] = mapped_column(JSONB)
    cursor: Mapped[int] = mapped_column(Integer, server_default='0', nullable=False)
    created_at: Mapped[datetime] = _created_at()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LearningAttemptRow(Base):
    __tablename__ = 'learning_attempt'
    __table_args__ = (Index('ix_learning_attempt_session', 'session_id', 'created_at'),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey('learning_session.id', ondelete='CASCADE'), index=True)
    question_id: Mapped[str] = mapped_column(ForeignKey('learning_question.id'), index=True)
    selected_label: Mapped[str] = mapped_column(String(8))
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = _created_at()


class FaqRow(Base):
    __tablename__ = 'faq'
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    code: Mapped[str] = mapped_column(Text, unique=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey('project.id'), index=True)
    topic: Mapped[str] = mapped_column(Text)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    source_doc: Mapped[str | None] = mapped_column(Text)
    domain: Mapped[str] = mapped_column(Text, server_default='housing')
    document_id: Mapped[int | None] = mapped_column(ForeignKey('knowledge_document.id'), index=True)
    section_no: Mapped[int | None] = mapped_column(SmallInteger)
    question_no: Mapped[int | None] = mapped_column(SmallInteger)
    raw_question: Mapped[str | None] = mapped_column(Text)
    raw_answer: Mapped[str | None] = mapped_column(Text)
    source_locator: Mapped[dict | None] = mapped_column(JSONB)
    content_sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    qdrant_point_id: Mapped[str | None] = mapped_column(String(36))
    embedding_model: Mapped[str | None] = mapped_column(Text)
    embedding_revision: Mapped[str | None] = mapped_column(Text)
    embedding_status: Mapped[str] = mapped_column(Text, server_default='pending', index=True)
    embedding_error: Mapped[str | None] = mapped_column(Text)
    embedded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verify_status: Mapped[str] = mapped_column(Text, server_default='Chưa xác minh')
    verified_by: Mapped[str | None] = mapped_column(Text)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recheck_at: Mapped[date | None] = mapped_column(Date)
    is_public: Mapped[bool] = mapped_column(Boolean, server_default='true')
    updated_at: Mapped[datetime] = _updated_at()


class LegalNoteRow(Base):
    __tablename__ = 'legal_note'
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('project.id'), index=True)
    unit_id: Mapped[int | None] = mapped_column(ForeignKey('unit.id'))
    content: Mapped[str] = mapped_column(Text)
    doc_number: Mapped[str | None] = mapped_column(Text)
    doc_date: Mapped[date | None] = mapped_column(Date)
    link: Mapped[str | None] = mapped_column(Text)
    verify_status: Mapped[str] = mapped_column(Text, server_default='Chưa xác minh')
    verified_by: Mapped[str | None] = mapped_column(Text)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recheck_at: Mapped[date | None] = mapped_column(Date)
    is_public: Mapped[bool] = mapped_column(Boolean, server_default='true')
    updated_at: Mapped[datetime] = _updated_at()


class ParcelRow(Base):
    __tablename__ = 'parcel'
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    unit_id: Mapped[int | None] = mapped_column(ForeignKey('unit.id'), index=True)
    sheet_no: Mapped[str | None] = mapped_column(Text)
    parcel_no: Mapped[str | None] = mapped_column(Text)
    area_cert: Mapped[Decimal | None] = mapped_column(Area)
    central_meridian: Mapped[str | None] = mapped_column(Text)
    zone_width: Mapped[str | None] = mapped_column(Text)
    vertices_vn2000: Mapped[list] = mapped_column(JSONB)
    geom = mapped_column(Geometry('POLYGON', srid=4326), nullable=True)
    area_calc: Mapped[Decimal | None] = mapped_column(Area)
    road_boundary_m: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    land_use: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = _updated_at()


class ImportBatchRow(Base):
    __tablename__ = 'import_batch'
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    kind: Mapped[str] = mapped_column(Text)
    file_name: Mapped[str | None] = mapped_column(Text)
    started_by: Mapped[str | None] = mapped_column(Text)
    rows_ok: Mapped[int] = mapped_column(Integer, server_default='0')
    rows_error: Mapped[int] = mapped_column(Integer, server_default='0')
    report: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _created_at()


class AuditLogRow(Base):
    __tablename__ = 'audit_log'
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    actor: Mapped[str] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)
    entity: Mapped[str] = mapped_column(Text)
    entity_id: Mapped[str | None] = mapped_column(Text)
    before: Mapped[dict | None] = mapped_column(JSONB)
    after: Mapped[dict | None] = mapped_column(JSONB)
    at: Mapped[datetime] = _created_at()


class WebSourceRow(Base):
    __tablename__ = 'web_source'
    __table_args__ = (UniqueConstraint('query_norm', 'url'), Index('ix_web_source_query', 'query_norm', 'fetched_at'))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    query_norm: Mapped[str] = mapped_column(Text)
    project_id: Mapped[int | None] = mapped_column(ForeignKey('project.id'), index=True)
    provider: Mapped[str] = mapped_column(Text)
    rank: Mapped[int] = mapped_column(SmallInteger, server_default='0')
    url: Mapped[str] = mapped_column(Text)
    domain: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    snippet: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text, server_default='other')
    facts: Mapped[dict] = mapped_column(JSONB, server_default='{}')
    status: Mapped[str] = mapped_column(Text, server_default='suggested', index=True)
    fetched_at: Mapped[datetime] = _created_at()
    reviewed_by: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SearchLogRow(Base):
    __tablename__ = 'search_log'
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    query: Mapped[str] = mapped_column(Text)
    parsed: Mapped[dict] = mapped_column(JSONB)
    parser: Mapped[str] = mapped_column(Text, server_default='rule')
    channel: Mapped[str | None] = mapped_column(Text)
    unit_hits: Mapped[int] = mapped_column(Integer)
    project_hits: Mapped[int] = mapped_column(Integer)
    web_hits: Mapped[int] = mapped_column(Integer, server_default='0')
    web_status: Mapped[str | None] = mapped_column(Text)
    took_ms: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = _created_at()


class WebListingRow(Base):
    __tablename__ = 'web_listing'
    __table_args__ = (
        Index('ix_web_listing_filter', 'kind', 'status', 'price_vnd'),
        Index('ix_web_listing_geo', 'location', postgresql_using='gist'),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    url: Mapped[str] = mapped_column(Text, unique=True)
    domain: Mapped[str] = mapped_column(Text, index=True)
    title: Mapped[str] = mapped_column(Text)
    snippet: Mapped[str | None] = mapped_column(Text)
    image_urls: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default='{}')
    kind: Mapped[str] = mapped_column(Text, server_default='page')
    project_id: Mapped[int | None] = mapped_column(ForeignKey('project.id'), index=True)
    price_vnd: Mapped[int | None] = mapped_column(Money)
    price_text: Mapped[str | None] = mapped_column(Text)
    area_m2: Mapped[Decimal | None] = mapped_column(Area)
    bedrooms: Mapped[int | None] = mapped_column(SmallInteger)
    category: Mapped[str | None] = mapped_column(Text)
    unit_types: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default='{}')
    directions: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default='{}')
    address: Mapped[str | None] = mapped_column(Text)
    location = mapped_column(Geometry('POINT', srid=4326, spatial_index=False), nullable=True)
    location_source: Mapped[str | None] = mapped_column(Text)
    provider: Mapped[str] = mapped_column(Text)
    query: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default='unverified')
    first_seen_at: Mapped[datetime] = _created_at()
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class WebListingParcelRow(Base):
    """Land parcel drawn for a web listing from its certificate photo (surveyed corners or an estimate)."""

    __tablename__ = 'web_listing_parcel'
    __table_args__ = (
        Index('ix_web_listing_parcel_geo', 'geom', postgresql_using='gist'),
        CheckConstraint("method in ('surveyed', 'estimated')", name='ck_web_listing_parcel_method'),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    web_listing_id: Mapped[int] = mapped_column(ForeignKey('web_listing.id', ondelete='CASCADE'), unique=True)
    method: Mapped[str] = mapped_column(Text)
    sheet_no: Mapped[str | None] = mapped_column(Text)
    parcel_no: Mapped[str | None] = mapped_column(Text)
    area_m2: Mapped[Decimal | None] = mapped_column(Area)
    geom = mapped_column(Geometry('POLYGON', srid=4326, spatial_index=False))
    source_image: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    meta: Mapped[dict] = mapped_column(JSONB, server_default='{}')
    created_at: Mapped[datetime] = _created_at()


class JobRunRow(Base):
    __tablename__ = 'job_run'
    __table_args__ = (Index('ix_job_run_name_started', 'name', 'started_at'),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    trigger: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default='running')
    stats: Mapped[dict] = mapped_column(JSONB, server_default='{}')
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = _created_at()
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PoiRow(Base):
    __tablename__ = 'poi'
    __table_args__ = (Index('ix_poi_geo', 'location', postgresql_using='gist'),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source_ref: Mapped[str] = mapped_column(Text, unique=True)
    category: Mapped[str] = mapped_column(Text, index=True)
    name: Mapped[str] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    location = mapped_column(Geometry('POINT', srid=4326, spatial_index=False), nullable=False)
    source: Mapped[str] = mapped_column(Text, server_default='osm')
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PoiScanRow(Base):
    __tablename__ = 'poi_scan'
    project_id: Mapped[int] = mapped_column(ForeignKey('project.id'), primary_key=True)
    radius_m: Mapped[int] = mapped_column(Integer)
    found: Mapped[int] = mapped_column(Integer, server_default='0')
    status: Mapped[str] = mapped_column(Text)
    scanned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RouteCacheRow(Base):
    __tablename__ = 'route_cache'
    __table_args__ = (UniqueConstraint('mode', 'from_key', 'to_key', name='uq_route_cache_key'),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    mode: Mapped[str] = mapped_column(Text)
    from_key: Mapped[str] = mapped_column(Text)
    to_key: Mapped[str] = mapped_column(Text)
    distance_m: Mapped[int] = mapped_column(Integer)
    duration_s: Mapped[int] = mapped_column(Integer)
    provider: Mapped[str] = mapped_column(Text)
    path = mapped_column(Geometry('LINESTRING', srid=4326, spatial_index=False), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
