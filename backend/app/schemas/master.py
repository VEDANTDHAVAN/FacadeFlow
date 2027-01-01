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
    project_ref: Optional[str] = None
    fabricator_name: str
    name: str
    status: str = 'active'
    start_date: Optional[date] = None
    notes: Optional[str] = None


class ProjectOut(ProjectIn):
    project_id: uuid.UUID
    class Config:
        from_attributes = True
