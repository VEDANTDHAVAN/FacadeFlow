import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer,
    Numeric, String, Text, UniqueConstraint, Uuid
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, utcnow
from app.models.base import SoftDeleteMixin, TimestampMixin


class System(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'systems'
    system_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    system_code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class Finish(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'finishes'
    __table_args__ = (
        CheckConstraint("type in ('powder', 'anodised')", name='ck_finishes_type'),
    )
    finish_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    finish_code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    type: Mapped[str] = mapped_column(String(30), nullable=False)
    ral_or_spec: Mapped[str | None] = mapped_column(String(150), nullable=True)
    gloss: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class ServiceItem(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'service_items'
    __table_args__ = (
        CheckConstraint("unit in ('kg', 'm', 'pcs', 'roll', 'sqm')", name='ck_service_items_unit'),
    )
    service_item_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    service_code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class Vendor(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'vendors'
    __table_args__ = (
        CheckConstraint("category in ('extrusion', 'powder_coating', 'gasket', 'thermal_break')", name='ck_vendors_category'),
        CheckConstraint('lead_time_days >= 0', name='ck_vendors_lead_time'),
        Index('ix_vendors_category', 'category'),
    )
    vendor_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    vendor_code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    gstin: Mapped[str | None] = mapped_column(String(20), nullable=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    contact_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(80), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    payment_terms: Mapped[str | None] = mapped_column(String(150), nullable=True)
    lead_time_days: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Profile(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'profiles'
    __table_args__ = (
        CheckConstraint('weight_kg_per_m > 0', name='ck_profiles_weight'),
        CheckConstraint('std_length_mm > 0', name='ck_profiles_length'),
        Index('ix_profiles_system', 'system_id'),
    )
    profile_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    die_no: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    system_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('systems.system_id'), nullable=False)
    weight_kg_per_m: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    std_length_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    area_m2_per_m: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    vendor_default_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('vendors.vendor_id'), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    system: Mapped['System'] = relationship('System')
    vendor_default: Mapped['Vendor | None'] = relationship('Vendor')
    allowed_finishes: Mapped[list['Finish']] = relationship(
        'Finish', secondary='profile_allowed_finishes', back_populates='profiles'
    )


class ProfileAllowedFinish(Base):
    __tablename__ = 'profile_allowed_finishes'
    profile_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('profiles.profile_id', ondelete='CASCADE'), primary_key=True)
    finish_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('finishes.finish_id', ondelete='CASCADE'), primary_key=True)


class Gasket(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'gaskets'
    __table_args__ = (
        CheckConstraint("unit in ('kg', 'm', 'pcs', 'roll', 'sqm')", name='ck_gaskets_unit'),
        CheckConstraint('std_length_m > 0', name='ck_gaskets_length'),
        Index('ix_gaskets_system', 'system_id'),
    )
    gasket_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    item_code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    system_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('systems.system_id'), nullable=False)
    material: Mapped[str | None] = mapped_column(String(100), nullable=True)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    std_length_m: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    system: Mapped['System'] = relationship('System')


class ThermalBreak(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'thermal_breaks'
    __table_args__ = (
        CheckConstraint('width_mm > 0', name='ck_thermal_width'),
        CheckConstraint('std_length_mm > 0', name='ck_thermal_length'),
        Index('ix_thermal_system', 'system_id'),
    )
    thermal_break_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    item_code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    system_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('systems.system_id'), nullable=False)
    material: Mapped[str | None] = mapped_column(String(100), nullable=True)
    width_mm: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    std_length_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    system: Mapped['System'] = relationship('System')


class VendorRate(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'vendor_rates'
    __table_args__ = (
        CheckConstraint('rate_inr >= 0', name='ck_vendor_rates_rate'),
        CheckConstraint("unit in ('kg', 'm', 'pcs', 'roll', 'sqm')", name='ck_vendor_rates_unit'),
        CheckConstraint('valid_to is null or valid_to >= valid_from', name='ck_vendor_rates_dates'),
        CheckConstraint("item_kind in ('profile', 'gasket', 'thermal_break', 'service')", name='ck_vendor_rates_kind'),
        Index('ix_vendor_rates_lookup', 'vendor_id', 'item_code', 'finish_id', 'valid_from'),
    )
    vendor_rate_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    vendor_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('vendors.vendor_id', ondelete='CASCADE'), nullable=False)
    item_kind: Mapped[str] = mapped_column(String(30), nullable=False, default='profile')
    item_code: Mapped[str] = mapped_column(String(100), nullable=False)
    item_ref_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    service_item_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('service_items.service_item_id'), nullable=True)
    finish_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('finishes.finish_id'), nullable=True)
    rate_inr: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    source: Mapped[str] = mapped_column(String(30), default='import', nullable=False)
    vendor: Mapped['Vendor'] = relationship('Vendor')
    finish: Mapped['Finish | None'] = relationship('Finish')


class Fabricator(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'fabricators'
    fabricator_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    gstin: Mapped[str | None] = mapped_column(String(20), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    contact_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(80), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)


class Project(TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = 'projects'
    __table_args__ = (
        Index('ix_projects_fabricator', 'fabricator_id'),
        Index('ix_projects_status', 'status'),
    )
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    project_ref: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    fabricator_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey('fabricators.fabricator_id'), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default='active', nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    fabricator: Mapped['Fabricator | None'] = relationship('Fabricator')


Finish.profiles = relationship('Profile', secondary='profile_allowed_finishes', back_populates='allowed_finishes')
