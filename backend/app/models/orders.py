import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer,
    JSON, Numeric, String, Text, UniqueConstraint, Uuid
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, utcnow
from app.models.base import SoftDeleteMixin, TimestampMixin


class ClientPO(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'client_pos'
    __table_args__ = (
        Index('ix_client_pos_project', 'project_id'),
        CheckConstraint('current_revision_no >= 0', name='ck_client_pos_rev'),
    )
    client_po_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    po_no: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    internal_ref: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    po_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    fabricator_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('fabricators.fabricator_id'), nullable=True)
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('projects.project_id'), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='active', nullable=False)
    current_revision_no: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    project = relationship('Project')
    fabricator = relationship('Fabricator')
    client_po_lines = relationship('ClientPOLine', backref='client_po', cascade='all, delete-orphan')


class ClientPOLine(TimestampMixin, Base):
    __tablename__ = 'client_po_lines'
    __table_args__ = (
        UniqueConstraint('client_po_id', 'line_no', name='uq_client_po_lines_line'),
        CheckConstraint('qty > 0', name='ck_client_po_lines_qty'),
        CheckConstraint('length_mm IS NULL OR length_mm > 0', name='ck_client_po_lines_length'),
        CheckConstraint('rate_inr IS NULL OR rate_inr >= 0', name='ck_client_po_lines_rate'),
        CheckConstraint('gst_pct >= 0 AND gst_pct <= 100', name='ck_client_po_lines_gst'),
        Index('ix_client_po_lines_po', 'client_po_id'),
        Index('ix_client_po_lines_item', 'item_code'),
    )
    client_po_line_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    client_po_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('client_pos.client_po_id', ondelete='CASCADE'), nullable=False)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False)
    item_kind: Mapped[str] = mapped_column(String(30), default='profile', nullable=False)
    item_code: Mapped[str] = mapped_column(String(100), nullable=False)
    item_ref_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    finish_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('finishes.finish_id'), nullable=True)
    qty: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    length_mm: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    uom: Mapped[str] = mapped_column(String(20), nullable=False)
    rate_inr: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    gst_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal('18'), nullable=False)
    state_code: Mapped[str | None] = mapped_column(String(2), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='active', nullable=False)
    finish = relationship('Finish')


class VendorPO(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'vendor_pos'
    __table_args__ = (
        Index('ix_vendor_pos_project', 'project_id'),
        Index('ix_vendor_pos_vendor', 'vendor_id'),
        CheckConstraint('current_revision_no >= 0', name='ck_vendor_pos_rev'),
    )
    vendor_po_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    po_no: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    po_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    vendor_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('vendors.vendor_id'), nullable=False)
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('projects.project_id'), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='draft', nullable=False)
    current_revision_no: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    project = relationship('Project')
    vendor = relationship('Vendor')
    vendor_po_lines = relationship('VendorPOLine', backref='vendor_po', cascade='all, delete-orphan')


class VendorPOLine(TimestampMixin, Base):
    __tablename__ = 'vendor_po_lines'
    __table_args__ = (
        UniqueConstraint('vendor_po_id', 'line_no', name='uq_vendor_po_lines_line'),
        CheckConstraint('qty > 0', name='ck_vendor_po_lines_qty'),
        CheckConstraint('length_mm IS NULL OR length_mm > 0', name='ck_vendor_po_lines_length'),
        CheckConstraint('rate_inr IS NULL OR rate_inr >= 0', name='ck_vendor_po_lines_rate'),
        CheckConstraint('gst_pct >= 0 AND gst_pct <= 100', name='ck_vendor_po_lines_gst'),
        Index('ix_vendor_po_lines_po', 'vendor_po_id'),
        Index('ix_vendor_po_lines_item', 'item_code'),
    )
    vendor_po_line_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    vendor_po_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('vendor_pos.vendor_po_id', ondelete='CASCADE'), nullable=False)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False)
    item_kind: Mapped[str] = mapped_column(String(30), default='profile', nullable=False)
    item_code: Mapped[str] = mapped_column(String(100), nullable=False)
    item_ref_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    service_item_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('service_items.service_item_id'), nullable=True)
    finish_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('finishes.finish_id'), nullable=True)
    qty: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    length_mm: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    uom: Mapped[str] = mapped_column(String(20), nullable=False)
    rate_inr: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    gst_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal('18'), nullable=False)
    state_code: Mapped[str | None] = mapped_column(String(2), nullable=True)
    parent_line_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('vendor_po_lines.vendor_po_line_id'), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='open', nullable=False)
    finish = relationship('Finish')
    parent_line = relationship('VendorPOLine', remote_side=[vendor_po_line_id])


