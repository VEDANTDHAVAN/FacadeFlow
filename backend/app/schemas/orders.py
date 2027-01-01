from datetime import date
from decimal import Decimal
from typing import Literal
import uuid

from pydantic import BaseModel, Field


class ClientPOLineIn(BaseModel):
    line_no: int | None = Field(default=None, ge=1)
    item_kind: Literal['profile', 'gasket', 'thermal_break'] = 'profile'
    item_code: str = Field(min_length=1)
    finish_code: str | None = None
    qty: Decimal = Field(gt=0)
    length_mm: Decimal | None = Field(default=None, gt=0)
    unit: str = Field(min_length=1, max_length=20)
    rate: Decimal | None = Field(default=None, ge=0)
    gst_pct: Decimal = Field(default=Decimal('18'), ge=0, le=100)
    state_code: str | None = Field(default=None, min_length=2, max_length=2)
    notes: str | None = None
    status: Literal['active', 'cancelled'] = 'active'


class ClientPOIn(BaseModel):
    po_no: str = Field(min_length=1, max_length=100)
    po_date: date | None = None
    project_id: uuid.UUID
    notes: str | None = None
    lines: list[ClientPOLineIn] = Field(min_length=1)


class POStatusIn(BaseModel):
    status: Literal['draft', 'confirmed', 'in_progress', 'completed', 'cancelled']


class VendorPOLineIn(BaseModel):
    line_no: int | None = Field(default=None, ge=1)
    line_type: Literal['material', 'service'] = 'material'
    item_kind: Literal['profile', 'gasket', 'thermal_break', 'service'] = 'profile'
    item_code: str = Field(min_length=1)
    finish_code: str | None = None
    qty: Decimal = Field(gt=0)
    length_mm: Decimal | None = Field(default=None, gt=0)
    unit: str = Field(min_length=1, max_length=20)
    rate: Decimal | None = Field(default=None, ge=0)
    gst_pct: Decimal = Field(default=Decimal('18'), ge=0, le=100)
    state_code: str | None = Field(default=None, min_length=2, max_length=2)
    parent_line_id: uuid.UUID | None = None
    parent_line_no: int | None = Field(default=None, ge=1)
    notes: str | None = None
    status: Literal['open', 'cancelled'] = 'open'


class VendorPOIn(BaseModel):
    vendor_code: str = Field(min_length=1)
    project_id: uuid.UUID
    po_date: date | None = None
    notes: str | None = None
    lines: list[VendorPOLineIn] = Field(min_length=1)


class AllocationIn(BaseModel):
    vendor_po_line_id: uuid.UUID
    client_po_line_id: uuid.UUID
    qty_allocated: Decimal = Field(gt=0)
    allocated_length_mm: Decimal | None = Field(default=None, gt=0)
    note: str | None = None


class AutoAllocateIn(BaseModel):
    client_po_id: uuid.UUID


class DeliveryLineIn(BaseModel):
    vendor_po_line_id: uuid.UUID
    delivered_qty: Decimal = Field(gt=0)
    delivered_length_mm: Decimal | None = Field(default=None, gt=0)
    remarks: str | None = None


class DeliveryIn(BaseModel):
    delivery_ref: str = Field(min_length=1, max_length=100)
    vendor_po_id: uuid.UUID
    delivery_date: date
    lr_vehicle_no: str | None = None
    challan_ref: str | None = None
    notes: str | None = None
    lines: list[DeliveryLineIn] = Field(min_length=1)


class BOMLineIn(BaseModel):
    item_code: str = Field(min_length=1)
    finish_code: str | None = None
    qty: Decimal = Field(gt=0)
    length_mm: Decimal | None = Field(default=None, gt=0)
    wastage_pct: Decimal = Field(default=Decimal('0'), ge=0, le=100)
    source_client_po_line_id: uuid.UUID | None = None


class RevisionIn(BaseModel):
    reason: str = Field(min_length=1)
    lines: list[ClientPOLineIn] = Field(min_length=1)


class VendorRevisionIn(BaseModel):
    reason: str = Field(min_length=1)
    lines: list[VendorPOLineIn] = Field(min_length=1)
