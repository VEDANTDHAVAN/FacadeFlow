import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, utcnow
from app.models.base import TimestampMixin


class Document(TimestampMixin, Base):
    __tablename__ = 'documents'
    __table_args__ = (Index('ix_documents_project', 'project_id'),)
    document_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('projects.project_id'), nullable=True)
    doc_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default='active', nullable=False)


class DocumentRevision(TimestampMixin, Base):
    __tablename__ = 'document_revisions'
    __table_args__ = (Index('ix_document_revisions_doc', 'document_id'),)
    document_revision_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('documents.document_id', ondelete='CASCADE'), nullable=False)
    revision_no: Mapped[int] = mapped_column(nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('users.user_id'), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class Approval(TimestampMixin, Base):
    __tablename__ = 'approvals'
    __table_args__ = (Index('ix_approvals_project', 'project_id'),)
    approval_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('projects.project_id'), nullable=True)
    entity_kind: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default='pending', nullable=False)
    requested_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('users.user_id'), nullable=True)
    decided_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('users.user_id'), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class ImpactAlert(TimestampMixin, Base):
    __tablename__ = 'impact_alerts'
    __table_args__ = (Index('ix_impact_alerts_project', 'project_id'), Index('ix_impact_alerts_status', 'status'),)
    impact_alert_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('projects.project_id'), nullable=True)
    trigger_kind: Mapped[str] = mapped_column(String(50), nullable=False)
    trigger_entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    affected_entity_kind: Mapped[str] = mapped_column(String(50), nullable=False)
    affected_entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    severity: Mapped[str] = mapped_column(String(20), default='warning', nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default='open', nullable=False)
    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('users.user_id'), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