class BOMLine(TimestampMixin, Base):
    __tablename__ = 'bom_lines'
    __table_args__ = (
        CheckConstraint('qty > 0', name='ck_bom_lines_qty'),
        Index('ix_bom_lines_project', 'project_id'),
        Index('ix_bom_lines_client_line', 'source_client_po_line_id'),
    )
    bom_line_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('projects.project_id'), nullable=False)
    source_client_po_line_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('client_po_lines.client_po_line_id'), nullable=True)
    item_kind: Mapped[str] = mapped_column(String(30), default='profile', nullable=False)
    item_code: Mapped[str] = mapped_column(String(100), nullable=False)
    item_ref_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    finish_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('finishes.finish_id'), nullable=True)
    qty: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    length_mm: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    wastage_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal('0'), nullable=False)
    derived_qty: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    source: Mapped[str] = mapped_column(String(30), default='manual', nullable=False)
    status: Mapped[str] = mapped_column(String(30), default='draft', nullable=False)


class POLineAllocation(TimestampMixin, Base):
    __tablename__ = 'po_line_allocations'
    __table_args__ = (
        UniqueConstraint('vendor_po_line_id', 'client_po_line_id', name='uq_po_alloc_pair'),
        CheckConstraint('allocated_qty >= 0', name='ck_po_alloc_qty'),
        CheckConstraint('allocated_length_mm IS NULL OR allocated_length_mm >= 0', name='ck_po_alloc_length'),
        Index('ix_po_alloc_client', 'client_po_line_id'),
        Index('ix_po_alloc_vendor', 'vendor_po_line_id'),
    )
    allocation_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    vendor_po_line_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('vendor_po_lines.vendor_po_line_id', ondelete='CASCADE'), nullable=False)
    client_po_line_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('client_po_lines.client_po_line_id', ondelete='CASCADE'), nullable=False)
    allocated_qty: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    allocated_length_mm: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    vendor_po_line = relationship('VendorPOLine')
    client_po_line = relationship('ClientPOLine')


class PORevision(Base):
    __tablename__ = 'po_revisions'
    __table_args__ = (
        UniqueConstraint('po_kind', 'client_po_id', 'vendor_po_id', 'revision_no', name='uq_po_revision_no'),
        CheckConstraint("po_kind in ('client', 'vendor')", name='ck_po_revision_kind'),
        CheckConstraint("(po_kind = 'client' AND client_po_id IS NOT NULL AND vendor_po_id IS NULL) OR (po_kind = 'vendor' AND vendor_po_id IS NOT NULL AND client_po_id IS NULL)", name='ck_po_revision_target'),
        CheckConstraint('revision_no > 0', name='ck_po_revision_number'),
        Index('ix_po_rev_client', 'client_po_id'),
        Index('ix_po_rev_vendor', 'vendor_po_id'),
    )
    po_revision_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    po_kind: Mapped[str] = mapped_column(String(20), nullable=False)
    client_po_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('client_pos.client_po_id'), nullable=True)
    vendor_po_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('vendor_pos.vendor_po_id'), nullable=True)
    revision_no: Mapped[int] = mapped_column(Integer, nullable=False)
    revised_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    revised_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('users.user_id'), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    before_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    after_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='applied', nullable=False)
    approval_status: Mapped[str] = mapped_column(String(30), default='pending', nullable=False)
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('users.user_id'), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Delivery(TimestampMixin, Base):
    __tablename__ = 'deliveries'
    __table_args__ = (
        CheckConstraint("status in ('planned', 'partial', 'delivered', 'cancelled')", name='ck_deliveries_status'),
        Index('ix_deliveries_vpo', 'vendor_po_id'),
        Index('ix_deliveries_project', 'project_id'),
    )
    delivery_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    delivery_ref: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    vendor_po_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('vendor_pos.vendor_po_id'), nullable=True)
    vendor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('vendors.vendor_id'), nullable=True)
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('projects.project_id'), nullable=True)
    delivery_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='planned', nullable=False)
    challan_ref: Mapped[str | None] = mapped_column(String(100), nullable=True)
    lr_vehicle_no: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class DeliveryLine(TimestampMixin, Base):
    __tablename__ = 'delivery_lines'
    __table_args__ = (
        CheckConstraint('delivered_qty > 0', name='ck_delivery_lines_qty'),
        Index('ix_delivery_lines_delivery', 'delivery_id'),
        Index('ix_delivery_lines_vpo_line', 'vendor_po_line_id'),
    )
    delivery_line_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    delivery_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('deliveries.delivery_id', ondelete='CASCADE'), nullable=False)
    vendor_po_line_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('vendor_po_lines.vendor_po_line_id'), nullable=False)
    delivered_qty: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    delivered_length_mm: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
