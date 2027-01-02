from datetime import date, datetime
from decimal import Decimal
from typing import Any
import uuid

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.master import (
    Fabricator, Finish, Gasket, Profile, Project, ServiceItem, System,
    ThermalBreak, Vendor, VendorRate,
)
from app.models.platform import AuditLog


def _json_safe(value: Any) -> Any:
    """Make audit payloads JSON-serializable (Decimal/UUID/datetime are not natively)."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


def audit(db: Session, entity_type: str, entity_id, action: str, actor_id, before=None, after=None):
    db.add(AuditLog(entity_type=entity_type, entity_id=str(entity_id), action=action,
                    actor_user_id=actor_id, before_json=_json_safe(before), after_json=_json_safe(after)))


def paginate(query, db: Session, page: int, page_size: int):
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(query.offset((page - 1) * page_size).limit(page_size)).all()
    return items, total


def _get_system_by_code(db: Session, code: str) -> System:
    obj = db.scalar(select(System).where(System.system_code == code, System.is_deleted == False))  # noqa: E712
    if not obj:
        raise HTTPException(400, f'Unknown system_code: {code}')
    return obj


def _get_vendor_by_code(db: Session, code: str) -> Vendor:
    obj = db.scalar(select(Vendor).where(Vendor.vendor_code == code, Vendor.is_deleted == False))  # noqa: E712
    if not obj:
        raise HTTPException(400, f'Unknown vendor_code: {code}')
    return obj


def _get_finish_by_code(db: Session, code: str) -> Finish:
    obj = db.scalar(select(Finish).where(Finish.finish_code == code, Finish.is_deleted == False))  # noqa: E712
    if not obj:
        raise HTTPException(400, f'Unknown finish_code: {code}')
    return obj


def _get_fabricator_by_name(db: Session, name: str) -> Fabricator:
    obj = db.scalar(select(Fabricator).where(Fabricator.name == name, Fabricator.is_deleted == False))  # noqa: E712
    if not obj:
        raise HTTPException(400, f'Unknown fabricator: {name}')
    return obj


def _unique_code(db: Session, model, field, code, exclude_obj=None):
    stmt = select(model).where(field == code)
    if exclude_obj is not None:
        stmt = stmt.where(model.__mapper__.primary_key[0] != exclude_obj)
    if db.scalar(stmt):
        raise HTTPException(409, f'{field.key} already exists')


def _commit(db: Session):
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, 'Unique or constraint violation') from exc


# ---- Systems ----
def list_systems(db, q, page, page_size):
    stmt = select(System).where(System.is_deleted == False)  # noqa: E712
    if q:
        like = f'%{q}%'
        stmt = stmt.where(or_(System.system_code.ilike(like), System.name.ilike(like)))
    stmt = stmt.order_by(System.system_code)
    return paginate(stmt, db, page, page_size)


def create_system(db, data, actor_id):
    if db.scalar(select(System).where(System.system_code == data.system_code)):
        raise HTTPException(409, 'system_code already exists')
    obj = System(**data.model_dump())
    db.add(obj)
    db.flush()
    audit(db, 'systems', obj.system_id, 'create', actor_id, None, data.model_dump())
    db.commit()
    db.refresh(obj)
    return obj


def update_system(db, system_id, data, actor_id):
    obj = db.get(System, system_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'System not found')
    _unique_code(db, System, System.system_code, data.system_code, exclude_obj=system_id)
    before = {'system_code': obj.system_code, 'name': obj.name, 'notes': obj.notes}
    for k, v in data.model_dump().items():
        setattr(obj, k, v)
    audit(db, 'systems', obj.system_id, 'update', actor_id, before, data.model_dump())
    _commit(db)
    db.refresh(obj)
    return obj


def soft_delete_system(db, system_id, actor_id):
    obj = db.get(System, system_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'System not found')
    obj.is_deleted = True
    from app.core.db import utcnow
    obj.deleted_at = utcnow()
    audit(db, 'systems', obj.system_id, 'delete', actor_id, {'system_code': obj.system_code}, None)
    db.commit()


# ---- Finishes ----
def list_finishes(db, q, page, page_size):
    stmt = select(Finish).where(Finish.is_deleted == False)  # noqa: E712
    if q:
        like = f'%{q}%'
        stmt = stmt.where(or_(Finish.finish_code.ilike(like), Finish.ral_or_spec.ilike(like)))
    stmt = stmt.order_by(Finish.finish_code)
    return paginate(stmt, db, page, page_size)


def create_finish(db, data, actor_id):
    if db.scalar(select(Finish).where(Finish.finish_code == data.finish_code)):
        raise HTTPException(409, 'finish_code already exists')
    obj = Finish(**data.model_dump())
    db.add(obj)
    db.flush()
    audit(db, 'finishes', obj.finish_id, 'create', actor_id, None, data.model_dump())
    db.commit()
    db.refresh(obj)
    return obj


def update_finish(db, finish_id, data, actor_id):
    obj = db.get(Finish, finish_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Finish not found')
    _unique_code(db, Finish, Finish.finish_code, data.finish_code, exclude_obj=finish_id)
    before = {'finish_code': obj.finish_code, 'type': obj.type}
    for k, v in data.model_dump().items():
        setattr(obj, k, v)
    audit(db, 'finishes', obj.finish_id, 'update', actor_id, before, data.model_dump())
    _commit(db)
    db.refresh(obj)
    return obj


def soft_delete_finish(db, finish_id, actor_id):
    obj = db.get(Finish, finish_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Finish not found')
    obj.is_deleted = True
    from app.core.db import utcnow
    obj.deleted_at = utcnow()
    audit(db, 'finishes', obj.finish_id, 'delete', actor_id, {'finish_code': obj.finish_code}, None)
    db.commit()


# ---- Service Items ----
def list_service_items(db, q, page, page_size):
    stmt = select(ServiceItem).where(ServiceItem.is_deleted == False)  # noqa: E712
    if q:
        like = f'%{q}%'
        stmt = stmt.where(or_(ServiceItem.service_code.ilike(like), ServiceItem.name.ilike(like)))
    stmt = stmt.order_by(ServiceItem.service_code)
    return paginate(stmt, db, page, page_size)


def create_service_item(db, data, actor_id):
    if db.scalar(select(ServiceItem).where(ServiceItem.service_code == data.service_code)):
        raise HTTPException(409, 'service_code already exists')
    obj = ServiceItem(**data.model_dump())
    db.add(obj)
    db.flush()
    audit(db, 'service_items', obj.service_item_id, 'create', actor_id, None, data.model_dump())
    db.commit()
    db.refresh(obj)
    return obj


def update_service_item(db, item_id, data, actor_id):
    obj = db.get(ServiceItem, item_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Service item not found')
    _unique_code(db, ServiceItem, ServiceItem.service_code, data.service_code, exclude_obj=item_id)
    for k, v in data.model_dump().items():
        setattr(obj, k, v)
    audit(db, 'service_items', obj.service_item_id, 'update', actor_id, None, data.model_dump())
    _commit(db)
    db.refresh(obj)
    return obj


def soft_delete_service_item(db, item_id, actor_id):
    obj = db.get(ServiceItem, item_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Service item not found')
    obj.is_deleted = True
    from app.core.db import utcnow
    obj.deleted_at = utcnow()
    audit(db, 'service_items', obj.service_item_id, 'delete', actor_id, {'service_code': obj.service_code}, None)
    db.commit()


# ---- Vendors ----
def list_vendors(db, q, category, page, page_size):
    stmt = select(Vendor).where(Vendor.is_deleted == False)  # noqa: E712
    if q:
        like = f'%{q}%'
        stmt = stmt.where(or_(Vendor.vendor_code.ilike(like), Vendor.name.ilike(like), Vendor.city.ilike(like)))
    if category:
        stmt = stmt.where(Vendor.category == category)
    stmt = stmt.order_by(Vendor.vendor_code)
    return paginate(stmt, db, page, page_size)


def create_vendor(db, data, actor_id):
    if db.scalar(select(Vendor).where(Vendor.vendor_code == data.vendor_code)):
        raise HTTPException(409, 'vendor_code already exists')
    obj = Vendor(**data.model_dump())
    db.add(obj)
    db.flush()
    audit(db, 'vendors', obj.vendor_id, 'create', actor_id, None, data.model_dump())
    db.commit()
    db.refresh(obj)
    return obj


def update_vendor(db, vendor_id, data, actor_id):
    obj = db.get(Vendor, vendor_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Vendor not found')
    _unique_code(db, Vendor, Vendor.vendor_code, data.vendor_code, exclude_obj=vendor_id)
    for k, v in data.model_dump().items():
        setattr(obj, k, v)
    audit(db, 'vendors', obj.vendor_id, 'update', actor_id, None, data.model_dump())
    _commit(db)
    db.refresh(obj)
    return obj


def soft_delete_vendor(db, vendor_id, actor_id):
    obj = db.get(Vendor, vendor_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Vendor not found')
    obj.is_deleted = True
    from app.core.db import utcnow
    obj.deleted_at = utcnow()
    audit(db, 'vendors', obj.vendor_id, 'delete', actor_id, {'vendor_code': obj.vendor_code}, None)
    db.commit()


# ---- Profiles ----
def _profile_to_dict(obj: Profile):
    return {
        'profile_id': str(obj.profile_id),
        'die_no': obj.die_no,
        'description': obj.description,
        'system_code': obj.system.system_code if obj.system else None,
        'weight_kg_per_m': obj.weight_kg_per_m,
        'std_length_mm': obj.std_length_mm,
        'area_m2_per_m': obj.area_m2_per_m,
        'allowed_finish_codes': [f.finish_code for f in obj.allowed_finishes],
        'vendor_default_code': obj.vendor_default.vendor_code if obj.vendor_default else None,
        'notes': obj.notes,
    }


def list_profiles(db, q, system_code, page, page_size):
    stmt = select(Profile).where(Profile.is_deleted == False)  # noqa: E712
    if q:
        like = f'%{q}%'
        stmt = stmt.where(or_(Profile.die_no.ilike(like), Profile.description.ilike(like)))
    if system_code:
        stmt = stmt.join(System, Profile.system_id == System.system_id).where(System.system_code == system_code)
    stmt = stmt.order_by(Profile.die_no)
    return paginate(stmt, db, page, page_size)


def create_profile(db, data, actor_id):
    if db.scalar(select(Profile).where(Profile.die_no == data.die_no)):
        raise HTTPException(409, 'die_no already exists')
    system = _get_system_by_code(db, data.system_code)
    vendor = _get_vendor_by_code(db, data.vendor_default_code) if data.vendor_default_code else None
    finishes = [_get_finish_by_code(db, c) for c in data.allowed_finish_codes]
    obj = Profile(die_no=data.die_no, description=data.description, system_id=system.system_id,
                  weight_kg_per_m=data.weight_kg_per_m, std_length_mm=data.std_length_mm,
                  area_m2_per_m=data.area_m2_per_m,
                  vendor_default_id=vendor.vendor_id if vendor else None, notes=data.notes)
    obj.allowed_finishes = finishes
    db.add(obj)
    db.flush()
    audit(db, 'profiles', obj.profile_id, 'create', actor_id, None, _profile_to_dict(obj))
    db.commit()
    db.refresh(obj)
    return obj


def update_profile(db, profile_id, data, actor_id):
    obj = db.get(Profile, profile_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Profile not found')
    _unique_code(db, Profile, Profile.die_no, data.die_no, exclude_obj=profile_id)
    system = _get_system_by_code(db, data.system_code)
    vendor = _get_vendor_by_code(db, data.vendor_default_code) if data.vendor_default_code else None
    finishes = [_get_finish_by_code(db, c) for c in data.allowed_finish_codes]
    before = _profile_to_dict(obj)
    obj.die_no = data.die_no
    obj.description = data.description
    obj.system_id = system.system_id
    obj.weight_kg_per_m = data.weight_kg_per_m
    obj.std_length_mm = data.std_length_mm
    obj.area_m2_per_m = data.area_m2_per_m
    obj.vendor_default_id = vendor.vendor_id if vendor else None
    obj.notes = data.notes
    obj.allowed_finishes = finishes
    audit(db, 'profiles', obj.profile_id, 'update', actor_id, before, _profile_to_dict(obj))
    _commit(db)
    db.refresh(obj)
    return obj


def soft_delete_profile(db, profile_id, actor_id):
    obj = db.get(Profile, profile_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Profile not found')
    obj.is_deleted = True
    from app.core.db import utcnow
    obj.deleted_at = utcnow()
    audit(db, 'profiles', obj.profile_id, 'delete', actor_id, {'die_no': obj.die_no}, None)
    db.commit()


# ---- Gaskets ----
def _gasket_to_dict(obj: Gasket):
    return {'gasket_id': str(obj.gasket_id), 'item_code': obj.item_code, 'description': obj.description,
            'system_code': obj.system.system_code, 'material': obj.material, 'unit': obj.unit,
            'std_length_m': obj.std_length_m}


def list_gaskets(db, q, system_code, page, page_size):
    stmt = select(Gasket).where(Gasket.is_deleted == False)  # noqa: E712
    if q:
        like = f'%{q}%'
        stmt = stmt.where(or_(Gasket.item_code.ilike(like), Gasket.description.ilike(like)))
    if system_code:
        stmt = stmt.join(System, Gasket.system_id == System.system_id).where(System.system_code == system_code)
    stmt = stmt.order_by(Gasket.item_code)
    return paginate(stmt, db, page, page_size)


def create_gasket(db, data, actor_id):
    if db.scalar(select(Gasket).where(Gasket.item_code == data.item_code)):
        raise HTTPException(409, 'item_code already exists')
    system = _get_system_by_code(db, data.system_code)
    obj = Gasket(item_code=data.item_code, description=data.description, system_id=system.system_id,
                 material=data.material, unit=data.unit, std_length_m=data.std_length_m)
    db.add(obj)
    db.flush()
    audit(db, 'gaskets', obj.gasket_id, 'create', actor_id, None, _gasket_to_dict(obj))
    db.commit()
    db.refresh(obj)
    return obj


def update_gasket(db, gasket_id, data, actor_id):
    obj = db.get(Gasket, gasket_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Gasket not found')
    _unique_code(db, Gasket, Gasket.item_code, data.item_code, exclude_obj=gasket_id)
    system = _get_system_by_code(db, data.system_code)
    before = _gasket_to_dict(obj)
    obj.item_code = data.item_code
    obj.description = data.description
    obj.system_id = system.system_id
    obj.material = data.material
    obj.unit = data.unit
    obj.std_length_m = data.std_length_m
    audit(db, 'gaskets', obj.gasket_id, 'update', actor_id, before, _gasket_to_dict(obj))
    _commit(db)
    db.refresh(obj)
    return obj


def soft_delete_gasket(db, gasket_id, actor_id):
    obj = db.get(Gasket, gasket_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Gasket not found')
    obj.is_deleted = True
    from app.core.db import utcnow
    obj.deleted_at = utcnow()
    audit(db, 'gaskets', obj.gasket_id, 'delete', actor_id, {'item_code': obj.item_code}, None)
    db.commit()


# ---- Thermal breaks ----
def _thermal_to_dict(obj: ThermalBreak):
    return {'thermal_break_id': str(obj.thermal_break_id), 'item_code': obj.item_code, 'description': obj.description,
            'system_code': obj.system.system_code, 'material': obj.material, 'width_mm': obj.width_mm,
            'std_length_mm': obj.std_length_mm}


def list_thermal_breaks(db, q, system_code, page, page_size):
    stmt = select(ThermalBreak).where(ThermalBreak.is_deleted == False)  # noqa: E712
    if q:
        like = f'%{q}%'
        stmt = stmt.where(or_(ThermalBreak.item_code.ilike(like), ThermalBreak.description.ilike(like)))
    if system_code:
        stmt = stmt.join(System, ThermalBreak.system_id == System.system_id).where(System.system_code == system_code)
    stmt = stmt.order_by(ThermalBreak.item_code)
    return paginate(stmt, db, page, page_size)


def create_thermal_break(db, data, actor_id):
    if db.scalar(select(ThermalBreak).where(ThermalBreak.item_code == data.item_code)):
        raise HTTPException(409, 'item_code already exists')
    system = _get_system_by_code(db, data.system_code)
    obj = ThermalBreak(item_code=data.item_code, description=data.description, system_id=system.system_id,
                       material=data.material, width_mm=data.width_mm, std_length_mm=data.std_length_mm)
    db.add(obj)
    db.flush()
    audit(db, 'thermal_breaks', obj.thermal_break_id, 'create', actor_id, None, _thermal_to_dict(obj))
    db.commit()
    db.refresh(obj)
    return obj


def update_thermal_break(db, tb_id, data, actor_id):
    obj = db.get(ThermalBreak, tb_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Thermal break not found')
    _unique_code(db, ThermalBreak, ThermalBreak.item_code, data.item_code, exclude_obj=tb_id)
    system = _get_system_by_code(db, data.system_code)
    before = _thermal_to_dict(obj)
    obj.item_code = data.item_code
    obj.description = data.description
    obj.system_id = system.system_id
    obj.material = data.material
    obj.width_mm = data.width_mm
    obj.std_length_mm = data.std_length_mm
    audit(db, 'thermal_breaks', obj.thermal_break_id, 'update', actor_id, before, _thermal_to_dict(obj))
    _commit(db)
    db.refresh(obj)
    return obj


def soft_delete_thermal_break(db, tb_id, actor_id):
    obj = db.get(ThermalBreak, tb_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Thermal break not found')
    obj.is_deleted = True
    from app.core.db import utcnow
    obj.deleted_at = utcnow()
    audit(db, 'thermal_breaks', obj.thermal_break_id, 'delete', actor_id, {'item_code': obj.item_code}, None)
    db.commit()


# ---- Vendor rates ----
def _rate_to_dict(obj: VendorRate):
    return {'vendor_rate_id': str(obj.vendor_rate_id), 'vendor_code': obj.vendor.vendor_code,
            'item_code': obj.item_code, 'finish_code': obj.finish.finish_code if obj.finish else None,
            'rate_inr': obj.rate_inr, 'unit': obj.unit, 'valid_from': obj.valid_from, 'valid_to': obj.valid_to}


def list_vendor_rates(db, q, vendor_code, item_code, page, page_size):
    stmt = select(VendorRate).where(VendorRate.is_deleted == False)  # noqa: E712
    if vendor_code:
        stmt = stmt.join(Vendor, VendorRate.vendor_id == Vendor.vendor_id).where(Vendor.vendor_code == vendor_code)
    if item_code:
        stmt = stmt.where(VendorRate.item_code == item_code)
    if q and not item_code:
        like = f'%{q}%'
        stmt = stmt.where(VendorRate.item_code.ilike(like))
    stmt = stmt.order_by(VendorRate.item_code, VendorRate.valid_from.desc())
    return paginate(stmt, db, page, page_size)


def _resolve_rate_item(db, item_code: str):
    profile = db.scalar(select(Profile).where(Profile.die_no == item_code, Profile.is_deleted == False))  # noqa: E712
    if profile:
        return 'profile', profile.profile_id, None
    gasket = db.scalar(select(Gasket).where(Gasket.item_code == item_code, Gasket.is_deleted == False))  # noqa: E712
    if gasket:
        return 'gasket', gasket.gasket_id, None
    thermal = db.scalar(select(ThermalBreak).where(ThermalBreak.item_code == item_code, ThermalBreak.is_deleted == False))  # noqa: E712
    if thermal:
        return 'thermal_break', thermal.thermal_break_id, None
    service = db.scalar(select(ServiceItem).where(ServiceItem.service_code == item_code, ServiceItem.is_deleted == False))  # noqa: E712
    if service:
        return 'service', service.service_item_id, service.service_item_id
    raise HTTPException(400, f'Unknown item_code: {item_code}')


def create_vendor_rate(db, data, actor_id):
    vendor = _get_vendor_by_code(db, data.vendor_code)
    finish = _get_finish_by_code(db, data.finish_code) if data.finish_code else None
    item_kind, item_ref_id, service_item_id = _resolve_rate_item(db, data.item_code)
    existing = db.scalar(select(VendorRate).where(
        VendorRate.vendor_id == vendor.vendor_id,
        VendorRate.item_code == data.item_code,
        VendorRate.finish_id == (finish.finish_id if finish else None),
        VendorRate.valid_from == data.valid_from,
    ))
    if existing and not existing.is_deleted:
        raise HTTPException(409, 'Vendor rate already exists for this key')
    payload = dict(vendor_id=vendor.vendor_id, item_kind=item_kind, item_code=data.item_code,
                   item_ref_id=item_ref_id, service_item_id=service_item_id,
                   finish_id=finish.finish_id if finish else None,
                   rate_inr=data.rate_inr, unit=data.unit, valid_from=data.valid_from, valid_to=data.valid_to)
    if existing:
        for k, v in payload.items():
            setattr(existing, k, v)
        existing.is_deleted = False
        existing.deleted_at = None
        obj = existing
    else:
        obj = VendorRate(**payload)
        db.add(obj)
    db.flush()
    audit(db, 'vendor_rates', obj.vendor_rate_id, 'create', actor_id, None, _rate_to_dict(obj))
    db.commit()
    db.refresh(obj)
    return obj


def update_vendor_rate(db, rate_id, data, actor_id):
    obj = db.get(VendorRate, rate_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Vendor rate not found')
    vendor = _get_vendor_by_code(db, data.vendor_code)
    finish = _get_finish_by_code(db, data.finish_code) if data.finish_code else None
    item_kind, item_ref_id, service_item_id = _resolve_rate_item(db, data.item_code)
    duplicate = db.scalar(select(VendorRate).where(
        VendorRate.vendor_id == vendor.vendor_id,
        VendorRate.item_code == data.item_code,
        VendorRate.finish_id == (finish.finish_id if finish else None),
        VendorRate.valid_from == data.valid_from,
        VendorRate.vendor_rate_id != rate_id,
        VendorRate.is_deleted == False,  # noqa: E712
    ))
    if duplicate:
        raise HTTPException(409, 'Vendor rate already exists for this key')
    before = _rate_to_dict(obj)
    obj.vendor_id = vendor.vendor_id
    obj.item_kind = item_kind
    obj.item_code = data.item_code
    obj.item_ref_id = item_ref_id
    obj.service_item_id = service_item_id
    obj.finish_id = finish.finish_id if finish else None
    obj.rate_inr = data.rate_inr
    obj.unit = data.unit
    obj.valid_from = data.valid_from
    obj.valid_to = data.valid_to
    audit(db, 'vendor_rates', obj.vendor_rate_id, 'update', actor_id, before, _rate_to_dict(obj))
    _commit(db)
    db.refresh(obj)
    return obj


def soft_delete_vendor_rate(db, rate_id, actor_id):
    obj = db.get(VendorRate, rate_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Vendor rate not found')
    obj.is_deleted = True
    from app.core.db import utcnow
    obj.deleted_at = utcnow()
    audit(db, 'vendor_rates', obj.vendor_rate_id, 'delete', actor_id, {'item_code': obj.item_code}, None)
    db.commit()


# ---- Fabricators ----
def list_fabricators(db, q, page, page_size):
    stmt = select(Fabricator).where(Fabricator.is_deleted == False)  # noqa: E712
    if q:
        like = f'%{q}%'
        stmt = stmt.where(or_(Fabricator.name.ilike(like), Fabricator.city.ilike(like)))
    stmt = stmt.order_by(Fabricator.name)
    return paginate(stmt, db, page, page_size)


def create_fabricator(db, data, actor_id):
    if db.scalar(select(Fabricator).where(Fabricator.name == data.name)):
        raise HTTPException(409, 'fabricator name already exists')
    obj = Fabricator(**data.model_dump())
    db.add(obj)
    db.flush()
    audit(db, 'fabricators', obj.fabricator_id, 'create', actor_id, None, data.model_dump())
    db.commit()
    db.refresh(obj)
    return obj


def update_fabricator(db, fab_id, data, actor_id):
    obj = db.get(Fabricator, fab_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Fabricator not found')
    _unique_code(db, Fabricator, Fabricator.name, data.name, exclude_obj=fab_id)
    for k, v in data.model_dump().items():
        setattr(obj, k, v)
    audit(db, 'fabricators', obj.fabricator_id, 'update', actor_id, None, data.model_dump())
    _commit(db)
    db.refresh(obj)
    return obj


def soft_delete_fabricator(db, fab_id, actor_id):
    obj = db.get(Fabricator, fab_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Fabricator not found')
    obj.is_deleted = True
    from app.core.db import utcnow
    obj.deleted_at = utcnow()
    audit(db, 'fabricators', obj.fabricator_id, 'delete', actor_id, {'name': obj.name}, None)
    db.commit()


# ---- Projects ----
def _project_to_dict(obj: Project):
    return {'project_id': str(obj.project_id), 'project_ref': obj.project_ref,
            'fabricator_name': obj.fabricator.name if obj.fabricator else None,
            'name': obj.name, 'status': obj.status, 'start_date': obj.start_date, 'notes': obj.notes}


def list_projects(db, q, status, page, page_size):
    stmt = select(Project).where(Project.is_deleted == False)  # noqa: E712
    if q:
        like = f'%{q}%'
        stmt = stmt.where(or_(Project.project_ref.ilike(like), Project.name.ilike(like)))
    if status:
        stmt = stmt.where(Project.status == status)
    stmt = stmt.order_by(Project.project_ref)
    return paginate(stmt, db, page, page_size)


def create_project(db, data, actor_id):
<<<<<<< HEAD
    if not data.fabricator_name:
        raise HTTPException(400, 'fabricator_name is required for project numbering')
    project_ref = data.project_ref
    if not project_ref:
        prefix = f'FO-{date.today().strftime("%y")}-'
        existing_refs = db.scalars(select(Project.project_ref).where(Project.project_ref.like(f'{prefix}%'))).all()
        next_number = max(
            (int(value[len(prefix):]) for value in existing_refs if value[len(prefix):].isdigit()),
            default=0,
        ) + 1
        project_ref = f'{prefix}{next_number:03d}'
    if db.scalar(select(Project).where(Project.project_ref == project_ref)):
        raise HTTPException(409, 'project_ref already exists')
    fabricator = _get_fabricator_by_name(db, data.fabricator_name)
=======
    from app.services.numbering import NumberingService
    numbering = NumberingService(db)
    project_ref = data.project_ref or numbering.next_project_ref()
    if db.scalar(select(Project).where(Project.project_ref == project_ref)):
        raise HTTPException(409, 'project_ref already exists')
    fabricator = _get_fabricator_by_name(db, data.fabricator_name) if data.fabricator_name else None
>>>>>>> 97c5127 (feat: Stage 2 - order chain, traceability, allocations, revisions, deliveries)
    obj = Project(project_ref=project_ref, fabricator_id=fabricator.fabricator_id if fabricator else None,
                  name=data.name, status=data.status, start_date=data.start_date, notes=data.notes)
    db.add(obj)
    db.flush()
    audit(db, 'projects', obj.project_id, 'create', actor_id, None, _project_to_dict(obj))
    db.commit()
    db.refresh(obj)
    return obj


def update_project(db, project_id, data, actor_id):
    obj = db.get(Project, project_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Project not found')
    project_ref = data.project_ref or obj.project_ref
    _unique_code(db, Project, Project.project_ref, project_ref, exclude_obj=project_id)
    fabricator = _get_fabricator_by_name(db, data.fabricator_name)
    before = _project_to_dict(obj)
    obj.project_ref = project_ref
    obj.fabricator_id = fabricator.fabricator_id if fabricator else None
    obj.name = data.name
    obj.status = data.status
    obj.start_date = data.start_date
    obj.notes = data.notes
    audit(db, 'projects', obj.project_id, 'update', actor_id, before, _project_to_dict(obj))
    _commit(db)
    db.refresh(obj)
    return obj


def soft_delete_project(db, project_id, actor_id):
    obj = db.get(Project, project_id)
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Project not found')
    obj.is_deleted = True
    from app.core.db import utcnow
    obj.deleted_at = utcnow()
    audit(db, 'projects', obj.project_id, 'delete', actor_id, {'project_ref': obj.project_ref}, None)
    db.commit()
