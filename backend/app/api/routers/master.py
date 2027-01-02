import csv
import io
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.models.master import (
    Fabricator, Finish, Gasket, Profile, Project, ServiceItem, System,
    ThermalBreak, Vendor, VendorRate,
)
from app.models.orders import ClientPO, ClientPOLine, VendorPO, VendorPOLine, POLineAllocation, PORevision
from app.schemas.master import (
    ClientPOIn, ClientPOOut, ClientPOLineIn, ClientPOLineOut,
    ClientPOStatusTransition,
    FabricatorIn, FabricatorOut, FinishIn, FinishOut, GasketIn, GasketOut,
    ProfileIn, ProfileOut, ProjectIn, ProjectOut, ServiceItemIn, ServiceItemOut,
    SystemIn, SystemOut, ThermalBreakIn, ThermalBreakOut, VendorIn, VendorOut,
    VendorRateIn, VendorRateOut,
)
from app.services import master_service as svc
from app.services import order_service as order_svc
from app.services import vendor_po_service as vendor_po_svc
from app.services import allocation_service as allocation_svc
from app.services import delivery_service as delivery_svc
from app.services.master_import import MASTER_TABLES, import_table, read_upload

router = APIRouter(tags=['master'])
write_roles = require_roles('admin', 'sales_estimator', 'purchase')
project_write_roles = require_roles('admin', 'sales_estimator')
sales_roles = require_roles('admin', 'sales_estimator')
purchase_roles = require_roles('admin', 'purchase')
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
    headers = ['die_no', 'description', 'system_name', 'weight_kg_per_m', 'std_length_mm', 'area_m2_per_m', 'allowed_finishes', 'vendor_default', 'notes']
    return _csv_response('profiles.csv', headers,
                         [[r.die_no, r.description or '', r.system.system_code, str(r.weight_kg_per_m), r.std_length_mm,
                           str(r.area_m2_per_m) if r.area_m2_per_m is not None else '',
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


@router.get('/projects/export')
def export_projects(db: Session = Depends(get_db), _=Depends(read_roles)):
    rows = db.scalars(select(Project).where(Project.is_deleted == False).order_by(Project.project_ref)).all()  # noqa: E712
    headers = ['project_ref', 'fabricator_name', 'name', 'status', 'start_date', 'notes']
    return _csv_response('projects.csv', headers,
                         [[r.project_ref, r.fabricator.name if r.fabricator else '', r.name, r.status,
                           r.start_date.isoformat() if r.start_date else '', r.notes or ''] for r in rows])


# ---- Client POs ----
from app.services.order_service import (  # noqa: E402
    create_client_po, get_client_po, list_client_pos, update_client_po_status,
    import_client_pos,
)


@router.get('/client-pos')
def list_client_pos(q: Optional[str] = None, status: Optional[str] = None,
                    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
                    db: Session = Depends(get_db), _=Depends(read_roles)):
    items, total = order_svc.list_client_pos(db, q, status, page, page_size)
    return page_payload([_client_po_to_dict(i) for i in items], total, page, page_size)


@router.post('/client-pos', response_model=ClientPOOut)
def create_client_po_endpoint(payload: ClientPOIn, db: Session = Depends(get_db),
                              user=Depends(sales_roles)):
    po = order_svc.create_client_po(db, payload.model_dump(), user.user_id)
    return _client_po_to_dict(po, db)


@router.get('/client-pos/{client_po_id}', response_model=ClientPOOut)
def get_client_po_endpoint(client_po_id: str, db: Session = Depends(get_db),
                           _=Depends(read_roles)):
    po = order_svc.get_client_po(db, client_po_id)
    return _client_po_to_dict(po, db)


@router.patch('/client-pos/{client_po_id}/status')
def transition_client_po_status(client_po_id: str, payload: ClientPOStatusTransition,
                                db: Session = Depends(get_db), user=Depends(write_roles)):
    po = order_svc.update_client_po_status(db, client_po_id, payload.status,
                                           payload.reason, user.user_id)
    return {'client_po_id': po.client_po_id, 'status': po.status, 'current_revision_no': po.current_revision_no}


@router.get('/client-pos/{client_po_id}/lines')
def list_client_po_lines(client_po_id: str, db: Session = Depends(get_db),
                         _=Depends(read_roles)):
    po = order_svc.get_client_po(db, client_po_id)
    lines = db.scalars(select(ClientPOLine).where(ClientPOLine.client_po_id == po.client_po_id).order_by(ClientPOLine.line_no)).all()  # noqa: E712
    return [_client_po_line_to_dict(l) for l in lines]


@router.post('/client-pos/{client_po_id}/lines')
def add_client_po_line(client_po_id: str, payload: ClientPOLineIn, db: Session = Depends(get_db),
                       user=Depends(write_roles)):
    po = order_svc.get_client_po(db, client_po_id)
    max_line = db.scalar(select(ClientPOLine.line_no).where(ClientPOLine.client_po_id == po.client_po_id).order_by(ClientPOLine.line_no.desc()))  # noqa: E712
    line_no = (max_line or 0) + 1
    order_svc._add_client_po_line(db, po.client_po_id, line_no, payload.model_dump())
    order_svc._commit(db)
    line = db.scalars(select(ClientPOLine).where(ClientPOLine.client_po_id == po.client_po_id, ClientPOLine.line_no == line_no)).first()  # noqa: E712
    return _client_po_line_to_dict(line)


@router.patch('/client-po-lines/{line_id}')
def update_client_po_line(line_id: str, payload: ClientPOLineIn, db: Session = Depends(get_db),
                          user=Depends(write_roles)):
    line = db.get(ClientPOLine, line_id)
    if not line:
        raise HTTPException(404, 'Client PO line not found')
    before = {'qty': line.qty, 'rate_inr': line.rate_inr, 'finish_id': line.finish_id,
              'length_mm': line.length_mm, 'status': line.status}
    finish = None
    if payload.finish_code:
        from app.services.master_service import _get_finish_by_code
        finish = _get_finish_by_code(db, payload.finish_code)
    line.item_kind = payload.item_kind or 'profile'
    line.item_code = payload.item_code
    line.finish_id = finish.finish_id if finish else None
    line.qty = payload.qty
    line.length_mm = payload.length_mm
    line.uom = payload.uom
    line.rate_inr = payload.rate_inr
    line.gst_pct = payload.gst_pct or Decimal('18')
    line.state_code = payload.state_code
    line.notes = payload.notes
    line.status = payload.status
    order_svc._audit(db, 'client_po_lines', line.client_po_line_id, 'update', user.user_id, before, {
        'qty': line.qty, 'rate_inr': line.rate_inr, 'finish_id': line.finish_id,
        'length_mm': line.length_mm, 'status': line.status
    })
    order_svc._commit(db)
    db.refresh(line)
    return _client_po_line_to_dict(line)


@router.post('/client-pos/{client_po_id}/import')
async def import_client_pos_endpoint(client_po_id: str, dry_run: bool = Query(False),
                                     file: UploadFile = File(...),
                                     db: Session = Depends(get_db), user=Depends(write_roles)):
    content = await file.read()
    try:
        rows = read_upload(file.filename or '', content)
    except ValueError as e:
        raise HTTPException(400, str(e))
    report = order_svc.import_client_pos(db, rows, user.user_id, dry_run=dry_run)
    return report


def _client_po_to_dict(po: ClientPO, db: Session = None):
    lines = []
    if db is not None:
        from app.models.orders import ClientPOLine
        line_rows = db.scalars(select(ClientPOLine).where(
            ClientPOLine.client_po_id == po.client_po_id
        ).order_by(ClientPOLine.line_no)).all()
        lines = [_client_po_line_to_dict(l) for l in line_rows]
    return {
        'client_po_id': str(po.client_po_id),
        'po_no': po.po_no,
        'po_date': po.po_date.isoformat() if po.po_date else None,
        'fabricator_name': po.fabricator.name if po.fabricator else None,
        'project_ref': po.project.project_ref if po.project else None,
        'internal_ref': po.internal_ref,
        'status': po.status,
        'current_revision_no': po.current_revision_no,
        'notes': po.notes,
        'lines': lines,
    }


def _client_po_line_to_dict(line: ClientPOLine):
    return {
        'client_po_line_id': str(line.client_po_line_id),
        'client_po_id': str(line.client_po_id),
        'line_no': line.line_no,
        'item_kind': line.item_kind,
        'item_code': line.item_code,
        'finish_code': line.finish.finish_code if line.finish else None,
        'qty': line.qty,
        'length_mm': line.length_mm,
        'uom': line.uom,
        'rate_inr': line.rate_inr,
        'gst_pct': line.gst_pct,
        'state_code': line.state_code,
        'notes': line.notes,
        'status': line.status,
    }


# ---- BOM ----
from app.services.bom_service import generate_bom_from_client_po_line, list_bom_lines  # noqa: E402


@router.get('/projects/{project_id}/bom')
def list_bom(project_id: str, q: Optional[str] = None,
             page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
             db: Session = Depends(get_db), _=Depends(read_roles)):
    items, total = list_bom_lines(db, project_id, q, page, page_size)
    return page_payload([{
        'bom_line_id': str(i.bom_line_id),
        'project_id': str(i.project_id),
        'source_client_po_line_id': str(i.source_client_po_line_id) if i.source_client_po_line_id else None,
        'item_kind': i.item_kind,
        'item_code': i.item_code,
        'finish_id': str(i.finish_id) if i.finish_id else None,
        'qty': i.qty,
        'length_mm': i.length_mm,
        'wastage_pct': i.wastage_pct,
        'derived_qty': i.derived_qty,
        'source': i.source,
        'status': i.status,
    } for i in items], total, page, page_size)


@router.post('/client-pos/{client_po_id}/bom')
def generate_bom(client_po_id: str, wastage_pct: Decimal = Query(Decimal('0'), ge=0, le=100),
                 db: Session = Depends(get_db), user=Depends(write_roles)):
    po = order_svc.get_client_po(db, client_po_id)
    if not po.project_id:
        raise HTTPException(400, 'Client PO has no project')
    line = db.scalar(
        select(ClientPOLine).where(
            ClientPOLine.client_po_id == po.client_po_id,
            ClientPOLine.status != 'cancelled',
        ).order_by(ClientPOLine.line_no)
    )
    if not line:
        raise HTTPException(404, 'Client PO line not found')
    result = generate_bom_from_client_po_line(
        db, po.project_id, line.client_po_line_id, user.user_id,
        wastage_pct=wastage_pct,
    )
    return {
        'bom_line_id': str(result['bom_line'].bom_line_id),
        'item_code': result['bom_line'].item_code,
        'qty': result['bom_line'].qty,
        'derived_qty': result['bom_line'].derived_qty,
        'computed_weight_kg': result['computed_weight_kg'],
        'computed_coating_area_m2': result['computed_coating_area_m2'],
        'status': result['bom_line'].status,
    }


# ---- Vendor POs ----
from app.services.vendor_po_service import (  # noqa: E402
    create_vendor_po, get_vendor_po, list_vendor_pos, suggest_rate,
    update_vendor_po_status,
)


class VendorPOLineIn(BaseModel):
    line_no: int = 1
    item_kind: str = 'profile'
    item_code: str
    line_type: str = 'material'
    finish_code: Optional[str] = None
    service_item_id: Optional[str] = None
    parent_line_id: Optional[str] = None
    qty: Decimal
    length_mm: Optional[Decimal] = None
    uom: str = 'mm'
    rate_inr: Optional[Decimal] = None
    gst_pct: Optional[Decimal] = Decimal('18')
    state_code: Optional[str] = None
    notes: Optional[str] = None
    status: str = 'open'


class VendorPOLineOut(VendorPOLineIn):
    vendor_po_line_id: uuid.UUID
    vendor_po_id: uuid.UUID
    class Config:
        from_attributes = True


class VendorPOIn(BaseModel):
    po_no: Optional[str] = None
    po_date: Optional[date] = None
    vendor_code: str
    project_ref: Optional[str] = None
    status: str = 'draft'
    notes: Optional[str] = None
    lines: list[VendorPOLineIn] = Field(default_factory=list)


class VendorPOOut(BaseModel):
    vendor_po_id: uuid.UUID
    po_no: str
    po_date: Optional[date] = None
    vendor_code: str
    vendor_name: Optional[str] = None
    project_ref: Optional[str] = None
    status: str
    current_revision_no: int
    notes: Optional[str] = None
    lines: list[VendorPOLineOut] = []
    class Config:
        from_attributes = True


class VendorPOStatusTransition(BaseModel):
    status: str
    reason: Optional[str] = None


@router.get('/vendor-pos')
def list_vendor_pos(q: Optional[str] = None, status: Optional[str] = None,
                    vendor_code: Optional[str] = None,
                    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
                    db: Session = Depends(get_db), _=Depends(read_roles)):
    items, total = vendor_po_svc.list_vendor_pos(db, q, status, vendor_code, page, page_size)
    return page_payload([_vendor_po_to_dict(i) for i in items], total, page, page_size)


@router.post('/vendor-pos', response_model=VendorPOOut)
def create_vendor_po_endpoint(payload: VendorPOIn, db: Session = Depends(get_db),
                              user=Depends(purchase_roles)):
    po = vendor_po_svc.create_vendor_po(db, payload.model_dump(), user.user_id)
    return _vendor_po_to_dict(po, db)


@router.get('/vendor-pos/{vendor_po_id}', response_model=VendorPOOut)
def get_vendor_po_endpoint(vendor_po_id: str, db: Session = Depends(get_db),
                           _=Depends(read_roles)):
    po = vendor_po_svc.get_vendor_po(db, vendor_po_id)
    return _vendor_po_to_dict(po, db)


@router.patch('/vendor-pos/{vendor_po_id}/status')
def transition_vendor_po_status(vendor_po_id: str, payload: VendorPOStatusTransition,
                                db: Session = Depends(get_db), user=Depends(write_roles)):
    po = vendor_po_svc.update_vendor_po_status(db, vendor_po_id, payload.status,
                                               payload.reason, user.user_id)
    return {'vendor_po_id': po.vendor_po_id, 'status': po.status,
            'current_revision_no': po.current_revision_no}


@router.get('/vendor-pos/{vendor_po_id}/lines')
def list_vendor_po_lines(vendor_po_id: str, db: Session = Depends(get_db),
                         _=Depends(read_roles)):
    po = vendor_po_svc.get_vendor_po(db, vendor_po_id)
    lines = db.scalars(select(VendorPOLine).where(VendorPOLine.vendor_po_id == po.vendor_po_id).order_by(VendorPOLine.line_no)).all()  # noqa: E712
    return [_vendor_po_line_to_dict(l) for l in lines]


@router.get('/vendor-pos/suggest-rate')
def suggest_vendor_rate(item_code: str, finish_code: Optional[str] = None,
                        item_kind: str = 'profile',
                        db: Session = Depends(get_db), _=Depends(read_roles)):
    result = vendor_po_svc.suggest_rate(db, item_code, finish_code, item_kind)
    if not result:
        return {'suggestion': None}
    return result


# ---- Allocations ----
from app.services.allocation_service import (  # noqa: E402
    create_allocation, delete_allocation, list_allocations,
    unallocated_report, update_allocation,
)


class AllocationIn(BaseModel):
    vendor_po_line_id: str
    client_po_line_id: str
    allocated_qty: Decimal
    allocated_length_mm: Optional[Decimal] = None
    note: Optional[str] = None


class AllocationOut(BaseModel):
    allocation_id: uuid.UUID
    vendor_po_line_id: str
    client_po_line_id: str
    allocated_qty: Decimal
    allocated_length_mm: Optional[Decimal] = None
    note: Optional[str] = None
    class Config:
        from_attributes = True


@router.post('/allocations', response_model=AllocationOut)
def create_allocation_endpoint(payload: AllocationIn, db: Session = Depends(get_db),
                               user=Depends(write_roles)):
    alloc = allocation_svc.create_allocation(
        db, payload.vendor_po_line_id, payload.client_po_line_id,
        payload.allocated_qty, payload.allocated_length_mm, payload.note, user.user_id
    )
    return _allocation_to_dict(alloc)


@router.patch('/allocations/{allocation_id}', response_model=AllocationOut)
def update_allocation_endpoint(allocation_id: str, payload: AllocationIn,
                               db: Session = Depends(get_db), user=Depends(write_roles)):
    alloc = allocation_svc.update_allocation(
        db, allocation_id, payload.allocated_qty, payload.allocated_length_mm,
        payload.note, user.user_id
    )
    return _allocation_to_dict(alloc)


@router.delete('/allocations/{allocation_id}')
def delete_allocation_endpoint(allocation_id: str, db: Session = Depends(get_db),
                               user=Depends(write_roles)):
    return allocation_svc.delete_allocation(db, allocation_id, user.user_id)


@router.get('/allocations')
def list_allocations_endpoint(client_po_line_id: Optional[str] = None,
                              vendor_po_line_id: Optional[str] = None,
                              page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
                              db: Session = Depends(get_db), _=Depends(read_roles)):
    items, total = allocation_svc.list_allocations(db, client_po_line_id, vendor_po_line_id,
                                                   page, page_size)
    return page_payload([_allocation_to_dict(i) for i in items], total, page, page_size)


@router.get('/client-pos/{client_po_id}/unallocated')
def unallocated_report_endpoint(client_po_id: str, db: Session = Depends(get_db),
                                _=Depends(read_roles)):
    return allocation_svc.unallocated_report(db, client_po_id)


def _allocation_to_dict(alloc: POLineAllocation):
    return {
        'allocation_id': str(alloc.allocation_id),
        'vendor_po_line_id': str(alloc.vendor_po_line_id),
        'client_po_line_id': str(alloc.client_po_line_id),
        'allocated_qty': alloc.allocated_qty,
        'allocated_length_mm': alloc.allocated_length_mm,
        'note': alloc.note,
    }


def _vendor_po_to_dict(po: VendorPO, db: Session = None):
    lines = []
    if db is not None:
        line_rows = db.scalars(select(VendorPOLine).where(
            VendorPOLine.vendor_po_id == po.vendor_po_id
        ).order_by(VendorPOLine.line_no)).all()
        lines = [_vendor_po_line_to_dict(l) for l in line_rows]
    return {
        'vendor_po_id': str(po.vendor_po_id),
        'po_no': po.po_no,
        'po_date': po.po_date.isoformat() if po.po_date else None,
        'vendor_code': po.vendor.vendor_code if po.vendor else None,
        'vendor_name': po.vendor.name if po.vendor else None,
        'project_ref': po.project.project_ref if po.project else None,
        'status': po.status,
        'current_revision_no': po.current_revision_no,
        'notes': po.notes,
        'lines': lines,
    }


def _vendor_po_line_to_dict(line: VendorPOLine):
    return {
        'vendor_po_line_id': str(line.vendor_po_line_id),
        'vendor_po_id': str(line.vendor_po_id),
        'line_no': line.line_no,
        'item_kind': line.item_kind,
        'line_type': line.item_kind,  # use item_kind as line_type for simplicity
        'item_code': line.item_code,
        'service_item_id': str(line.service_item_id) if line.service_item_id else None,
        'finish_code': line.finish.finish_code if line.finish else None,
        'parent_line_id': str(line.parent_line_id) if line.parent_line_id else None,
        'qty': line.qty,
        'length_mm': line.length_mm,
        'uom': line.uom,
        'rate_inr': line.rate_inr,
        'gst_pct': line.gst_pct,
        'state_code': line.state_code,
        'notes': line.notes,
        'status': line.status,
    }


# ---- Revisions ----
from app.services.revision_service import (  # noqa: E402
    approve_po_revision, create_po_revision,
)


class PORevisionIn(BaseModel):
    po_kind: str  # 'client' or 'vendor'
    po_id: str
    reason: str
    changed_lines: list[dict] = Field(default_factory=list)


class PORevisionOut(BaseModel):
    po_revision_id: uuid.UUID
    po_kind: str
    revision_no: int
    approval_status: str
    status: str
    reason: Optional[str] = None
    class Config:
        from_attributes = True


class PORevisionApprove(BaseModel):
    pass


@router.post('/client-pos/{client_po_id}/revisions')
def create_client_po_revision(client_po_id: str, payload: PORevisionIn,
                              db: Session = Depends(get_db), user=Depends(write_roles)):
    rev = create_po_revision(
        db, 'client', client_po_id, payload.reason, payload.changed_lines, user.user_id
    )
    return _revision_to_dict(rev)


@router.post('/vendor-pos/{vendor_po_id}/revisions')
def create_vendor_po_revision(vendor_po_id: str, payload: PORevisionIn,
                              db: Session = Depends(get_db), user=Depends(write_roles)):
    rev = create_po_revision(
        db, 'vendor', vendor_po_id, payload.reason, payload.changed_lines, user.user_id
    )
    return _revision_to_dict(rev)


@router.post('/po-revisions/{revision_id}/approve')
def approve_po_revision_endpoint(revision_id: str, db: Session = Depends(get_db),
                                 user=Depends(write_roles)):
    rev = approve_po_revision(db, revision_id, user.user_id)
    return _revision_to_dict(rev)


def _revision_to_dict(rev: PORevision):
    return {
        'po_revision_id': str(rev.po_revision_id),
        'po_kind': rev.po_kind,
        'client_po_id': str(rev.client_po_id) if rev.client_po_id else None,
        'vendor_po_id': str(rev.vendor_po_id) if rev.vendor_po_id else None,
        'revision_no': rev.revision_no,
        'revised_at': rev.revised_at.isoformat() if rev.revised_at else None,
        'revised_by_user_id': str(rev.revised_by_user_id) if rev.revised_by_user_id else None,
        'reason': rev.reason,
        'before_snapshot': rev.before_snapshot,
        'after_snapshot': rev.after_snapshot,
        'status': rev.status,
        'approval_status': rev.approval_status,
        'approved_by_user_id': str(rev.approved_by_user_id) if rev.approved_by_user_id else None,
        'approved_at': rev.approved_at.isoformat() if rev.approved_at else None,
    }


# ---- Deliveries ----
from app.services.delivery_service import (  # noqa: E402
    create_delivery, get_delivery, list_deliveries, list_delivery_lines,
)


class DeliveryLineIn(BaseModel):
    vendor_po_line_id: str
    delivered_qty: Decimal
    delivered_length_mm: Optional[Decimal] = None
    remarks: Optional[str] = None


class DeliveryIn(BaseModel):
    delivery_ref: str
    vendor_po_id: Optional[str] = None
    vendor_id: Optional[str] = None
    project_id: Optional[str] = None
    delivery_date: Optional[str] = None
    status: str = 'planned'
    challan_ref: Optional[str] = None
    lr_vehicle_no: Optional[str] = None
    notes: Optional[str] = None
    lines: list[DeliveryLineIn] = Field(default_factory=list)


class DeliveryOut(BaseModel):
    delivery_id: uuid.UUID
    delivery_ref: str
    vendor_po_id: Optional[uuid.UUID] = None
    vendor_id: Optional[uuid.UUID] = None
    project_id: Optional[uuid.UUID] = None
    delivery_date: Optional[date] = None
    status: str
    challan_ref: Optional[str] = None
    lr_vehicle_no: Optional[str] = None
    notes: Optional[str] = None
    class Config:
        from_attributes = True


@router.get('/deliveries')
def list_deliveries_endpoint(q: Optional[str] = None, status: Optional[str] = None,
                             vendor_po_id: Optional[str] = None,
                             page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
                             db: Session = Depends(get_db), _=Depends(read_roles)):
    items, total = delivery_svc.list_deliveries(db, q, status, vendor_po_id, page, page_size)
    return page_payload([{
        'delivery_id': str(d.delivery_id),
        'delivery_ref': d.delivery_ref,
        'vendor_po_id': str(d.vendor_po_id) if d.vendor_po_id else None,
        'vendor_id': str(d.vendor_id) if d.vendor_id else None,
        'project_id': str(d.project_id) if d.project_id else None,
        'delivery_date': d.delivery_date.isoformat() if d.delivery_date else None,
        'status': d.status,
        'challan_ref': d.challan_ref,
        'lr_vehicle_no': d.lr_vehicle_no,
        'notes': d.notes,
    } for d in items], total, page, page_size)


@router.post('/deliveries', response_model=DeliveryOut)
def create_delivery_endpoint(payload: DeliveryIn, db: Session = Depends(get_db),
                             user=Depends(write_roles)):
    delivery = delivery_svc.create_delivery(db, payload.model_dump(), user.user_id)
    return DeliveryOut.model_validate(delivery)


@router.get('/deliveries/{delivery_id}/lines')
def list_delivery_lines_endpoint(delivery_id: str, db: Session = Depends(get_db),
                                 _=Depends(read_roles)):
    lines = delivery_svc.list_delivery_lines(db, delivery_id)
    return [{
        'delivery_line_id': str(l.delivery_line_id),
        'vendor_po_line_id': str(l.vendor_po_line_id),
        'delivered_qty': l.delivered_qty,
        'delivered_length_mm': l.delivered_length_mm,
        'remarks': l.remarks,
    } for l in lines]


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


# ---- Trace view ----
from app.services.trace_service import (  # noqa: E402
    trace_forward, trace_project, trace_reverse,
)


@router.get('/trace/client-po-line/{client_po_line_id}')
def trace_client_po_line_forward(client_po_line_id: str, db: Session = Depends(get_db),
                                 _=Depends(read_roles)):
    return trace_forward(db, client_po_line_id)


@router.get('/trace/vendor-po-line/{vendor_po_line_id}')
def trace_vendor_po_line_reverse(vendor_po_line_id: str, db: Session = Depends(get_db),
                                 _=Depends(read_roles)):
    return trace_reverse(db, vendor_po_line_id)


@router.get('/trace/project/{project_id}')
def trace_project_endpoint(project_id: str, db: Session = Depends(get_db),
                           _=Depends(read_roles)):
    return trace_project(db, project_id)
