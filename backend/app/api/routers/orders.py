import io
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_roles
from app.models.orders import PORevision
from app.schemas.orders import (
    AllocationIn, AutoAllocateIn, BOMLineIn, ClientPOIn, DeliveryIn, POStatusIn,
    RevisionIn, VendorPOIn, VendorPOLineIn, VendorRevisionIn,
)
from app.services import order_service as svc

router = APIRouter(tags=['orders'])
read_roles = require_roles('admin', 'sales_estimator', 'purchase', 'viewer')
sales_roles = require_roles('admin', 'sales_estimator')
purchase_roles = require_roles('admin', 'purchase')


@router.get('/projects/{project_id}/detail')
def project_detail(project_id: uuid.UUID, db: Session = Depends(get_db), _=Depends(read_roles)):
    return svc.project_detail(db, project_id)


@router.get('/projects/{project_id}/trace')
def trace_project(project_id: uuid.UUID, db: Session = Depends(get_db), _=Depends(read_roles)):
    return svc.trace_project(db, project_id)


@router.get('/projects/{project_id}/bom')
def list_bom(project_id: uuid.UUID, db: Session = Depends(get_db), _=Depends(read_roles)):
    return svc.list_bom(db, project_id)


@router.post('/projects/{project_id}/bom')
def create_bom_line(project_id: uuid.UUID, payload: BOMLineIn, db: Session = Depends(get_db),
                    user=Depends(sales_roles)):
    return svc.create_bom_line(db, project_id, payload, user.user_id)


@router.get('/client-pos')
def list_client_pos(project_id: uuid.UUID | None = None, db: Session = Depends(get_db),
                    _=Depends(read_roles)):
    return svc.list_client_pos(db, project_id)


@router.post('/client-pos')
def create_client_po(payload: ClientPOIn, db: Session = Depends(get_db),
                     user=Depends(sales_roles)):
    return svc.create_client_po(db, payload, user.user_id)


@router.post('/client-pos/import')
async def import_client_pos(dry_run: bool = Query(True), file: UploadFile = File(...),
                            db: Session = Depends(get_db), user=Depends(sales_roles)):
    content = await file.read()
    return svc.import_client_pos(db, file.filename or '', content, user.user_id, dry_run)


@router.get('/client-pos/{client_po_id}')
def client_po_detail(client_po_id: uuid.UUID, db: Session = Depends(get_db),
                     _=Depends(read_roles)):
    return svc.client_po_detail(db, client_po_id)


@router.post('/client-pos/{client_po_id}/transition')
def transition_client_po(client_po_id: uuid.UUID, payload: POStatusIn,
                         db: Session = Depends(get_db), user=Depends(sales_roles)):
    return svc.transition_client_po(db, client_po_id, payload.status, user.user_id)


@router.get('/client-pos/{client_po_id}/bom')
def bom_for_client_po(client_po_id: uuid.UUID, db: Session = Depends(get_db),
                      user=Depends(read_roles)):
    return svc.bom_for_client_po(db, client_po_id, user.user_id)


@router.get('/client-pos/{client_po_id}/unallocated')
def unallocated_quantities(client_po_id: uuid.UUID, db: Session = Depends(get_db),
                           _=Depends(read_roles)):
    return svc.unallocated_quantities(db, client_po_id)


@router.get('/client-pos/{client_po_id}/trace')
def trace_client_po(client_po_id: uuid.UUID, db: Session = Depends(get_db),
                    _=Depends(read_roles)):
    return svc.trace_client_po(db, client_po_id)


@router.get('/client-pos/{client_po_id}/trace/export')
def export_client_trace(client_po_id: uuid.UUID, db: Session = Depends(get_db),
                        _=Depends(read_roles)):
    trace = svc.trace_client_po(db, client_po_id)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = 'PO Trace'
    sheet.append(['Client line', 'Item', 'Finish', 'Ordered qty', 'Allocated qty',
                  'Delivered qty', 'Material VPO', 'Material item',
                  'Coating VPO', 'Coating item', 'Coating delivered'])
    for row in svc.trace_export_rows(db, client_po_id):
        sheet.append(row)
    sheet.freeze_panes = 'A2'
    output = io.BytesIO()
    workbook.save(output)
    output.seek(0)
    po_no = trace['client_po']['po_no'].replace('"', '')
    return StreamingResponse(
        output,
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': f'attachment; filename="{po_no}-trace.xlsx"'},
    )


@router.post('/client-pos/{client_po_id}/revisions')
def create_client_revision(client_po_id: uuid.UUID, payload: RevisionIn,
                           db: Session = Depends(get_db), user=Depends(sales_roles)):
    return svc.create_client_revision(db, client_po_id, payload, user.user_id)


@router.get('/client-pos/{client_po_id}/revisions')
def list_client_revisions(client_po_id: uuid.UUID, db: Session = Depends(get_db),
                          _=Depends(read_roles)):
    return svc.list_po_revisions(db, 'client', client_po_id)


@router.get('/vendor-pos')
def list_vendor_pos(project_id: uuid.UUID | None = None, db: Session = Depends(get_db),
                    _=Depends(read_roles)):
    return svc.list_vendor_pos(db, project_id)


