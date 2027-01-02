import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, JSON, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, utcnow
from app.models.base import TimestampMixin


class MTOUpload(TimestampMixin, Base):
    __tablename__ = 'mto_uploads'
    __table_args__ = (Index('ix_mto_uploads_project', 'project_id'),)
    mto_upload_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('projects.project_id'), nullable=True)
    client_po_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('client_pos.client_po_id'), nullable=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(30), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('users.user_id'), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='uploaded', nullable=False)


class MTOParseRun(TimestampMixin, Base):
    __tablename__ = 'mto_parse_runs'
    __table_args__ = (Index('ix_mto_parse_runs_upload', 'mto_upload_id'),)
    mto_parse_run_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    mto_upload_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('mto_uploads.mto_upload_id', ondelete='CASCADE'), nullable=False)
    parser_version: Mapped[str] = mapped_column(String(50), nullable=False)
    llm_provider: Mapped[str | None] = mapped_column(String(50), nullable=True)
    llm_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='running', nullable=False)
    summary: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class MTOExtractedLine(TimestampMixin, Base):
    __tablename__ = 'mto_extracted_lines'
    __table_args__ = (Index('ix_mto_lines_run', 'mto_parse_run_id'), Index('ix_mto_lines_status', 'status'),)
    mto_extracted_line_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    mto_parse_run_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('mto_parse_runs.mto_parse_run_id', ondelete='CASCADE'), nullable=False)
    source_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_row: Mapped[int | None] = mapped_column(Integer, nullable=True)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_fields: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    extracted_item_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    extracted_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_qty: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    extracted_length_mm: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    extracted_finish_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    extracted_uom: Mapped[str | None] = mapped_column(String(20), nullable=True)
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    matched_item_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    match_method: Mapped[str | None] = mapped_column(String(30), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='needs_review', nullable=False)
    corrected_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('users.user_id'), nullable=True)
    corrected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    original_values: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    corrected_values: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    correction_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
