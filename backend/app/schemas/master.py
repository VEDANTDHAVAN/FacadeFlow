from datetime import date
from decimal import Decimal
from typing import Optional
import uuid
from pydantic import BaseModel, Field


class Page(BaseModel):
    items: list
    total: int
    page: int
    page_size: int


class SystemIn(BaseModel):
    system_code: str
    name: str
    notes: Optional[str] = None


class SystemOut(SystemIn):
    system_id: uuid.UUID
    class Config:
        from_attributes = True


class FinishIn(BaseModel):
    finish_code: str
    type: str
    ral_or_spec: Optional[str] = None
    gloss: Optional[str] = None
    notes: Optional[str] = None


class FinishOut(FinishIn):
    finish_id: uuid.UUID
    class Config:
        from_attributes = True


class ServiceItemIn(BaseModel):
    service_code: str
    name: str
    category: str
    unit: str
    is_active: bool = True
    notes: Optional[str] = None


class ServiceItemOut(ServiceItemIn):
    service_item_id: uuid.UUID
    class Config:
        from_attributes = True


class VendorIn(BaseModel):
    vendor_code: str
    name: str
    gstin: Optional[str] = None
    category: str
    city: Optional[str] = None
    contact_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    payment_terms: Optional[str] = None
    lead_time_days: Optional[int] = None


class VendorOut(VendorIn):
    vendor_id: uuid.UUID
    class Config:
        from_attributes = True


class ProfileIn(BaseModel):
    die_no: str
    description: Optional[str] = None
    system_code: str
    weight_kg_per_m: Decimal
    std_length_mm: int
    area_m2_per_m: Optional[Decimal] = None
    allowed_finish_codes: list[str] = Field(default_factory=list)
    vendor_default_code: Optional[str] = None
    notes: Optional[str] = None


class ProfileOut(BaseModel):
    profile_id: uuid.UUID
    die_no: str
    description: Optional[str] = None
    system_code: str
    weight_kg_per_m: Decimal
    std_length_mm: int
    area_m2_per_m: Optional[Decimal] = None
    allowed_finish_codes: list[str]
    vendor_default_code: Optional[str] = None
    notes: Optional[str] = None


class GasketIn(BaseModel):
    item_code: str
    description: Optional[str] = None
    system_code: str
    material: Optional[str] = None
    unit: str
    std_length_m: Decimal


class GasketOut(GasketIn):
    gasket_id: uuid.UUID
    class Config:
        from_attributes = True


class ThermalBreakIn(BaseModel):
    item_code: str
    description: Optional[str] = None
    system_code: str
    material: Optional[str] = None
    width_mm: Decimal
    std_length_mm: int


class ThermalBreakOut(ThermalBreakIn):
    thermal_break_id: uuid.UUID
    class Config:
        from_attributes = True


class VendorRateIn(BaseModel):
    vendor_code: str
    item_code: str
    finish_code: Optional[str] = None
    rate_inr: Decimal
    unit: str
    valid_from: date
    valid_to: Optional[date] = None


class VendorRateOut(VendorRateIn):
    vendor_rate_id: uuid.UUID
    class Config:
        from_attributes = True


class FabricatorIn(BaseModel):
    name: str
    gstin: Optional[str] = None
    city: Optional[str] = None
    contact_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None


class FabricatorOut(FabricatorIn):
    fabricator_id: uuid.UUID
    class Config:
        from_attributes = True


class ProjectIn(BaseModel):
<<<<<<< HEAD
    project_ref: Optional[str] = None
    fabricator_name: str
=======
    project_ref: Optional[str] = None  # auto-generated FO-YY-NNN if not provided
    fabricator_name: Optional[str] = None
>>>>>>> 97c5127 (feat: Stage 2 - order chain, traceability, allocations, revisions, deliveries)
    name: str
    status: str = 'active'
    start_date: Optional[date] = None
    notes: Optional[str] = None


class ProjectOut(ProjectIn):
    project_id: uuid.UUID
    class Config:
        from_attributes = True


# ---- Client PO schemas ----

class ClientPOLineIn(BaseModel):
    line_no: int
    item_kind: str = 'profile'
    item_code: str
    finish_code: Optional[str] = None
    qty: Decimal
    length_mm: Optional[Decimal] = None
    uom: str = 'mm'
    rate_inr: Optional[Decimal] = None
    gst_pct: Optional[Decimal] = Decimal('18')
    state_code: Optional[str] = None
    notes: Optional[str] = None
    status: str = 'active'


class ClientPOLineOut(ClientPOLineIn):
    client_po_line_id: uuid.UUID
    client_po_id: uuid.UUID
    class Config:
        from_attributes = True


class ClientPOIn(BaseModel):
    po_no: str
    po_date: Optional[date] = None
    fabricator_name: Optional[str] = None
    project_ref: Optional[str] = None
    internal_ref: Optional[str] = None
    status: str = 'draft'
    notes: Optional[str] = None
    lines: list[ClientPOLineIn] = Field(default_factory=list)


class ClientPOOut(BaseModel):
    client_po_id: uuid.UUID
    po_no: str
    po_date: Optional[date] = None
    fabricator_name: Optional[str] = None
    project_ref: Optional[str] = None
    internal_ref: Optional[str] = None
    status: str
    current_revision_no: int
    notes: Optional[str] = None
    lines: list[ClientPOLineOut] = []
    class Config:
        from_attributes = True


class ClientPOStatusTransition(BaseModel):
    status: str
    reason: Optional[str] = None