@router.post('/vendor-pos')
def create_vendor_po(payload: VendorPOIn, db: Session = Depends(get_db),
                     user=Depends(purchase_roles)):
    return svc.create_vendor_po(db, payload, user.user_id)


@router.get('/vendor-pos/{vendor_po_id}')
def vendor_po_detail(vendor_po_id: uuid.UUID, db: Session = Depends(get_db),
                     _=Depends(read_roles)):
    return svc.vendor_po_detail(db, vendor_po_id)


@router.post('/vendor-pos/{vendor_po_id}/lines')
def add_vendor_po_line(vendor_po_id: uuid.UUID, payload: VendorPOLineIn,
                       db: Session = Depends(get_db), user=Depends(purchase_roles)):
    return svc.add_vendor_po_line(db, vendor_po_id, payload, user.user_id)


@router.post('/vendor-pos/{vendor_po_id}/submit')
def submit_vendor_po(vendor_po_id: uuid.UUID, db: Session = Depends(get_db),
                     user=Depends(purchase_roles)):
    return svc.submit_vendor_po(db, vendor_po_id, user.user_id)


@router.post('/vendor-pos/{vendor_po_id}/approve')
def approve_vendor_po(vendor_po_id: uuid.UUID, db: Session = Depends(get_db),
                      user=Depends(purchase_roles)):
    return svc.approve_vendor_po(db, vendor_po_id, user.user_id)


@router.post('/vendor-pos/{vendor_po_id}/cancel')
def cancel_vendor_po(vendor_po_id: uuid.UUID, db: Session = Depends(get_db),
                     user=Depends(purchase_roles)):
    return svc.cancel_vendor_po(db, vendor_po_id, user.user_id)


@router.post('/vendor-pos/{vendor_po_id}/revisions')
def create_vendor_revision(vendor_po_id: uuid.UUID, payload: VendorRevisionIn,
                           db: Session = Depends(get_db), user=Depends(purchase_roles)):
    return svc.create_vendor_revision(db, vendor_po_id, payload, user.user_id)


@router.get('/vendor-pos/{vendor_po_id}/revisions')
def list_vendor_revisions(vendor_po_id: uuid.UUID, db: Session = Depends(get_db),
                          _=Depends(read_roles)):
    return svc.list_po_revisions(db, 'vendor', vendor_po_id)


@router.post('/po-revisions/{revision_id}/approve')
def approve_revision(revision_id: uuid.UUID, db: Session = Depends(get_db),
                     user=Depends(read_roles)):
    revision = db.get(PORevision, revision_id)
    if revision is None:
        raise HTTPException(404, 'PO revision not found')
    roles = {role.code for role in user.roles}
    allowed = {'admin', 'sales_estimator'} if revision.po_kind == 'client' else {'admin', 'purchase'}
    if roles.isdisjoint(allowed):
        raise HTTPException(403, 'Insufficient permissions to approve this revision')
    return svc.decide_revision(db, revision_id, True, user.user_id)


@router.post('/po-revisions/{revision_id}/reject')
def reject_revision(revision_id: uuid.UUID, db: Session = Depends(get_db),
                    user=Depends(read_roles)):
    revision = db.get(PORevision, revision_id)
    if revision is None:
        raise HTTPException(404, 'PO revision not found')
    roles = {role.code for role in user.roles}
    allowed = {'admin', 'sales_estimator'} if revision.po_kind == 'client' else {'admin', 'purchase'}
    if roles.isdisjoint(allowed):
        raise HTTPException(403, 'Insufficient permissions to reject this revision')
    return svc.decide_revision(db, revision_id, False, user.user_id)


@router.get('/vendor-rates/suggest')
def suggest_vendor_rates(item_kind: str, item_code: str, finish_code: str | None = None,
                         unit: str | None = None, db: Session = Depends(get_db),
                         _=Depends(read_roles)):
    return svc.suggest_vendor_rates(db, item_kind, item_code, finish_code, unit)


@router.post('/allocations')
def create_allocation(payload: AllocationIn, db: Session = Depends(get_db),
                      user=Depends(purchase_roles)):
    return svc.create_allocation(db, payload, user.user_id)


@router.post('/allocations/auto')
def auto_allocate(payload: AutoAllocateIn, apply: bool = Query(False),
                  db: Session = Depends(get_db), user=Depends(purchase_roles)):
    return svc.auto_allocate(db, payload.client_po_id, user.user_id, apply)


@router.get('/vendor-po-lines/{vendor_po_line_id}/trace')
def trace_vendor_line(vendor_po_line_id: uuid.UUID, db: Session = Depends(get_db),
                      _=Depends(read_roles)):
    return svc.trace_vendor_po_line(db, vendor_po_line_id)


@router.get('/deliveries')
def list_deliveries(project_id: uuid.UUID | None = None, db: Session = Depends(get_db),
                    _=Depends(read_roles)):
    return svc.list_deliveries(db, project_id)


@router.get('/impact-alerts')
def list_impact_alerts(project_id: uuid.UUID | None = None, db: Session = Depends(get_db),
                       _=Depends(read_roles)):
    return svc.list_impact_alerts(db, project_id)


@router.post('/deliveries')
def create_delivery(payload: DeliveryIn, db: Session = Depends(get_db),
                    user=Depends(purchase_roles)):
    return svc.create_delivery(db, payload, user.user_id)
