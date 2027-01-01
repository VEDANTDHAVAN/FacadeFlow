import csv
import io
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.models.master import (
    Fabricator, Finish, Gasket, Profile, Project, ServiceItem, System,
    ThermalBreak, Vendor, VendorRate,
)
from app.schemas.master import (
    FabricatorIn, FabricatorOut, FinishIn, FinishOut, GasketIn, GasketOut,
    ProfileIn, ProfileOut, ProjectIn, ProjectOut, ServiceItemIn, ServiceItemOut,
    SystemIn, SystemOut, ThermalBreakIn, ThermalBreakOut, VendorIn, VendorOut,
    VendorRateIn, VendorRateOut,
)
from app.services import master_service as svc
from app.services.master_import import MASTER_TABLES, import_table, read_upload

router = APIRouter(tags=['master'])
write_roles = require_roles('admin', 'sales_estimator', 'purchase')
project_write_roles = require_roles('admin', 'sales_estimator')
admin_roles = require_roles('admin')
read_roles = require_roles('admin', 'sales_estimator', 'purchase', 'viewer')


def page_payload(items, total, page, page_size):
    return {'items': items, 'total': total, 'page': page, 'page_size': page_size}


def _csv_response(filename: str, headers: list[str], rows: list[list]):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(headers)
    for row in rows:
        w.writerow(row)
    return StreamingResponse(iter([buf.getvalue()]), media_type='text/csv',
                             headers={'Content-Disposition': f'attachment; filename="{filename}"'})


# ---- Systems ----
@router.get('/systems')
def list_systems(q: Optional[str] = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
                 db: Session = Depends(get_db), _=Depends(read_roles)):
    items, total = svc.list_systems(db, q, page, page_size)
    return page_payload([SystemOut.model_validate(i).model_dump() for i in items], total, page, page_size)

@router.post('/systems', response_model=SystemOut)
def create_system(payload: SystemIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc.create_system(db, payload, user.user_id)

@router.put('/systems/{system_id}', response_model=SystemOut)
def update_system(system_id: str, payload: SystemIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc.update_system(db, system_id, payload, user.user_id)

@router.delete('/systems/{system_id}')
def delete_system(system_id: str, db: Session = Depends(get_db), user=Depends(write_roles)):
    svc.soft_delete_system(db, system_id, user.user_id)
    return {'status': 'deleted'}

@router.get('/systems/export')
def export_systems(db: Session = Depends(get_db), _=Depends(read_roles)):
    rows = db.scalars(select(System).where(System.is_deleted == False).order_by(System.system_code)).all()  # noqa: E712
    return _csv_response('systems.csv', ['system_code', 'name', 'notes'],
                         [[r.system_code, r.name, r.notes or ''] for r in rows])


# ---- Finishes ----
@router.get('/finishes')
def list_finishes(q: Optional[str] = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
                  db: Session = Depends(get_db), _=Depends(read_roles)):
    items, total = svc.list_finishes(db, q, page, page_size)
    return page_payload([FinishOut.model_validate(i).model_dump() for i in items], total, page, page_size)

@router.post('/finishes', response_model=FinishOut)
def create_finish(payload: FinishIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc.create_finish(db, payload, user.user_id)

@router.put('/finishes/{finish_id}', response_model=FinishOut)
def update_finish(finish_id: str, payload: FinishIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc.update_finish(db, finish_id, payload, user.user_id)

@router.delete('/finishes/{finish_id}')
def delete_finish(finish_id: str, db: Session = Depends(get_db), user=Depends(write_roles)):
    svc.soft_delete_finish(db, finish_id, user.user_id)
    return {'status': 'deleted'}

@router.get('/finishes/export')
def export_finishes(db: Session = Depends(get_db), _=Depends(read_roles)):
    rows = db.scalars(select(Finish).where(Finish.is_deleted == False).order_by(Finish.finish_code)).all()  # noqa: E712
    return _csv_response('finishes.csv', ['finish_code', 'type', 'ral_or_spec', 'gloss', 'notes'],
                         [[r.finish_code, r.type, r.ral_or_spec or '', r.gloss or '', r.notes or ''] for r in rows])


# ---- Service items ----
@router.get('/service-items')
def list_service_items(q: Optional[str] = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
                       db: Session = Depends(get_db), _=Depends(read_roles)):
    items, total = svc.list_service_items(db, q, page, page_size)
    return page_payload([ServiceItemOut.model_validate(i).model_dump() for i in items], total, page, page_size)

@router.post('/service-items', response_model=ServiceItemOut)
def create_service_item(payload: ServiceItemIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc.create_service_item(db, payload, user.user_id)

@router.put('/service-items/{item_id}', response_model=ServiceItemOut)
def update_service_item(item_id: str, payload: ServiceItemIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc.update_service_item(db, item_id, payload, user.user_id)

@router.delete('/service-items/{item_id}')
def delete_service_item(item_id: str, db: Session = Depends(get_db), user=Depends(write_roles)):
    svc.soft_delete_service_item(db, item_id, user.user_id)
    return {'status': 'deleted'}

@router.get('/service-items/export')
def export_service_items(db: Session = Depends(get_db), _=Depends(read_roles)):
    rows = db.scalars(select(ServiceItem).where(ServiceItem.is_deleted == False).order_by(ServiceItem.service_code)).all()  # noqa: E712
    return _csv_response('service_items.csv', ['service_code', 'name', 'category', 'unit', 'is_active', 'notes'],
                         [[r.service_code, r.name, r.category, r.unit, str(r.is_active).lower(), r.notes or ''] for r in rows])


# ---- Vendors ----
@router.get('/vendors')
def list_vendors(q: Optional[str] = None, category: Optional[str] = None, page: int = Query(1, ge=1),
                 page_size: int = Query(50, ge=1, le=200), db: Session = Depends(get_db), _=Depends(read_roles)):
    items, total = svc.list_vendors(db, q, category, page, page_size)
    return page_payload([VendorOut.model_validate(i).model_dump() for i in items], total, page, page_size)

@router.post('/vendors', response_model=VendorOut)
def create_vendor(payload: VendorIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc.create_vendor(db, payload, user.user_id)

@router.put('/vendors/{vendor_id}', response_model=VendorOut)
def update_vendor(vendor_id: str, payload: VendorIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc.update_vendor(db, vendor_id, payload, user.user_id)

@router.delete('/vendors/{vendor_id}')
def delete_vendor(vendor_id: str, db: Session = Depends(get_db), user=Depends(write_roles)):
    svc.soft_delete_vendor(db, vendor_id, user.user_id)
    return {'status': 'deleted'}

@router.get('/vendors/export')
def export_vendors(db: Session = Depends(get_db), _=Depends(read_roles)):
    rows = db.scalars(select(Vendor).where(Vendor.is_deleted == False).order_by(Vendor.vendor_code)).all()  # noqa: E712
    headers = ['vendor_code', 'name', 'gstin', 'category', 'city', 'contact_name', 'phone', 'email', 'payment_terms', 'lead_time_days']
    return _csv_response('vendors.csv', headers,
                         [[r.vendor_code, r.name, r.gstin or '', r.category, r.city or '', r.contact_name or '',
                           r.phone or '', r.email or '', r.payment_terms or '', r.lead_time_days if r.lead_time_days is not None else ''] for r in rows])


# ---- Profiles ----
@router.get('/profiles')
def list_profiles(q: Optional[str] = None, system_code: Optional[str] = None, page: int = Query(1, ge=1),
                  page_size: int = Query(50, ge=1, le=200), db: Session = Depends(get_db), _=Depends(read_roles)):
    items, total = svc.list_profiles(db, q, system_code, page, page_size)
    return page_payload([svc._profile_to_dict(i) for i in items], total, page, page_size)

@router.post('/profiles')
def create_profile(payload: ProfileIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc._profile_to_dict(svc.create_profile(db, payload, user.user_id))

@router.put('/profiles/{profile_id}')
def update_profile(profile_id: str, payload: ProfileIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc._profile_to_dict(svc.update_profile(db, profile_id, payload, user.user_id))

@router.delete('/profiles/{profile_id}')
def delete_profile(profile_id: str, db: Session = Depends(get_db), user=Depends(write_roles)):
    svc.soft_delete_profile(db, profile_id, user.user_id)
    return {'status': 'deleted'}

@router.get('/profiles/export')
def export_profiles(db: Session = Depends(get_db), _=Depends(read_roles)):
    rows = db.scalars(select(Profile).where(Profile.is_deleted == False).order_by(Profile.die_no)).all()  # noqa: E712
    headers = ['die_no', 'description', 'system_name', 'weight_kg_per_m', 'std_length_mm', 'allowed_finishes', 'vendor_default', 'notes']
    return _csv_response('profiles.csv', headers,
                         [[r.die_no, r.description or '', r.system.system_code, str(r.weight_kg_per_m), r.std_length_mm,
                           '|'.join(f.finish_code for f in r.allowed_finishes), r.vendor_default.vendor_code if r.vendor_default else '', r.notes or ''] for r in rows])


# ---- Gaskets ----
@router.get('/gaskets')
def list_gaskets(q: Optional[str] = None, system_code: Optional[str] = None, page: int = Query(1, ge=1),
                 page_size: int = Query(50, ge=1, le=200), db: Session = Depends(get_db), _=Depends(read_roles)):
    items, total = svc.list_gaskets(db, q, system_code, page, page_size)
    return page_payload([svc._gasket_to_dict(i) for i in items], total, page, page_size)

@router.post('/gaskets')
def create_gasket(payload: GasketIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc._gasket_to_dict(svc.create_gasket(db, payload, user.user_id))

@router.put('/gaskets/{gasket_id}')
def update_gasket(gasket_id: str, payload: GasketIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc._gasket_to_dict(svc.update_gasket(db, gasket_id, payload, user.user_id))

@router.delete('/gaskets/{gasket_id}')
def delete_gasket(gasket_id: str, db: Session = Depends(get_db), user=Depends(write_roles)):
    svc.soft_delete_gasket(db, gasket_id, user.user_id)
    return {'status': 'deleted'}

@router.get('/gaskets/export')
def export_gaskets(db: Session = Depends(get_db), _=Depends(read_roles)):
    rows = db.scalars(select(Gasket).where(Gasket.is_deleted == False).order_by(Gasket.item_code)).all()  # noqa: E712
    headers = ['item_code', 'description', 'system_name', 'material', 'unit', 'std_length_m']
    return _csv_response('gaskets.csv', headers,
                         [[r.item_code, r.description or '', r.system.system_code, r.material or '', r.unit, str(r.std_length_m)] for r in rows])


# ---- Thermal breaks ----
@router.get('/thermal-breaks')
def list_thermal_breaks(q: Optional[str] = None, system_code: Optional[str] = None, page: int = Query(1, ge=1),
                        page_size: int = Query(50, ge=1, le=200), db: Session = Depends(get_db), _=Depends(read_roles)):
    items, total = svc.list_thermal_breaks(db, q, system_code, page, page_size)
    return page_payload([svc._thermal_to_dict(i) for i in items], total, page, page_size)

@router.post('/thermal-breaks')
def create_thermal_break(payload: ThermalBreakIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc._thermal_to_dict(svc.create_thermal_break(db, payload, user.user_id))

@router.put('/thermal-breaks/{tb_id}')
def update_thermal_break(tb_id: str, payload: ThermalBreakIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc._thermal_to_dict(svc.update_thermal_break(db, tb_id, payload, user.user_id))

@router.delete('/thermal-breaks/{tb_id}')
def delete_thermal_break(tb_id: str, db: Session = Depends(get_db), user=Depends(write_roles)):
    svc.soft_delete_thermal_break(db, tb_id, user.user_id)
    return {'status': 'deleted'}

@router.get('/thermal-breaks/export')
def export_thermal_breaks(db: Session = Depends(get_db), _=Depends(read_roles)):
    rows = db.scalars(select(ThermalBreak).where(ThermalBreak.is_deleted == False).order_by(ThermalBreak.item_code)).all()  # noqa: E712
    headers = ['item_code', 'description', 'system_name', 'material', 'width_mm', 'std_length_mm']
    return _csv_response('thermal_breaks.csv', headers,
                         [[r.item_code, r.description or '', r.system.system_code, r.material or '', str(r.width_mm), r.std_length_mm] for r in rows])


# ---- Vendor rates ----
@router.get('/vendor-rates')
def list_vendor_rates(q: Optional[str] = None, vendor_code: Optional[str] = None, item_code: Optional[str] = None,
                      page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
                      db: Session = Depends(get_db), _=Depends(read_roles)):
    items, total = svc.list_vendor_rates(db, q, vendor_code, item_code, page, page_size)
    return page_payload([svc._rate_to_dict(i) for i in items], total, page, page_size)

@router.post('/vendor-rates')
def create_vendor_rate(payload: VendorRateIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc._rate_to_dict(svc.create_vendor_rate(db, payload, user.user_id))

@router.put('/vendor-rates/{rate_id}')
def update_vendor_rate(rate_id: str, payload: VendorRateIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc._rate_to_dict(svc.update_vendor_rate(db, rate_id, payload, user.user_id))

@router.delete('/vendor-rates/{rate_id}')
def delete_vendor_rate(rate_id: str, db: Session = Depends(get_db), user=Depends(write_roles)):
    svc.soft_delete_vendor_rate(db, rate_id, user.user_id)
    return {'status': 'deleted'}

@router.get('/vendor-rates/export')
def export_vendor_rates(db: Session = Depends(get_db), _=Depends(read_roles)):
    rows = db.scalars(select(VendorRate).where(VendorRate.is_deleted == False).order_by(VendorRate.item_code)).all()  # noqa: E712
    headers = ['vendor_code', 'item_code', 'finish_code', 'rate_inr', 'unit', 'valid_from', 'valid_to']
    return _csv_response('vendor_rates.csv', headers,
                         [[r.vendor.vendor_code, r.item_code, r.finish.finish_code if r.finish else '', str(r.rate_inr),
                           r.unit, r.valid_from.isoformat(), r.valid_to.isoformat() if r.valid_to else ''] for r in rows])


# ---- Fabricators ----
@router.get('/fabricators')
def list_fabricators(q: Optional[str] = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
                     db: Session = Depends(get_db), _=Depends(read_roles)):
    items, total = svc.list_fabricators(db, q, page, page_size)
    return page_payload([FabricatorOut.model_validate(i).model_dump() for i in items], total, page, page_size)

@router.post('/fabricators', response_model=FabricatorOut)
def create_fabricator(payload: FabricatorIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc.create_fabricator(db, payload, user.user_id)

@router.put('/fabricators/{fab_id}', response_model=FabricatorOut)
def update_fabricator(fab_id: str, payload: FabricatorIn, db: Session = Depends(get_db), user=Depends(write_roles)):
    return svc.update_fabricator(db, fab_id, payload, user.user_id)

@router.delete('/fabricators/{fab_id}')
def delete_fabricator(fab_id: str, db: Session = Depends(get_db), user=Depends(write_roles)):
    svc.soft_delete_fabricator(db, fab_id, user.user_id)
    return {'status': 'deleted'}

@router.get('/fabricators/export')
def export_fabricators(db: Session = Depends(get_db), _=Depends(read_roles)):
    rows = db.scalars(select(Fabricator).where(Fabricator.is_deleted == False).order_by(Fabricator.name)).all()  # noqa: E712
    headers = ['name', 'gstin', 'city', 'contact_name', 'phone', 'email']
    return _csv_response('fabricators.csv', headers,
                         [[r.name, r.gstin or '', r.city or '', r.contact_name or '', r.phone or '', r.email or ''] for r in rows])


# ---- Projects ----
@router.get('/projects')
def list_projects(q: Optional[str] = None, status: Optional[str] = None, page: int = Query(1, ge=1),
                  page_size: int = Query(50, ge=1, le=200), db: Session = Depends(get_db), _=Depends(read_roles)):
    items, total = svc.list_projects(db, q, status, page, page_size)
    return page_payload([svc._project_to_dict(i) for i in items], total, page, page_size)

@router.post('/projects')
def create_project(payload: ProjectIn, db: Session = Depends(get_db), user=Depends(project_write_roles)):
    return svc._project_to_dict(svc.create_project(db, payload, user.user_id))

@router.put('/projects/{project_id}')
def update_project(project_id: str, payload: ProjectIn, db: Session = Depends(get_db), user=Depends(project_write_roles)):
    return svc._project_to_dict(svc.update_project(db, project_id, payload, user.user_id))

@router.delete('/projects/{project_id}')
def delete_project(project_id: str, db: Session = Depends(get_db), user=Depends(project_write_roles)):
    svc.soft_delete_project(db, project_id, user.user_id)
    return {'status': 'deleted'}

@router.get('/projects/export')
def export_projects(db: Session = Depends(get_db), _=Depends(read_roles)):
    rows = db.scalars(select(Project).where(Project.is_deleted == False).order_by(Project.project_ref)).all()  # noqa: E712
    headers = ['project_ref', 'fabricator_name', 'name', 'status', 'start_date', 'notes']
    return _csv_response('projects.csv', headers,
                         [[r.project_ref, r.fabricator.name if r.fabricator else '', r.name, r.status,
                           r.start_date.isoformat() if r.start_date else '', r.notes or ''] for r in rows])


# ---- Generic import endpoint ----
@router.post('/imports/{table}')
async def import_master_table(table: str, dry_run: bool = Query(False), file: UploadFile = File(...),
                               db: Session = Depends(get_db), user=Depends(write_roles)):
    if table not in MASTER_TABLES:
        raise HTTPException(404, f'Unknown table. Supported: {", ".join(MASTER_TABLES)}')
    content = await file.read()
    try:
        rows = read_upload(file.filename or '', content)
    except ValueError as e:
        raise HTTPException(400, str(e))
    report = import_table(db, table, rows, dry_run=dry_run, actor_id=user.user_id)
    return report.to_dict()
