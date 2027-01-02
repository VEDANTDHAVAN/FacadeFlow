<<<<<<< HEAD
import csv
import io
import uuid
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from fastapi import HTTPException
from openpyxl import load_workbook
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.documents import ImpactAlert
from app.models.master import (
    Fabricator, Finish, Gasket, Profile, Project, ServiceItem, ThermalBreak,
    Vendor, VendorRate,
)
from app.models.orders import (
    BOMLine, ClientPO, ClientPOLine, Delivery, DeliveryLine, POLineAllocation,
    PORevision, VendorPO, VendorPOLine,
)
from app.services.master_service import _json_safe, audit
from app.schemas.orders import (
    AllocationIn, BOMLineIn, ClientPOIn, ClientPOLineIn, DeliveryIn,
    RevisionIn, VendorPOIn, VendorPOLineIn, VendorRevisionIn,
)

ZERO = Decimal('0')
ONE_HUNDRED = Decimal('100')


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, 'A unique or database constraint was violated') from exc


def _project(db: Session, project_id: uuid.UUID) -> Project:
    obj = db.get(Project, project_id)
    if obj is None or obj.is_deleted:
=======
"""Order chain service: projects, client POs, client PO lines.

Enforces:
- Project numbering FO-YY-NNN (concurrency-safe via numbering service)
- Client PO status transitions: draft -> confirmed -> in_progress -> completed/cancelled
- Atomic import of client PO header + lines from CSV/XLSX
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import uuid
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.master import Fabricator, Project
from app.models.orders import ClientPO, ClientPOLine
from app.models.platform import AuditLog
from app.services.master_service import paginate, _get_fabricator_by_name, _get_finish_by_code
from app.services.numbering import NumberingService


class ClientPOStatusError(ValueError):
    pass


ALLOWED_TRANSITIONS = {
    'draft': {'confirmed', 'cancelled'},
    'confirmed': {'in_progress', 'cancelled'},
    'in_progress': {'completed', 'cancelled'},
    'completed': set(),
    'cancelled': set(),
}


def _audit(db: Session, entity_type: str, entity_id, action: str, actor_id, before=None, after=None):
    db.add(AuditLog(entity_type=entity_type, entity_id=str(entity_id), action=action,
                    actor_user_id=actor_id, before_json=before, after_json=after))


def _commit(db: Session):
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise


# ------------------------------------------------------------------ #
# Projects
# ------------------------------------------------------------------ #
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
    numbering = NumberingService(db)
    project_ref = data.project_ref or numbering.next_project_ref()

    if db.scalar(select(Project).where(Project.project_ref == project_ref)):
        raise HTTPException(409, 'project_ref already exists')

    fabricator = _get_fabricator_by_name(db, data.fabricator_name) if data.fabricator_name else None
    obj = Project(project_ref=project_ref, fabricator_id=fabricator.fabricator_id if fabricator else None,
                  name=data.name, status=data.status, start_date=data.start_date, notes=data.notes)
    db.add(obj)
    db.flush()
    _audit(db, 'projects', obj.project_id, 'create', actor_id, None, {
        'project_ref': obj.project_ref, 'name': obj.name, 'status': obj.status
    })
    _commit(db)
    db.refresh(obj)
    return obj


def get_project(db, project_id):
    obj = db.get(Project, project_id)
    if not obj or obj.is_deleted:
>>>>>>> 97c5127 (feat: Stage 2 - order chain, traceability, allocations, revisions, deliveries)
        raise HTTPException(404, 'Project not found')
    return obj


<<<<<<< HEAD
def _client_po(db: Session, client_po_id: uuid.UUID) -> ClientPO:
    obj = db.get(ClientPO, client_po_id)
    if obj is None or obj.is_deleted:
=======
def update_project(db, project_id, data, actor_id):
    obj = get_project(db, project_id)
    before = {'project_ref': obj.project_ref, 'name': obj.name, 'status': obj.status}
    if data.project_ref and data.project_ref != obj.project_ref:
        if db.scalar(select(Project).where(Project.project_ref == data.project_ref)):
            raise HTTPException(409, 'project_ref already exists')
        obj.project_ref = data.project_ref
    if data.name is not None:
        obj.name = data.name
    if data.status is not None:
        obj.status = data.status
    if data.start_date is not None:
        obj.start_date = data.start_date
    if data.notes is not None:
        obj.notes = data.notes
    _audit(db, 'projects', obj.project_id, 'update', actor_id, before, {
        'project_ref': obj.project_ref, 'name': obj.name, 'status': obj.status
    })
    _commit(db)
    db.refresh(obj)
    return obj


def soft_delete_project(db, project_id, actor_id):
    from app.services.master_service import soft_delete_project as _sdp
    return _sdp(db, project_id, actor_id)


# ------------------------------------------------------------------ #
# Client POs
# ------------------------------------------------------------------ #
def list_client_pos(db, q, status, page, page_size):
    stmt = select(ClientPO).where(ClientPO.is_deleted == False)  # noqa: E712
    if q:
        like = f'%{q}%'
        stmt = stmt.where(or_(ClientPO.po_no.ilike(like), ClientPO.internal_ref.ilike(like)))
    if status:
        stmt = stmt.where(ClientPO.status == status)
    stmt = stmt.order_by(ClientPO.po_no)
    return paginate(stmt, db, page, page_size)


def get_client_po(db, client_po_id):
    obj = db.get(ClientPO, _to_uuid(client_po_id))
    if not obj or obj.is_deleted:
>>>>>>> 97c5127 (feat: Stage 2 - order chain, traceability, allocations, revisions, deliveries)
        raise HTTPException(404, 'Client PO not found')
    return obj


<<<<<<< HEAD
def _vendor_po(db: Session, vendor_po_id: uuid.UUID) -> VendorPO:
    obj = db.get(VendorPO, vendor_po_id)
    if obj is None or obj.is_deleted:
        raise HTTPException(404, 'Vendor PO not found')
    return obj


def _client_line(db: Session, line_id: uuid.UUID) -> ClientPOLine:
    obj = db.get(ClientPOLine, line_id)
    if obj is None:
        raise HTTPException(404, 'Client PO line not found')
    return obj


def _vendor_line(db: Session, line_id: uuid.UUID) -> VendorPOLine:
    obj = db.get(VendorPOLine, line_id)
    if obj is None:
        raise HTTPException(404, 'Vendor PO line not found')
    return obj


def _vendor(db: Session, vendor_code: str) -> Vendor:
    obj = db.scalar(select(Vendor).where(
        Vendor.vendor_code == vendor_code, Vendor.is_deleted.is_(False)
    ))
    if obj is None:
        raise HTTPException(400, f'Unknown vendor_code: {vendor_code}')
    return obj


def _finish(db: Session, finish_code: str | None) -> Finish | None:
    if not finish_code:
        return None
    obj = db.scalar(select(Finish).where(
        Finish.finish_code == finish_code, Finish.is_deleted.is_(False)
    ))
    if obj is None:
        raise HTTPException(400, f'Unknown finish_code: {finish_code}')
    return obj


def _catalogue_item(db: Session, item_kind: str, item_code: str):
    models = {
        'profile': (Profile, Profile.die_no, 'profile_id', 'kg'),
        'gasket': (Gasket, Gasket.item_code, 'gasket_id', None),
        'thermal_break': (ThermalBreak, ThermalBreak.item_code, 'thermal_break_id', 'pcs'),
    }
    spec = models.get(item_kind)
    if spec is None:
        if item_kind == 'service':
            item = db.scalar(select(ServiceItem).where(
                ServiceItem.service_code == item_code,
                ServiceItem.is_deleted.is_(False),
                ServiceItem.is_active.is_(True),
            ))
            if item is None:
                raise HTTPException(400, f'Unknown active service_code: {item_code}')
            return item, item.service_item_id, item.unit
        raise HTTPException(400, f'Unsupported item_kind: {item_kind}')
    model, code_column, id_attribute, default_unit = spec
    item = db.scalar(select(model).where(
        code_column == item_code, model.is_deleted.is_(False)
    ))
    if item is None:
        raise HTTPException(400, f'Unknown {item_kind} item_code: {item_code}')
    unit = item.unit if item_kind == 'gasket' else default_unit
    return item, getattr(item, id_attribute), unit


def _check_finish(db: Session, item: Any, item_kind: str, finish: Finish | None) -> None:
    if finish is None:
        return
    if item_kind == 'service':
        return
    if item_kind != 'profile':
        raise HTTPException(400, 'A finish can only be assigned to a profile line')
    if finish not in item.allowed_finishes:
        raise HTTPException(400, f'Finish {finish.finish_code} is not allowed for {item.die_no}')


def _next_number(db: Session, model, column, prefix: str, digits: int) -> str:
    values = db.scalars(select(column).where(column.like(f'{prefix}%'))).all()
    sequence = 1
    for value in values:
        suffix = value[len(prefix):]
        if suffix.isdigit():
            sequence = max(sequence, int(suffix) + 1)
    return f'{prefix}{sequence:0{digits}d}'


def _client_line_dict(line: ClientPOLine, finish: Finish | None = None) -> dict:
    return {
        'client_po_line_id': str(line.client_po_line_id),
        'line_no': line.line_no,
        'item_kind': line.item_kind,
        'item_code': line.item_code,
        'finish_code': finish.finish_code if finish else None,
        'qty': line.qty,
        'length_mm': line.length_mm,
        'unit': line.uom,
        'rate': line.rate_inr,
        'gst_pct': line.gst_pct,
        'state_code': line.state_code,
        'notes': line.notes,
        'status': line.status,
    }


def _vendor_line_dict(line: VendorPOLine, finish: Finish | None = None,
                      vendor: Vendor | None = None) -> dict:
    buyer_state = line.state_code
    vendor_state = vendor.gstin[:2] if vendor and vendor.gstin and len(vendor.gstin) >= 2 else None
    gst_pct = line.gst_pct
    if buyer_state and vendor_state and buyer_state == vendor_state:
        gst = {'cgst_pct': gst_pct / 2, 'sgst_pct': gst_pct / 2, 'igst_pct': ZERO}
    else:
        gst = {'cgst_pct': ZERO, 'sgst_pct': ZERO, 'igst_pct': gst_pct}
    return {
        'vendor_po_line_id': str(line.vendor_po_line_id),
        'line_no': line.line_no,
        'line_type': 'service' if line.item_kind == 'service' else 'material',
        'item_kind': line.item_kind,
        'item_code': line.item_code,
        'finish_code': finish.finish_code if finish else None,
        'qty': line.qty,
        'length_mm': line.length_mm,
        'unit': line.uom,
        'rate': line.rate_inr,
        'gst_pct': gst_pct,
        'gst_breakdown': gst,
        'state_code': line.state_code,
        'parent_line_id': str(line.parent_line_id) if line.parent_line_id else None,
        'notes': line.notes,
        'status': line.status,
    }


def _client_po_dict(db: Session, po: ClientPO, include_lines: bool = True) -> dict:
    project = db.get(Project, po.project_id) if po.project_id else None
    fabricator = db.get(Fabricator, po.fabricator_id) if po.fabricator_id else None
    result = {
        'client_po_id': str(po.client_po_id),
        'po_no': po.po_no,
        'po_date': po.po_date,
        'project_id': str(po.project_id) if po.project_id else None,
        'project_ref': project.project_ref if project else None,
        'fabricator_name': fabricator.name if fabricator else None,
        'status': po.status,
        'current_revision_no': po.current_revision_no,
        'notes': po.notes,
    }
    if include_lines:
        lines = db.scalars(select(ClientPOLine).where(
            ClientPOLine.client_po_id == po.client_po_id
        ).order_by(ClientPOLine.line_no)).all()
        result['lines'] = [
            _client_line_dict(line, db.get(Finish, line.finish_id) if line.finish_id else None)
            for line in lines
        ]
    return result


def _vendor_po_dict(db: Session, po: VendorPO, include_lines: bool = True) -> dict:
    project = db.get(Project, po.project_id) if po.project_id else None
    vendor = db.get(Vendor, po.vendor_id)
    result = {
        'vendor_po_id': str(po.vendor_po_id),
        'po_no': po.po_no,
        'po_date': po.po_date,
        'vendor_id': str(po.vendor_id),
        'vendor_code': vendor.vendor_code if vendor else None,
        'vendor_name': vendor.name if vendor else None,
        'project_id': str(po.project_id) if po.project_id else None,
        'project_ref': project.project_ref if project else None,
        'status': po.status,
        'current_revision_no': po.current_revision_no,
        'notes': po.notes,
    }
    if include_lines:
        lines = db.scalars(select(VendorPOLine).where(
            VendorPOLine.vendor_po_id == po.vendor_po_id
        ).order_by(VendorPOLine.line_no)).all()
        result['lines'] = [
            _vendor_line_dict(line, db.get(Finish, line.finish_id) if line.finish_id else None, vendor)
            for line in lines
        ]
    return result


def list_projects(db: Session) -> list[dict]:
    rows = db.scalars(select(Project).where(Project.is_deleted.is_(False)).order_by(Project.project_ref)).all()
    return [{
        'project_id': str(row.project_id),
        'project_ref': row.project_ref,
        'name': row.name,
        'fabricator_name': row.fabricator.name if row.fabricator else None,
        'status': row.status,
        'start_date': row.start_date,
        'notes': row.notes,
    } for row in rows]


def project_detail(db: Session, project_id: uuid.UUID) -> dict:
    project = _project(db, project_id)
    result = {
        'project_id': str(project.project_id),
        'project_ref': project.project_ref,
        'name': project.name,
        'fabricator_name': project.fabricator.name if project.fabricator else None,
        'status': project.status,
        'start_date': project.start_date,
        'notes': project.notes,
        'client_pos': [],
        'vendor_pos': [],
    }
    for po in db.scalars(select(ClientPO).where(ClientPO.project_id == project_id).order_by(ClientPO.po_no)):
        result['client_pos'].append(_client_po_dict(db, po, include_lines=False))
    for po in db.scalars(select(VendorPO).where(VendorPO.project_id == project_id).order_by(VendorPO.po_no)):
        result['vendor_pos'].append(_vendor_po_dict(db, po, include_lines=False))
    return result


def list_client_pos(db: Session, project_id: uuid.UUID | None = None) -> list[dict]:
    stmt = select(ClientPO).where(ClientPO.is_deleted.is_(False)).order_by(ClientPO.po_no)
    if project_id:
        stmt = stmt.where(ClientPO.project_id == project_id)
    return [_client_po_dict(db, po, include_lines=False) for po in db.scalars(stmt)]


def client_po_detail(db: Session, client_po_id: uuid.UUID) -> dict:
    return _client_po_dict(db, _client_po(db, client_po_id))


def _client_line_from_input(db: Session, po: ClientPO, data: ClientPOLineIn,
                            line_no: int) -> ClientPOLine:
    item, item_ref_id, _ = _catalogue_item(db, data.item_kind, data.item_code)
    finish = _finish(db, data.finish_code)
    _check_finish(db, item, data.item_kind, finish)
    return ClientPOLine(
        client_po_id=po.client_po_id,
        line_no=line_no,
        item_kind=data.item_kind,
        item_code=data.item_code,
        item_ref_id=item_ref_id,
        finish_id=finish.finish_id if finish else None,
        qty=data.qty,
        length_mm=data.length_mm,
        uom=data.unit,
        rate_inr=data.rate,
        gst_pct=data.gst_pct,
        state_code=data.state_code.upper() if data.state_code else None,
        notes=data.notes,
        status=data.status,
    )


def create_client_po(db: Session, data: ClientPOIn, actor_id: uuid.UUID) -> dict:
    try:
        if db.scalar(select(ClientPO).where(ClientPO.po_no == data.po_no)):
            raise HTTPException(409, 'Client PO number already exists; create a revision instead')
        project = _project(db, data.project_id)
        po = ClientPO(
            po_no=data.po_no,
            po_date=data.po_date,
            project_id=project.project_id,
            fabricator_id=project.fabricator_id,
            status='draft',
            notes=data.notes,
        )
        db.add(po)
        db.flush()
        seen: set[int] = set()
        for index, line_data in enumerate(data.lines, 1):
            line_no = line_data.line_no or index
            if line_no in seen:
                raise HTTPException(400, f'Duplicate client PO line_no: {line_no}')
            seen.add(line_no)
            db.add(_client_line_from_input(db, po, line_data, line_no))
        db.flush()
        audit(db, 'client_pos', po.client_po_id, 'create', actor_id, None, _client_po_dict(db, po))
        _commit(db)
        return _client_po_dict(db, po)
    except Exception:
        db.rollback()
        raise


def transition_client_po(db: Session, client_po_id: uuid.UUID, new_status: str,
                         actor_id: uuid.UUID) -> dict:
    transitions = {
        'draft': {'confirmed', 'cancelled'},
        'confirmed': {'in_progress', 'cancelled'},
        'in_progress': {'completed', 'cancelled'},
        'completed': set(),
        'cancelled': set(),
    }
    try:
        po = db.scalar(select(ClientPO).where(
            ClientPO.client_po_id == client_po_id
        ).with_for_update())
        if po is None or po.is_deleted:
            raise HTTPException(404, 'Client PO not found')
        if new_status not in transitions.get(po.status, set()):
            raise HTTPException(409, f'Client PO cannot transition from {po.status} to {new_status}')
        if new_status == 'completed':
            trace = trace_client_po(db, po.client_po_id)
            if trace['fulfilment_pct'] < ONE_HUNDRED:
                raise HTTPException(409, 'Client PO cannot be completed before all ordered quantity is delivered')
        before = {'status': po.status}
        po.status = new_status
        after = {'status': po.status}
        audit(db, 'client_pos', po.client_po_id, 'status_change', actor_id, before, after)
        _commit(db)
        return _client_po_dict(db, po)
    except Exception:
        db.rollback()
        raise


def _bom_line_view(db: Session, line: BOMLine) -> dict:
    profile = None
    if line.item_kind == 'profile':
        profile = db.scalar(select(Profile).where(Profile.profile_id == line.item_ref_id))
    weight = None
    if profile is not None and line.length_mm is not None:
        weight = profile.weight_kg_per_m * line.length_mm / Decimal('1000') * line.qty
    finish = db.get(Finish, line.finish_id) if line.finish_id else None
    return {
        'bom_line_id': str(line.bom_line_id),
        'source_client_po_line_id': str(line.source_client_po_line_id) if line.source_client_po_line_id else None,
        'item_kind': line.item_kind,
        'item_code': line.item_code,
        'finish_code': finish.finish_code if finish else None,
        'qty': line.qty,
        'length_mm': line.length_mm,
        'wastage_pct': line.wastage_pct,
        'derived_qty': line.derived_qty,
        'weight_kg': weight,
        'coating_area_sqm': None,
        'source': line.source,
        'status': line.status,
    }


def bom_for_client_po(db: Session, client_po_id: uuid.UUID, actor_id: uuid.UUID) -> list[dict]:
    po = _client_po(db, client_po_id)
    existing = {line.source_client_po_line_id: line for line in db.scalars(select(BOMLine).where(
        BOMLine.project_id == po.project_id,
        BOMLine.source_client_po_line_id.is_not(None),
    ))}
    result = []
    for client_line in db.scalars(select(ClientPOLine).where(
        ClientPOLine.client_po_id == po.client_po_id,
        ClientPOLine.status != 'cancelled',
    ).order_by(ClientPOLine.line_no)):
        bom_line = existing.get(client_line.client_po_line_id)
        if bom_line is None:
            bom_line = BOMLine(
                project_id=po.project_id,
                source_client_po_line_id=client_line.client_po_line_id,
                item_kind=client_line.item_kind,
                item_code=client_line.item_code,
                item_ref_id=client_line.item_ref_id,
                finish_id=client_line.finish_id,
                qty=client_line.qty,
                length_mm=client_line.length_mm,
                source='client_po',
                status='draft',
            )
            db.add(bom_line)
            db.flush()
            audit(db, 'bom_lines', bom_line.bom_line_id, 'create', actor_id, None, _bom_line_view(db, bom_line))
        result.append(_bom_line_view(db, bom_line))
    _commit(db)
    return result


def create_bom_line(db: Session, project_id: uuid.UUID, data: BOMLineIn,
                    actor_id: uuid.UUID) -> dict:
    try:
        project = _project(db, project_id)
        item_kind = 'profile'
        if data.source_client_po_line_id:
            source_line = _client_line(db, data.source_client_po_line_id)
            source_po = _client_po(db, source_line.client_po_id)
            if source_po.project_id != project.project_id:
                raise HTTPException(400, 'Source client line belongs to another project')
            item_kind = source_line.item_kind
        item, item_ref_id, _ = _catalogue_item(db, item_kind, data.item_code)
        finish = _finish(db, data.finish_code)
        _check_finish(db, item, item_kind, finish)
        line = BOMLine(
            project_id=project.project_id,
            source_client_po_line_id=data.source_client_po_line_id,
            item_kind=item_kind,
            item_code=data.item_code,
            item_ref_id=item_ref_id,
            finish_id=finish.finish_id if finish else None,
            qty=data.qty,
            length_mm=data.length_mm,
            wastage_pct=data.wastage_pct,
            source='manual',
            status='draft',
        )
        db.add(line)
        db.flush()
        view = _bom_line_view(db, line)
        audit(db, 'bom_lines', line.bom_line_id, 'create', actor_id, None, view)
        _commit(db)
        return view
    except Exception:
        db.rollback()
        raise


def list_bom(db: Session, project_id: uuid.UUID) -> list[dict]:
    _project(db, project_id)
    rows = db.scalars(select(BOMLine).where(
        BOMLine.project_id == project_id
    ).order_by(BOMLine.created_at, BOMLine.bom_line_id)).all()
    return [_bom_line_view(db, row) for row in rows]


def _suggestions(db: Session, item_kind: str, item_code: str, finish_code: str | None,
                 unit: str | None = None) -> list[dict]:
    finish = _finish(db, finish_code)
    today = date.today()
    stmt = select(VendorRate, Vendor).join(Vendor, Vendor.vendor_id == VendorRate.vendor_id).where(
        VendorRate.item_kind == item_kind,
        VendorRate.item_code == item_code,
        VendorRate.finish_id == (finish.finish_id if finish else None),
        VendorRate.is_deleted.is_(False),
        Vendor.is_deleted.is_(False),
        VendorRate.valid_from <= today,
        (VendorRate.valid_to.is_(None) | (VendorRate.valid_to >= today)),
    )
    if unit:
        stmt = stmt.where(VendorRate.unit == unit)
    rows = db.execute(stmt).all()
    rows.sort(key=lambda row: (row[0].rate_inr,
                               row[1].lead_time_days if row[1].lead_time_days is not None else 10**9,
                               row[1].vendor_code))
    return [{
        'vendor_code': vendor.vendor_code,
        'vendor_name': vendor.name,
        'vendor_rate_id': str(rate.vendor_rate_id),
        'item_code': rate.item_code,
        'item_kind': rate.item_kind,
        'finish_code': finish.finish_code if finish else None,
        'rate': rate.rate_inr,
        'unit': rate.unit,
        'lead_time_days': vendor.lead_time_days,
    } for rate, vendor in rows]


def suggest_vendor_rates(db: Session, item_kind: str, item_code: str,
                         finish_code: str | None, unit: str | None) -> dict:
    suggestions = _suggestions(db, item_kind, item_code, finish_code, unit)
    return {'suggested': suggestions[0] if suggestions else None, 'alternatives': suggestions}


def list_vendor_pos(db: Session, project_id: uuid.UUID | None = None) -> list[dict]:
    stmt = select(VendorPO).where(VendorPO.is_deleted.is_(False)).order_by(VendorPO.po_no)
    if project_id:
        stmt = stmt.where(VendorPO.project_id == project_id)
    return [_vendor_po_dict(db, po, include_lines=False) for po in db.scalars(stmt)]


def vendor_po_detail(db: Session, vendor_po_id: uuid.UUID) -> dict:
    return _vendor_po_dict(db, _vendor_po(db, vendor_po_id))


def _vendor_line_from_input(db: Session, po: VendorPO, data: VendorPOLineIn,
                            line_no: int, vendor: Vendor) -> VendorPOLine:
    if data.line_type == 'service' and data.item_kind != 'service':
        raise HTTPException(400, 'Service lines must use item_kind=service')
    if data.line_type == 'material' and data.item_kind == 'service':
        raise HTTPException(400, 'Material lines cannot use item_kind=service')
    item, item_ref_id, default_unit = _catalogue_item(db, data.item_kind, data.item_code)
    finish = _finish(db, data.finish_code)
    _check_finish(db, item, data.item_kind, finish)
    rate = data.rate
    if rate is None:
        matches = db.scalars(select(VendorRate).where(
            VendorRate.vendor_id == vendor.vendor_id,
            VendorRate.item_kind == data.item_kind,
            VendorRate.item_code == data.item_code,
            VendorRate.finish_id == (finish.finish_id if finish else None),
            VendorRate.unit == data.unit,
            VendorRate.is_deleted.is_(False),
            VendorRate.valid_from <= date.today(),
            (VendorRate.valid_to.is_(None) | (VendorRate.valid_to >= date.today())),
        ).order_by(VendorRate.rate_inr)).first()
        if matches:
            rate = matches.rate_inr
    return VendorPOLine(
        vendor_po_id=po.vendor_po_id,
        line_no=line_no,
        item_kind=data.item_kind,
        item_code=data.item_code,
        item_ref_id=item_ref_id,
        service_item_id=item_ref_id if data.item_kind == 'service' else None,
        finish_id=finish.finish_id if finish else None,
        qty=data.qty,
        length_mm=data.length_mm,
        uom=data.unit or default_unit,
        rate_inr=rate,
        gst_pct=data.gst_pct,
        state_code=data.state_code.upper() if data.state_code else None,
        notes=data.notes,
        status=data.status,
    )


def create_vendor_po(db: Session, data: VendorPOIn, actor_id: uuid.UUID) -> dict:
    try:
        project = _project(db, data.project_id)
        vendor = _vendor(db, data.vendor_code)
        year = date.today().strftime('%y')
        po_no = _next_number(db, VendorPO, VendorPO.po_no, f'VPO-{year}-', 4)
        po = VendorPO(
            po_no=po_no,
            po_date=data.po_date,
            vendor_id=vendor.vendor_id,
            project_id=project.project_id,
            status='draft',
            notes=data.notes,
        )
        db.add(po)
        db.flush()
        line_numbers: set[int] = set()
        lines_by_no: dict[int, VendorPOLine] = {}
        input_lines = []
        for index, line_data in enumerate(data.lines, 1):
            line_no = line_data.line_no or index
            if line_no in line_numbers:
                raise HTTPException(400, f'Duplicate vendor PO line_no: {line_no}')
            line_numbers.add(line_no)
            if line_data.line_type == 'service' and line_data.parent_line_id is None and line_data.parent_line_no is None:
                raise HTTPException(400, 'Service lines require parent_line_id or parent_line_no')
            line = _vendor_line_from_input(db, po, line_data, line_no, vendor)
            db.add(line)
            lines_by_no[line_no] = line
            input_lines.append((line, line_data))
        db.flush()
        for line, line_data in input_lines:
            if line_data.parent_line_no is not None:
                parent = lines_by_no.get(line_data.parent_line_no)
                if parent is None:
                    raise HTTPException(400, f'Unknown parent_line_no: {line_data.parent_line_no}')
                line.parent_line_id = parent.vendor_po_line_id
            elif line_data.parent_line_id is not None:
                line.parent_line_id = line_data.parent_line_id
        db.flush()
        for line, _ in input_lines:
            if line.item_kind == 'service':
                _validate_service_line(db, line)
        result = _vendor_po_dict(db, po)
        audit(db, 'vendor_pos', po.vendor_po_id, 'create', actor_id, None, result)
        _commit(db)
        return _vendor_po_dict(db, po)
    except Exception:
        db.rollback()
        raise


def _parent_allocations(db: Session, parent: VendorPOLine) -> list[tuple[POLineAllocation, ClientPOLine]]:
    rows = db.execute(select(POLineAllocation, ClientPOLine).join(
        ClientPOLine, ClientPOLine.client_po_line_id == POLineAllocation.client_po_line_id
    ).where(POLineAllocation.vendor_po_line_id == parent.vendor_po_line_id)).all()
    return [(allocation, client_line) for allocation, client_line in rows]


def _applicable_wastage(db: Session, client_line_id: uuid.UUID) -> Decimal:
    value = db.scalar(select(func.max(BOMLine.wastage_pct)).where(
        BOMLine.source_client_po_line_id == client_line_id
    ))
    return value or ZERO


def _service_coverage(db: Session, parent: VendorPOLine) -> tuple[Decimal, Decimal]:
    allocations = _parent_allocations(db, parent)
    if not allocations:
        raise HTTPException(409, f'Parent material line {parent.line_no} has no client allocations')
    client_lines = [client_line for _, client_line in allocations]
    if any(line.uom != parent.uom for line in client_lines):
        raise HTTPException(409, 'Service parent and client allocation units must match')
    allocated_qty = ZERO
    wastage_adjusted = ZERO
    for allocation, client_line in allocations:
        allocated_qty += allocation.allocated_qty
        wastage_adjusted += allocation.allocated_qty * (
            Decimal('1') + _applicable_wastage(db, client_line.client_po_line_id) / ONE_HUNDRED
        )
    allowance_factor = wastage_adjusted / allocated_qty
    service_lines = db.scalars(select(VendorPOLine).where(
        VendorPOLine.parent_line_id == parent.vendor_po_line_id,
        VendorPOLine.item_kind == 'service',
        VendorPOLine.status != 'cancelled',
    )).all()
    service_total = sum(
        (_convert_to_parent_units(db, service_line, parent, service_line.qty)
         for service_line in service_lines),
        ZERO,
    )
    return service_total, parent.qty * allowance_factor


def _convert_to_parent_units(db: Session, service_line: VendorPOLine,
                             parent: VendorPOLine, quantity: Decimal) -> Decimal:
    if service_line.uom == parent.uom:
        return quantity
    if parent.item_kind != 'profile' or parent.length_mm is None:
        raise HTTPException(400, 'Service and parent units differ and no conversion is available')
    profile = db.get(Profile, parent.item_ref_id)
    if profile is None:
        raise HTTPException(400, 'Profile data is required to convert service quantity')
    kg_per_m = profile.weight_kg_per_m
    metres_per_piece = parent.length_mm / Decimal('1000')
    kg_per_piece = kg_per_m * metres_per_piece
    conversions = {
        ('kg', 'pcs'): lambda: quantity / kg_per_piece,
        ('pcs', 'kg'): lambda: quantity * kg_per_piece,
        ('m', 'pcs'): lambda: quantity / metres_per_piece,
        ('pcs', 'm'): lambda: quantity * metres_per_piece,
        ('kg', 'm'): lambda: quantity / kg_per_m,
        ('m', 'kg'): lambda: quantity * kg_per_m,
    }
    convert = conversions.get((service_line.uom, parent.uom))
    if convert is None or kg_per_piece <= 0:
        raise HTTPException(400, 'Service and parent units differ and no conversion is available')
    return convert()


def _validate_service_line(db: Session, line: VendorPOLine) -> tuple[VendorPOLine, Decimal, Decimal]:
    if line.parent_line_id is None:
        raise HTTPException(400, f'Service line {line.line_no} requires a parent material line')
    parent = _vendor_line(db, line.parent_line_id)
    parent_po = _vendor_po(db, parent.vendor_po_id)
    service_po = _vendor_po(db, line.vendor_po_id)
    if parent.item_kind != 'profile' or parent.finish_id is not None:
        raise HTTPException(400, 'Service parent must be a bare material line')
    service_item = db.get(ServiceItem, line.service_item_id) if line.service_item_id else None
    if service_item is None or service_item.category not in {'powder_coating', 'anodising'}:
        raise HTTPException(400, 'A parent-linked service line must be a coating service item')
    if parent_po.project_id != service_po.project_id:
        raise HTTPException(400, 'Service parent and service line must belong to the same project')
    allocations = _parent_allocations(db, parent)
    if not allocations:
        raise HTTPException(409, 'Service parent must be allocated to at least one client line')
    client_finishes = {allocation.finish_id for _, allocation in allocations}
    if client_finishes != {line.finish_id}:
        raise HTTPException(400, 'Service finish must match the finish of all client lines allocated to its parent')
    if any(client_line.status == 'cancelled' for _, client_line in allocations):
        raise HTTPException(409, 'Service parent cannot cover a cancelled client line')
    service_total, allowed = _service_coverage(db, parent)
    if service_total > allowed:
        raise HTTPException(409, f'Service quantity {service_total} exceeds parent coverage {allowed}')
    return parent, service_total, allowed


def create_allocation(db: Session, data: AllocationIn, actor_id: uuid.UUID) -> dict:
    try:
        client_po_id = db.scalar(select(ClientPOLine.client_po_id).where(
            ClientPOLine.client_po_line_id == data.client_po_line_id
        ))
        vendor_po_id = db.scalar(select(VendorPOLine.vendor_po_id).where(
            VendorPOLine.vendor_po_line_id == data.vendor_po_line_id
        ))
        if client_po_id is None:
            raise HTTPException(404, 'Client PO line not found')
        if vendor_po_id is None:
            raise HTTPException(404, 'Vendor PO line not found')
        client_po = db.scalar(select(ClientPO).where(
            ClientPO.client_po_id == client_po_id
        ).with_for_update())
        po = db.scalar(select(VendorPO).where(
            VendorPO.vendor_po_id == vendor_po_id
        ).with_for_update())
        if client_po is None or client_po.is_deleted:
            raise HTTPException(404, 'Client PO not found')
        if po is None or po.is_deleted:
            raise HTTPException(404, 'Vendor PO not found')
        client_line = db.scalar(select(ClientPOLine).where(
            ClientPOLine.client_po_line_id == data.client_po_line_id
        ).with_for_update())
        vendor_line = db.scalar(select(VendorPOLine).where(
            VendorPOLine.vendor_po_line_id == data.vendor_po_line_id
        ).with_for_update())
        if client_line is None:
            raise HTTPException(404, 'Client PO line not found')
        if vendor_line is None:
            raise HTTPException(404, 'Vendor PO line not found')
        if vendor_line.item_kind == 'service':
            raise HTTPException(400, 'Service lines are allocated through their parent material line')
        if po.status not in {'draft', 'pending_approval'}:
            raise HTTPException(409, 'Allocations can only be changed before a vendor PO is issued')
        if vendor_line.status == 'cancelled' or client_line.status == 'cancelled':
            raise HTTPException(409, 'Cancelled lines cannot receive allocations')
        if po.project_id != client_po.project_id:
            raise HTTPException(400, 'Allocation crosses project boundaries')
        same_item = (vendor_line.item_kind, vendor_line.item_code) == (
            client_line.item_kind, client_line.item_code
        )
        same_finish = vendor_line.finish_id == client_line.finish_id
        bare_profile_for_coating = (
            vendor_line.item_kind == 'profile'
            and vendor_line.finish_id is None
            and client_line.finish_id is not None
        )
        if not same_item or not (same_finish or bare_profile_for_coating):
            raise HTTPException(400, 'Vendor and client line item/finish mismatch')
        existing = db.scalar(select(POLineAllocation).where(
            POLineAllocation.vendor_po_line_id == vendor_line.vendor_po_line_id,
            POLineAllocation.client_po_line_id == client_line.client_po_line_id,
        ))
        if existing:
            raise HTTPException(409, 'Allocation already exists for this vendor/client line pair')
        vendor_total = db.scalar(select(func.coalesce(func.sum(POLineAllocation.allocated_qty), 0)).where(
            POLineAllocation.vendor_po_line_id == vendor_line.vendor_po_line_id
        )) or ZERO
        client_total = db.scalar(select(func.coalesce(func.sum(POLineAllocation.allocated_qty), 0)).where(
            POLineAllocation.client_po_line_id == client_line.client_po_line_id
        )) or ZERO
        if vendor_total + data.qty_allocated > vendor_line.qty:
            raise HTTPException(409, f'Allocation exceeds vendor line remaining quantity {vendor_line.qty - vendor_total}')
        if client_total + data.qty_allocated > client_line.qty:
            raise HTTPException(409, f'Allocation exceeds client line remaining quantity {client_line.qty - client_total}')
        if data.allocated_length_mm is not None and vendor_line.length_mm is not None:
            current_length = db.scalar(select(func.coalesce(func.sum(POLineAllocation.allocated_length_mm), 0)).where(
                POLineAllocation.vendor_po_line_id == vendor_line.vendor_po_line_id
            )) or ZERO
            if current_length + data.allocated_length_mm > vendor_line.length_mm:
                raise HTTPException(409, 'Allocated length exceeds vendor line length')
        if data.allocated_length_mm is not None and client_line.length_mm is not None:
            current_length = db.scalar(select(func.coalesce(func.sum(POLineAllocation.allocated_length_mm), 0)).where(
                POLineAllocation.client_po_line_id == client_line.client_po_line_id
            )) or ZERO
            if current_length + data.allocated_length_mm > client_line.length_mm:
                raise HTTPException(409, 'Allocated length exceeds client line length')
        allocation = POLineAllocation(
            vendor_po_line_id=vendor_line.vendor_po_line_id,
            client_po_line_id=client_line.client_po_line_id,
            allocated_qty=data.qty_allocated,
            allocated_length_mm=data.allocated_length_mm,
            note=data.note,
        )
        db.add(allocation)
        db.flush()
        result = {
            'allocation_id': str(allocation.allocation_id),
            'vendor_po_line_id': str(vendor_line.vendor_po_line_id),
            'client_po_line_id': str(client_line.client_po_line_id),
            'qty_allocated': allocation.allocated_qty,
            'allocated_length_mm': allocation.allocated_length_mm,
        }
        audit(db, 'po_line_allocations', allocation.allocation_id, 'create', actor_id, None, result)
        _commit(db)
        return result
    except Exception:
        db.rollback()
        raise


def unallocated_quantities(db: Session, client_po_id: uuid.UUID) -> list[dict]:
    po = _client_po(db, client_po_id)
    lines = db.scalars(select(ClientPOLine).where(
        ClientPOLine.client_po_id == po.client_po_id,
        ClientPOLine.status != 'cancelled',
    ).order_by(ClientPOLine.line_no)).all()
    report = []
    for line in lines:
        allocated = db.scalar(select(func.coalesce(func.sum(POLineAllocation.allocated_qty), 0))
                              .join(VendorPOLine, VendorPOLine.vendor_po_line_id == POLineAllocation.vendor_po_line_id)
                              .join(VendorPO, VendorPO.vendor_po_id == VendorPOLine.vendor_po_id)
                              .where(POLineAllocation.client_po_line_id == line.client_po_line_id,
                                     VendorPO.status.in_(['issued', 'partially_delivered', 'delivered']))) or ZERO
        report.append({
            **_client_line_dict(line, db.get(Finish, line.finish_id) if line.finish_id else None),
            'allocated_qty': allocated,
            'unallocated_qty': max(ZERO, line.qty - allocated),
        })
    return report


def add_vendor_po_line(db: Session, vendor_po_id: uuid.UUID, data: VendorPOLineIn,
                      actor_id: uuid.UUID) -> dict:
    try:
        po = _vendor_po(db, vendor_po_id)
        if po.status not in {'draft', 'pending_approval'}:
            raise HTTPException(409, 'Lines can only be added before a vendor PO is issued')
        vendor = db.get(Vendor, po.vendor_id)
        next_line_no = (db.scalar(select(func.max(VendorPOLine.line_no)).where(
            VendorPOLine.vendor_po_id == po.vendor_po_id
        )) or 0) + 1
        line_no = data.line_no or next_line_no
        if db.scalar(select(VendorPOLine.vendor_po_line_id).where(
            VendorPOLine.vendor_po_id == po.vendor_po_id,
            VendorPOLine.line_no == line_no,
        )):
            raise HTTPException(409, f'vendor PO line_no {line_no} already exists')
        line = _vendor_line_from_input(db, po, data, line_no, vendor)
        if data.parent_line_no is not None:
            parent = db.scalar(select(VendorPOLine).where(
                VendorPOLine.vendor_po_id == po.vendor_po_id,
                VendorPOLine.line_no == data.parent_line_no,
            ))
            if parent is None:
                raise HTTPException(400, f'Unknown parent_line_no: {data.parent_line_no}')
            line.parent_line_id = parent.vendor_po_line_id
        else:
            line.parent_line_id = data.parent_line_id
        db.add(line)
        db.flush()
        if line.item_kind == 'service':
            _validate_service_line(db, line)
        result = _vendor_line_dict(line, db.get(Finish, line.finish_id) if line.finish_id else None, vendor)
        audit(db, 'vendor_po_lines', line.vendor_po_line_id, 'create', actor_id, None, result)
        _commit(db)
        return result
    except Exception:
        db.rollback()
        raise


def _check_material_allocations(db: Session, po: VendorPO) -> None:
    lines = db.scalars(select(VendorPOLine).where(
        VendorPOLine.vendor_po_id == po.vendor_po_id,
        VendorPOLine.status != 'cancelled',
    )).all()
    errors = []
    for line in lines:
        if line.item_kind == 'service':
            continue
        count = db.scalar(select(func.count()).select_from(POLineAllocation).where(
            POLineAllocation.vendor_po_line_id == line.vendor_po_line_id
        )) or 0
        if count == 0:
            errors.append(f'{po.po_no}, line {line.line_no}')
    if errors:
        raise HTTPException(409, 'Unallocated material lines: ' + ', '.join(errors))


def submit_vendor_po(db: Session, vendor_po_id: uuid.UUID, actor_id: uuid.UUID) -> dict:
    try:
        po = db.scalar(select(VendorPO).where(
            VendorPO.vendor_po_id == vendor_po_id
        ).with_for_update())
        if po is None or po.is_deleted:
            raise HTTPException(404, 'Vendor PO not found')
        if po.status != 'draft':
            raise HTTPException(409, f'Vendor PO cannot be submitted from {po.status}')
        before = {'status': po.status}
        po.status = 'pending_approval'
        audit(db, 'vendor_pos', po.vendor_po_id, 'status_change', actor_id, before, {'status': po.status})
        _commit(db)
        return _vendor_po_dict(db, po)
    except Exception:
        db.rollback()
        raise


def approve_vendor_po(db: Session, vendor_po_id: uuid.UUID, actor_id: uuid.UUID) -> dict:
    try:
        po = db.scalar(select(VendorPO).where(
            VendorPO.vendor_po_id == vendor_po_id
        ).with_for_update())
        if po is None or po.is_deleted:
            raise HTTPException(404, 'Vendor PO not found')
        if po.status != 'pending_approval':
            raise HTTPException(409, f'Vendor PO cannot be issued from {po.status}')
        _check_material_allocations(db, po)
        lines = db.scalars(select(VendorPOLine).where(
            VendorPOLine.vendor_po_id == po.vendor_po_id,
            VendorPOLine.status != 'cancelled',
            VendorPOLine.item_kind == 'service',
        )).all()
        for line in lines:
            parent, _, _ = _validate_service_line(db, line)
            parent_po = _vendor_po(db, parent.vendor_po_id)
            if parent_po.status not in {'issued', 'partially_delivered', 'delivered'} and parent_po.vendor_po_id != po.vendor_po_id:
                raise HTTPException(409, f'Service line {line.line_no} parent PO {parent_po.po_no} is not issued')
            if parent_po.vendor_po_id == po.vendor_po_id and parent_po.status != 'pending_approval':
                raise HTTPException(409, 'Service and parent lines must be issued in the same approval action')
        before = {'status': po.status}
        po.status = 'issued'
        audit(db, 'vendor_pos', po.vendor_po_id, 'status_change', actor_id, before, {'status': po.status})
        _commit(db)
        return _vendor_po_dict(db, po)
    except Exception:
        db.rollback()
        raise


def cancel_vendor_po(db: Session, vendor_po_id: uuid.UUID, actor_id: uuid.UUID) -> dict:
    try:
        po = db.scalar(select(VendorPO).where(
            VendorPO.vendor_po_id == vendor_po_id
        ).with_for_update())
        if po is None or po.is_deleted:
            raise HTTPException(404, 'Vendor PO not found')
        if po.status not in {'draft', 'pending_approval', 'issued', 'partially_delivered'}:
            raise HTTPException(409, 'Delivered or cancelled vendor POs cannot be cancelled')
        before = {'status': po.status}
        po.status = 'cancelled'
        for line in db.scalars(select(VendorPOLine).where(VendorPOLine.vendor_po_id == po.vendor_po_id)):
            line_before = {'status': line.status}
            line.status = 'cancelled'
            audit(db, 'vendor_po_lines', line.vendor_po_line_id, 'cancel', actor_id, line_before, {'status': line.status})
            for service_line in db.scalars(select(VendorPOLine).where(
                VendorPOLine.parent_line_id == line.vendor_po_line_id,
                VendorPOLine.item_kind == 'service',
                VendorPOLine.status != 'cancelled',
            )):
                alert = ImpactAlert(
                    project_id=po.project_id,
                    trigger_kind='vendor_parent_cancelled',
                    trigger_entity_id=line.vendor_po_line_id,
                    affected_entity_kind='vendor_po_line',
                    affected_entity_id=service_line.vendor_po_line_id,
                    severity='warning',
                    message=f'Parent vendor PO {po.po_no} was cancelled; review coating line {service_line.line_no}',
                    status='open',
                    details={'parent_line_id': str(line.vendor_po_line_id),
                             'service_line_id': str(service_line.vendor_po_line_id)},
                )
                db.add(alert)
                db.flush()
                audit(db, 'impact_alerts', alert.impact_alert_id, 'create', actor_id, None,
                      {'message': alert.message, 'details': alert.details})
        audit(db, 'vendor_pos', po.vendor_po_id, 'status_change', actor_id, before, {'status': po.status})
        _commit(db)
        return _vendor_po_dict(db, po)
    except Exception:
        db.rollback()
        raise


def _auto_allocate_plan(db: Session, po: ClientPO) -> tuple[dict[str, list[dict]], list[dict]]:
    groups: dict[str, list[dict]] = defaultdict(list)
    warnings = []
    lines = db.scalars(select(ClientPOLine).where(
        ClientPOLine.client_po_id == po.client_po_id,
        ClientPOLine.status != 'cancelled',
    ).order_by(ClientPOLine.line_no)).all()
    for line in lines:
        allocated = db.scalar(select(func.coalesce(func.sum(POLineAllocation.allocated_qty), 0)).where(
            POLineAllocation.client_po_line_id == line.client_po_line_id
        )) or ZERO
        remaining = max(ZERO, line.qty - allocated)
        if remaining == ZERO:
            continue
        finish = db.get(Finish, line.finish_id) if line.finish_id else None
        suggestions = _suggestions(db, line.item_kind, line.item_code,
                                   finish.finish_code if finish else None, line.uom)
        if not suggestions:
            warnings.append({
                'client_po_line_id': str(line.client_po_line_id),
                'line_no': line.line_no,
                'message': 'No active vendor rate found for this item, finish, and unit',
                'unallocated_qty': remaining,
            })
            continue
        suggested = suggestions[0]
        key = '|'.join((suggested['vendor_code'], line.item_kind, line.item_code,
                        str(line.finish_id or ''), line.uom))
        group = next((entry for entry in groups[key]
                      if entry['group_key'] == key), None)
        if group is None:
            group = {
                'group_key': key,
                'vendor_code': suggested['vendor_code'],
                'vendor_name': suggested['vendor_name'],
                'item_kind': line.item_kind,
                'item_code': line.item_code,
                'finish_code': finish.finish_code if finish else None,
                'unit': line.uom,
                'rate': suggested['rate'],
                'qty': ZERO,
                'source_lines': [],
            }
            groups[key].append(group)
        group['qty'] += remaining
        group['source_lines'].append({
            'client_po_line_id': str(line.client_po_line_id),
            'line_no': line.line_no,
            'qty_allocated': remaining,
            'allocated_length_mm': line.length_mm,
        })
    return groups, warnings


def auto_allocate(db: Session, client_po_id: uuid.UUID, actor_id: uuid.UUID,
                  apply: bool = False) -> dict:
    try:
        if apply:
            po = db.scalar(select(ClientPO).where(
                ClientPO.client_po_id == client_po_id
            ).with_for_update())
            if po is None or po.is_deleted:
                raise HTTPException(404, 'Client PO not found')
        else:
            po = _client_po(db, client_po_id)
        groups, warnings = _auto_allocate_plan(db, po)
        planned = [entry for entries in groups.values() for entry in entries]
        if not apply:
            return {'applied': False, 'groups': planned, 'warnings': warnings}

        by_vendor: dict[str, list[dict]] = defaultdict(list)
        for group in planned:
            by_vendor[group['vendor_code']].append(group)
        created_pos = []
        year = date.today().strftime('%y')
        for vendor_code, vendor_groups in by_vendor.items():
            vendor = _vendor(db, vendor_code)
            vendor_po = VendorPO(
                po_no=_next_number(db, VendorPO, VendorPO.po_no, f'VPO-{year}-', 4),
                po_date=date.today(),
                vendor_id=vendor.vendor_id,
                project_id=po.project_id,
                status='draft',
                notes=f'Auto-allocated from client PO {po.po_no}',
            )
            db.add(vendor_po)
            db.flush()
            vendor_lines = []
            for index, group in enumerate(vendor_groups, 1):
                item, item_ref_id, _ = _catalogue_item(db, group['item_kind'], group['item_code'])
                finish = _finish(db, group['finish_code'])
                vendor_line = VendorPOLine(
                    vendor_po_id=vendor_po.vendor_po_id,
                    line_no=index,
                    item_kind=group['item_kind'],
                    item_code=group['item_code'],
                    item_ref_id=item_ref_id,
                    finish_id=finish.finish_id if finish else None,
                    qty=group['qty'],
                    uom=group['unit'],
                    rate_inr=group['rate'],
                    gst_pct=Decimal('18'),
                    state_code=None,
                    status='open',
                    notes='Auto-allocated; vendor rate can be overridden before approval',
                )
                db.add(vendor_line)
                db.flush()
                for source in group['source_lines']:
                    allocation = POLineAllocation(
                        vendor_po_line_id=vendor_line.vendor_po_line_id,
                        client_po_line_id=uuid.UUID(source['client_po_line_id']),
                        allocated_qty=source['qty_allocated'],
                        allocated_length_mm=source['allocated_length_mm'],
                    )
                    db.add(allocation)
                    db.flush()
                    audit(db, 'po_line_allocations', allocation.allocation_id, 'create', actor_id, None, {
                        'vendor_po_line_id': str(vendor_line.vendor_po_line_id),
                        'client_po_line_id': source['client_po_line_id'],
                        'qty_allocated': allocation.allocated_qty,
                    })
                vendor_lines.append(vendor_line)
            audit(db, 'vendor_pos', vendor_po.vendor_po_id, 'create', actor_id, None,
                  _vendor_po_dict(db, vendor_po))
            created_pos.append(_vendor_po_dict(db, vendor_po))
        _commit(db)
        return {'applied': True, 'vendor_pos': created_pos, 'groups': planned, 'warnings': warnings}
    except Exception:
        db.rollback()
        raise


def create_delivery(db: Session, data: DeliveryIn, actor_id: uuid.UUID) -> dict:
    try:
        po = db.scalar(select(VendorPO).where(
            VendorPO.vendor_po_id == data.vendor_po_id
        ).with_for_update())
        if po is None or po.is_deleted:
            raise HTTPException(404, 'Vendor PO not found')
        if po.status not in {'issued', 'partially_delivered'}:
            raise HTTPException(409, 'Deliveries can only be recorded against an issued vendor PO')
        vendor = db.get(Vendor, po.vendor_id)
        delivery = Delivery(
            delivery_ref=data.delivery_ref,
            vendor_po_id=po.vendor_po_id,
            vendor_id=po.vendor_id,
            project_id=po.project_id,
            delivery_date=data.delivery_date,
            status='planned',
            challan_ref=data.challan_ref,
            lr_vehicle_no=data.lr_vehicle_no,
            notes=data.notes,
        )
        db.add(delivery)
        db.flush()
        pending_by_line: dict[uuid.UUID, Decimal] = defaultdict(lambda: ZERO)
        for line_data in data.lines:
            vendor_line = _vendor_line(db, line_data.vendor_po_line_id)
            if vendor_line.vendor_po_id != po.vendor_po_id:
                raise HTTPException(400, 'Delivery line belongs to a different vendor PO')
            if vendor_line.status == 'cancelled':
                raise HTTPException(409, 'Cancelled vendor lines cannot receive deliveries')
            delivered = db.scalar(select(func.coalesce(func.sum(DeliveryLine.delivered_qty), 0)).join(
                Delivery, Delivery.delivery_id == DeliveryLine.delivery_id
            ).where(
                DeliveryLine.vendor_po_line_id == vendor_line.vendor_po_line_id,
                Delivery.status != 'cancelled',
            )) or ZERO
            if delivered + pending_by_line[vendor_line.vendor_po_line_id] + line_data.delivered_qty > vendor_line.qty:
                raise HTTPException(409, f'Delivery exceeds remaining quantity {vendor_line.qty - delivered}')
            pending_by_line[vendor_line.vendor_po_line_id] += line_data.delivered_qty
            db.add(DeliveryLine(
                delivery_id=delivery.delivery_id,
                vendor_po_line_id=vendor_line.vendor_po_line_id,
                delivered_qty=line_data.delivered_qty,
                delivered_length_mm=line_data.delivered_length_mm,
                remarks=line_data.remarks,
            ))
        db.flush()
        any_remaining = False
        for line in db.scalars(select(VendorPOLine).where(
            VendorPOLine.vendor_po_id == po.vendor_po_id,
            VendorPOLine.status != 'cancelled',
        )):
            total = db.scalar(select(func.coalesce(func.sum(DeliveryLine.delivered_qty), 0)).join(
                Delivery, Delivery.delivery_id == DeliveryLine.delivery_id
            ).where(
                DeliveryLine.vendor_po_line_id == line.vendor_po_line_id,
                Delivery.status != 'cancelled',
                Delivery.delivery_id != delivery.delivery_id,
            )) or ZERO
            this_delivery = db.scalar(select(func.coalesce(func.sum(DeliveryLine.delivered_qty), 0)).where(
                DeliveryLine.delivery_id == delivery.delivery_id,
                DeliveryLine.vendor_po_line_id == line.vendor_po_line_id,
            )) or ZERO
            if total + this_delivery < line.qty:
                any_remaining = True
        delivery.status = 'partial' if any_remaining else 'delivered'
        previous_status = po.status
        po.status = 'partially_delivered' if any_remaining else 'delivered'
        result = {
            'delivery_id': str(delivery.delivery_id),
            'delivery_ref': delivery.delivery_ref,
            'vendor_po_id': str(po.vendor_po_id),
            'delivery_date': delivery.delivery_date,
            'status': delivery.status,
            'lr_vehicle_no': delivery.lr_vehicle_no,
            'challan_ref': delivery.challan_ref,
            'lines': [{
                'vendor_po_line_id': str(line.vendor_po_line_id),
                'delivered_qty': line.delivered_qty,
                'delivered_length_mm': line.delivered_length_mm,
            } for line in db.scalars(select(DeliveryLine).where(DeliveryLine.delivery_id == delivery.delivery_id))],
        }
        audit(db, 'deliveries', delivery.delivery_id, 'create', actor_id, None, result)
        if previous_status != po.status:
            audit(db, 'vendor_pos', po.vendor_po_id, 'status_change', actor_id,
                  {'status': previous_status}, {'status': po.status})
        _commit(db)
        return result
    except Exception:
        db.rollback()
        raise


def list_deliveries(db: Session, project_id: uuid.UUID | None = None) -> list[dict]:
    stmt = select(Delivery).order_by(Delivery.delivery_date.desc(), Delivery.delivery_ref)
    if project_id:
        stmt = stmt.where(Delivery.project_id == project_id)
    result = []
    for delivery in db.scalars(stmt):
        po = db.get(VendorPO, delivery.vendor_po_id) if delivery.vendor_po_id else None
        lines = db.scalars(select(DeliveryLine).where(DeliveryLine.delivery_id == delivery.delivery_id)).all()
        result.append({
            'delivery_id': str(delivery.delivery_id),
            'delivery_ref': delivery.delivery_ref,
            'delivery_date': delivery.delivery_date,
            'vendor_po_no': po.po_no if po else None,
            'status': delivery.status,
            'lr_vehicle_no': delivery.lr_vehicle_no,
            'challan_ref': delivery.challan_ref,
            'lines': [{'vendor_po_line_id': str(line.vendor_po_line_id),
                       'delivered_qty': line.delivered_qty} for line in lines],
        })
    return result


def list_po_revisions(db: Session, po_kind: str, po_id: uuid.UUID) -> list[dict]:
    if po_kind == 'client':
        _client_po(db, po_id)
        stmt = select(PORevision).where(PORevision.client_po_id == po_id)
    elif po_kind == 'vendor':
        _vendor_po(db, po_id)
        stmt = select(PORevision).where(PORevision.vendor_po_id == po_id)
    else:
        raise HTTPException(400, 'Unsupported PO revision kind')
    rows = db.scalars(stmt.order_by(PORevision.revision_no.desc())).all()
    return [{
        'po_revision_id': str(row.po_revision_id),
        'po_kind': row.po_kind,
        'revision_no': row.revision_no,
        'reason': row.reason,
        'approval_status': row.approval_status,
        'status': row.status,
        'revised_at': row.revised_at,
        'approved_at': row.approved_at,
    } for row in rows]


def list_impact_alerts(db: Session, project_id: uuid.UUID | None = None) -> list[dict]:
    stmt = select(ImpactAlert).where(ImpactAlert.status == 'open').order_by(
        ImpactAlert.created_at.desc()
    )
    if project_id:
        stmt = stmt.where(ImpactAlert.project_id == project_id)
    return [{
        'impact_alert_id': str(row.impact_alert_id),
        'trigger_kind': row.trigger_kind,
        'affected_entity_kind': row.affected_entity_kind,
        'affected_entity_id': str(row.affected_entity_id) if row.affected_entity_id else None,
        'severity': row.severity,
        'message': row.message,
        'details': row.details,
        'created_at': row.created_at,
    } for row in db.scalars(stmt).all()]


def _client_revision_snapshot(db: Session, po: ClientPO, lines: list[ClientPOLineIn]) -> dict:
    serialized = []
    seen = set()
    for index, data in enumerate(lines, 1):
        line_no = data.line_no or index
        if line_no in seen:
            raise HTTPException(400, f'Duplicate revision line_no: {line_no}')
        seen.add(line_no)
        item, item_ref_id, _ = _catalogue_item(db, data.item_kind, data.item_code)
        finish = _finish(db, data.finish_code)
        _check_finish(db, item, data.item_kind, finish)
        serialized.append({
            'line_no': line_no,
            'item_kind': data.item_kind,
            'item_code': data.item_code,
            'item_ref_id': str(item_ref_id),
            'finish_id': str(finish.finish_id) if finish else None,
            'finish_code': finish.finish_code if finish else None,
            'qty': data.qty,
            'length_mm': data.length_mm,
            'unit': data.unit,
            'rate': data.rate,
            'gst_pct': data.gst_pct,
            'state_code': data.state_code.upper() if data.state_code else None,
            'notes': data.notes,
            'status': data.status,
        })
    return {'po_no': po.po_no, 'project_id': str(po.project_id), 'lines': serialized}


def create_client_revision(db: Session, client_po_id: uuid.UUID,
                           data: RevisionIn, actor_id: uuid.UUID) -> dict:
    try:
        po = db.scalar(select(ClientPO).where(
            ClientPO.client_po_id == client_po_id
        ).with_for_update())
        if po is None or po.is_deleted:
            raise HTTPException(404, 'Client PO not found')
        if po.status in {'completed', 'cancelled'}:
            raise HTTPException(409, 'Completed or cancelled client POs cannot be revised')
        pending = db.scalar(select(PORevision).where(
            PORevision.client_po_id == po.client_po_id,
            PORevision.approval_status == 'pending',
        ))
        if pending:
            raise HTTPException(409, 'A client PO revision is already awaiting approval')
        before = _client_po_dict(db, po)
        after = _client_revision_snapshot(db, po, data.lines)
        revision = PORevision(
            po_kind='client',
            client_po_id=po.client_po_id,
            revision_no=po.current_revision_no + 1,
            revised_by_user_id=actor_id,
            reason=data.reason,
            before_snapshot=_json_safe(before),
            after_snapshot=_json_safe(after),
            status='pending_approval',
            approval_status='pending',
        )
        db.add(revision)
        db.flush()
        result = {
            'po_revision_id': str(revision.po_revision_id),
            'po_kind': revision.po_kind,
            'revision_no': revision.revision_no,
            'reason': revision.reason,
            'approval_status': revision.approval_status,
            'before_snapshot': revision.before_snapshot,
            'after_snapshot': revision.after_snapshot,
        }
        audit(db, 'po_revisions', revision.po_revision_id, 'create', actor_id, None, result)
        _commit(db)
        return result
    except Exception:
        db.rollback()
        raise


def _vendor_revision_snapshot(db: Session, po: VendorPO,
                              lines: list[VendorPOLineIn]) -> dict:
    vendor = db.get(Vendor, po.vendor_id)
    serialized = []
    seen = set()
    for index, data in enumerate(lines, 1):
        line_no = data.line_no or index
        if line_no in seen:
            raise HTTPException(400, f'Duplicate revision line_no: {line_no}')
        seen.add(line_no)
        line = _vendor_line_from_input(db, po, data, line_no, vendor)
        serialized.append({
            'line_no': line_no,
            'line_type': data.line_type,
            'item_kind': line.item_kind,
            'item_code': line.item_code,
            'item_ref_id': str(line.item_ref_id) if line.item_ref_id else None,
            'finish_id': str(line.finish_id) if line.finish_id else None,
            'finish_code': data.finish_code,
            'service_item_id': str(line.service_item_id) if line.service_item_id else None,
            'qty': line.qty,
            'length_mm': line.length_mm,
            'unit': line.uom,
            'rate': line.rate_inr,
            'gst_pct': line.gst_pct,
            'state_code': line.state_code,
            'parent_line_id': str(data.parent_line_id) if data.parent_line_id else None,
            'parent_line_no': data.parent_line_no,
            'notes': line.notes,
            'status': line.status,
        })
    return {'po_no': po.po_no, 'project_id': str(po.project_id), 'lines': serialized}


def create_vendor_revision(db: Session, vendor_po_id: uuid.UUID,
                           data: VendorRevisionIn, actor_id: uuid.UUID) -> dict:
    try:
        po = db.scalar(select(VendorPO).where(
            VendorPO.vendor_po_id == vendor_po_id
        ).with_for_update())
        if po is None or po.is_deleted:
            raise HTTPException(404, 'Vendor PO not found')
        if po.status in {'delivered', 'cancelled'}:
            raise HTTPException(409, 'Delivered or cancelled vendor POs cannot be revised')
        pending = db.scalar(select(PORevision).where(
            PORevision.vendor_po_id == po.vendor_po_id,
            PORevision.approval_status == 'pending',
        ))
        if pending:
            raise HTTPException(409, 'A vendor PO revision is already awaiting approval')
        before = _vendor_po_dict(db, po)
        after = _vendor_revision_snapshot(db, po, data.lines)
        revision = PORevision(
            po_kind='vendor',
            vendor_po_id=po.vendor_po_id,
            revision_no=po.current_revision_no + 1,
            revised_by_user_id=actor_id,
            reason=data.reason,
            before_snapshot=_json_safe(before),
            after_snapshot=_json_safe(after),
            status='pending_approval',
            approval_status='pending',
        )
        db.add(revision)
        db.flush()
        result = {
            'po_revision_id': str(revision.po_revision_id),
            'po_kind': revision.po_kind,
            'revision_no': revision.revision_no,
            'reason': revision.reason,
            'approval_status': revision.approval_status,
            'before_snapshot': revision.before_snapshot,
            'after_snapshot': revision.after_snapshot,
        }
        audit(db, 'po_revisions', revision.po_revision_id, 'create', actor_id, None, result)
        _commit(db)
        return result
    except Exception:
        db.rollback()
        raise


def _revision_alert(db: Session, revision: PORevision, project_id: uuid.UUID | None,
                    entity_kind: str, entity_id: uuid.UUID, message: str,
                    details: dict, actor_id: uuid.UUID) -> None:
    alert = ImpactAlert(
        project_id=project_id,
        trigger_kind=f'{revision.po_kind}_po_revision',
        trigger_entity_id=revision.po_revision_id,
        affected_entity_kind=entity_kind,
        affected_entity_id=entity_id,
        severity='warning',
        message=message,
        status='open',
        details=_json_safe(details),
    )
    db.add(alert)
    db.flush()
    audit(db, 'impact_alerts', alert.impact_alert_id, 'create', actor_id, None, {
        'trigger_kind': alert.trigger_kind,
        'affected_entity_kind': entity_kind,
        'affected_entity_id': str(entity_id),
        'message': message,
        'details': details,
    })


def _alert_client_line_impacts(db: Session, revision: PORevision,
                               client_line: ClientPOLine, actor_id: uuid.UUID) -> None:
    po = _client_po(db, client_line.client_po_id)
    allocations = db.scalars(select(POLineAllocation).where(
        POLineAllocation.client_po_line_id == client_line.client_po_line_id
    )).all()
    for allocation in allocations:
        vendor_line = db.get(VendorPOLine, allocation.vendor_po_line_id)
        if vendor_line is None:
            continue
        vendor_po = db.get(VendorPO, vendor_line.vendor_po_id)
        if vendor_po is None or vendor_po.status in {'cancelled', 'delivered'}:
            continue
        _revision_alert(db, revision, po.project_id, 'vendor_po_line',
                        vendor_line.vendor_po_line_id,
                        f'Client PO {po.po_no} revision affects vendor PO {vendor_po.po_no}, line {vendor_line.line_no}',
                        {'allocation_id': str(allocation.allocation_id),
                         'client_po_line_id': str(client_line.client_po_line_id),
                         'vendor_po_id': str(vendor_po.vendor_po_id),
                         'vendor_po_line_id': str(vendor_line.vendor_po_line_id)},
                        actor_id)
        delivery_lines = db.scalars(select(DeliveryLine).where(
            DeliveryLine.vendor_po_line_id == vendor_line.vendor_po_line_id
        )).all()
        for delivery_line in delivery_lines:
            _revision_alert(db, revision, po.project_id, 'delivery_line',
                            delivery_line.delivery_line_id,
                            f'Client PO {po.po_no} revision affects delivery for vendor PO {vendor_po.po_no}',
                            {'allocation_id': str(allocation.allocation_id),
                             'delivery_line_id': str(delivery_line.delivery_line_id),
                             'vendor_po_line_id': str(vendor_line.vendor_po_line_id)},
                            actor_id)
        service_children = db.scalars(select(VendorPOLine).where(
            VendorPOLine.parent_line_id == vendor_line.vendor_po_line_id,
            VendorPOLine.item_kind == 'service',
            VendorPOLine.status != 'cancelled',
        )).all()
        for service_line in service_children:
            service_po = db.get(VendorPO, service_line.vendor_po_id)
            _revision_alert(db, revision, po.project_id, 'vendor_po_line',
                            service_line.vendor_po_line_id,
                            f'Parent material revision affects service line {service_line.line_no} on {service_po.po_no}',
                            {'parent_line_id': str(vendor_line.vendor_po_line_id),
                             'service_vendor_po_id': str(service_po.vendor_po_id)},
                            actor_id)


def _apply_client_revision(db: Session, po: ClientPO, revision: PORevision,
                           actor_id: uuid.UUID) -> None:
    requested = revision.after_snapshot['lines']
    by_no = {line.line_no: line for line in db.scalars(select(ClientPOLine).where(
        ClientPOLine.client_po_id == po.client_po_id
    ))}
    incoming_nos = {item['line_no'] for item in requested}
    for line_no, line in by_no.items():
        data = next((item for item in requested if item['line_no'] == line_no), None)
        before = _client_line_dict(line, db.get(Finish, line.finish_id) if line.finish_id else None)
        if data is None:
            if line.status != 'cancelled':
                _alert_client_line_impacts(db, revision, line, actor_id)
                line.status = 'cancelled'
                audit(db, 'client_po_lines', line.client_po_line_id, 'cancel', actor_id,
                      before, {'status': line.status, 'line_no': line.line_no})
            continue
        changed = any((
            line.item_kind != data['item_kind'],
            line.item_code != data['item_code'],
            str(line.finish_id or '') != str(data['finish_id'] or ''),
            line.qty != Decimal(str(data['qty'])),
            line.length_mm != (Decimal(str(data['length_mm'])) if data['length_mm'] is not None else None),
            line.uom != data['unit'],
            line.rate_inr != (Decimal(str(data['rate'])) if data['rate'] is not None else None),
            line.gst_pct != Decimal(str(data['gst_pct'])),
            line.status != data['status'],
        ))
        if changed:
            _alert_client_line_impacts(db, revision, line, actor_id)
            line.item_kind = data['item_kind']
            line.item_code = data['item_code']
            line.item_ref_id = uuid.UUID(data['item_ref_id'])
            line.finish_id = uuid.UUID(data['finish_id']) if data['finish_id'] else None
            line.qty = Decimal(str(data['qty']))
            line.length_mm = Decimal(str(data['length_mm'])) if data['length_mm'] is not None else None
            line.uom = data['unit']
            line.rate_inr = Decimal(str(data['rate'])) if data['rate'] is not None else None
            line.gst_pct = Decimal(str(data['gst_pct']))
            line.state_code = data['state_code']
            line.notes = data['notes']
            line.status = data['status']
            audit(db, 'client_po_lines', line.client_po_line_id, 'revision_update', actor_id,
                  before, _client_line_dict(line, db.get(Finish, line.finish_id) if line.finish_id else None))
    for data in requested:
        if data['line_no'] in by_no:
            continue
        line = ClientPOLine(
            client_po_id=po.client_po_id,
            line_no=data['line_no'],
            item_kind=data['item_kind'],
            item_code=data['item_code'],
            item_ref_id=uuid.UUID(data['item_ref_id']),
            finish_id=uuid.UUID(data['finish_id']) if data['finish_id'] else None,
            qty=Decimal(str(data['qty'])),
            length_mm=Decimal(str(data['length_mm'])) if data['length_mm'] is not None else None,
            uom=data['unit'],
            rate_inr=Decimal(str(data['rate'])) if data['rate'] is not None else None,
            gst_pct=Decimal(str(data['gst_pct'])),
            state_code=data['state_code'],
            notes=data['notes'],
            status=data['status'],
        )
        db.add(line)
        db.flush()
        audit(db, 'client_po_lines', line.client_po_line_id, 'create', actor_id, None,
              _client_line_dict(line, db.get(Finish, line.finish_id) if line.finish_id else None))
    po.current_revision_no = revision.revision_no


def _alert_vendor_line_impacts(db: Session, revision: PORevision,
                               vendor_line: VendorPOLine, actor_id: uuid.UUID) -> None:
    po = _vendor_po(db, vendor_line.vendor_po_id)
    allocations = db.scalars(select(POLineAllocation).where(
        POLineAllocation.vendor_po_line_id == vendor_line.vendor_po_line_id
    )).all()
    for allocation in allocations:
        client_line = db.get(ClientPOLine, allocation.client_po_line_id)
        client_po = _client_po(db, client_line.client_po_id)
        _revision_alert(db, revision, po.project_id, 'client_po_line',
                        client_line.client_po_line_id,
                        f'Vendor PO {po.po_no} revision affects client PO {client_po.po_no}, line {client_line.line_no}',
                        {'allocation_id': str(allocation.allocation_id),
                         'vendor_po_line_id': str(vendor_line.vendor_po_line_id),
                         'client_po_line_id': str(client_line.client_po_line_id)},
                        actor_id)
    for delivery_line in db.scalars(select(DeliveryLine).where(
        DeliveryLine.vendor_po_line_id == vendor_line.vendor_po_line_id
    )):
        _revision_alert(db, revision, po.project_id, 'delivery_line',
                        delivery_line.delivery_line_id,
                        f'Vendor PO {po.po_no} revision affects a recorded delivery',
                        {'vendor_po_line_id': str(vendor_line.vendor_po_line_id),
                         'delivery_line_id': str(delivery_line.delivery_line_id)},
                        actor_id)


def _apply_vendor_revision(db: Session, po: VendorPO, revision: PORevision,
                           actor_id: uuid.UUID) -> None:
    data_lines = revision.after_snapshot['lines']
    by_no = {line.line_no: line for line in db.scalars(select(VendorPOLine).where(
        VendorPOLine.vendor_po_id == po.vendor_po_id
    ))}
    for line_no, line in by_no.items():
        data = next((item for item in data_lines if item['line_no'] == line_no), None)
        before = _vendor_line_dict(line, db.get(Finish, line.finish_id) if line.finish_id else None,
                                   db.get(Vendor, po.vendor_id))
        if data is None:
            if line.status != 'cancelled':
                _alert_vendor_line_impacts(db, revision, line, actor_id)
                line.status = 'cancelled'
                audit(db, 'vendor_po_lines', line.vendor_po_line_id, 'cancel', actor_id,
                      before, {'status': line.status})
            continue
        if line.item_kind == 'service' or data['item_kind'] == 'service':
            if line.item_kind != data['item_kind'] or line.parent_line_id != (
                uuid.UUID(data['parent_line_id']) if data['parent_line_id'] else None
            ):
                raise HTTPException(409, 'Changing a service line kind or parent requires creating a new line')
        allocated = db.scalar(select(func.coalesce(func.sum(POLineAllocation.allocated_qty), 0)).where(
            POLineAllocation.vendor_po_line_id == line.vendor_po_line_id
        )) or ZERO
        delivered = db.scalar(select(func.coalesce(func.sum(DeliveryLine.delivered_qty), 0)).where(
            DeliveryLine.vendor_po_line_id == line.vendor_po_line_id
        )) or ZERO
        new_qty = Decimal(str(data['qty']))
        if new_qty < allocated or new_qty < delivered:
            raise HTTPException(409, f'Revised line {line.line_no} quantity is below allocated or delivered quantity')
        changed = any((
            line.item_kind != data['item_kind'],
            line.item_code != data['item_code'],
            str(line.finish_id or '') != str(data['finish_id'] or ''),
            line.qty != new_qty,
            line.length_mm != (Decimal(str(data['length_mm'])) if data['length_mm'] is not None else None),
            line.uom != data['unit'],
            line.rate_inr != (Decimal(str(data['rate'])) if data['rate'] is not None else None),
            line.gst_pct != Decimal(str(data['gst_pct'])),
            line.status != data['status'],
        ))
        if changed:
            _alert_vendor_line_impacts(db, revision, line, actor_id)
            line.item_kind = data['item_kind']
            line.item_code = data['item_code']
            line.item_ref_id = uuid.UUID(data['item_ref_id']) if data['item_ref_id'] else None
            line.service_item_id = uuid.UUID(data['service_item_id']) if data['service_item_id'] else None
            line.finish_id = uuid.UUID(data['finish_id']) if data['finish_id'] else None
            line.qty = new_qty
            line.length_mm = Decimal(str(data['length_mm'])) if data['length_mm'] is not None else None
            line.uom = data['unit']
            line.rate_inr = Decimal(str(data['rate'])) if data['rate'] is not None else None
            line.gst_pct = Decimal(str(data['gst_pct']))
            line.state_code = data['state_code']
            line.notes = data['notes']
            line.status = data['status']
            audit(db, 'vendor_po_lines', line.vendor_po_line_id, 'revision_update', actor_id,
                  before, _vendor_line_dict(line, db.get(Finish, line.finish_id) if line.finish_id else None,
                                            db.get(Vendor, po.vendor_id)))
    for data in data_lines:
        if data['line_no'] in by_no:
            continue
        line = VendorPOLine(
            vendor_po_id=po.vendor_po_id,
            line_no=data['line_no'],
            item_kind=data['item_kind'],
            item_code=data['item_code'],
            item_ref_id=uuid.UUID(data['item_ref_id']) if data['item_ref_id'] else None,
            service_item_id=uuid.UUID(data['service_item_id']) if data['service_item_id'] else None,
            finish_id=uuid.UUID(data['finish_id']) if data['finish_id'] else None,
            qty=Decimal(str(data['qty'])),
            length_mm=Decimal(str(data['length_mm'])) if data['length_mm'] is not None else None,
            uom=data['unit'],
            rate_inr=Decimal(str(data['rate'])) if data['rate'] is not None else None,
            gst_pct=Decimal(str(data['gst_pct'])),
            state_code=data['state_code'],
            parent_line_id=uuid.UUID(data['parent_line_id']) if data['parent_line_id'] else None,
            notes=data['notes'],
            status=data['status'],
        )
        db.add(line)
        db.flush()
        audit(db, 'vendor_po_lines', line.vendor_po_line_id, 'create', actor_id, None,
              _vendor_line_dict(line, db.get(Finish, line.finish_id) if line.finish_id else None,
                                db.get(Vendor, po.vendor_id)))
    po.current_revision_no = revision.revision_no


def decide_revision(db: Session, revision_id: uuid.UUID, approved: bool,
                    actor_id: uuid.UUID) -> dict:
    try:
        revision = db.get(PORevision, revision_id)
        if revision is None:
            raise HTTPException(404, 'PO revision not found')
        if revision.approval_status != 'pending':
            raise HTTPException(409, 'Revision has already been decided')
        if not approved:
            revision.approval_status = 'rejected'
            revision.status = 'rejected'
            revision.approved_by_user_id = actor_id
            from app.core.db import utcnow
            revision.approved_at = utcnow()
            audit(db, 'po_revisions', revision.po_revision_id, 'reject', actor_id,
                  {'approval_status': 'pending'}, {'approval_status': 'rejected'})
            _commit(db)
            return {'po_revision_id': str(revision.po_revision_id), 'approval_status': revision.approval_status}
        if revision.po_kind == 'client':
            po = db.scalar(select(ClientPO).where(
                ClientPO.client_po_id == revision.client_po_id
            ).with_for_update())
            if po is None or po.is_deleted:
                raise HTTPException(404, 'Client PO not found')
            if po.current_revision_no + 1 != revision.revision_no:
                raise HTTPException(409, 'Client PO changed after this revision was created')
            _apply_client_revision(db, po, revision, actor_id)
        else:
            po = db.scalar(select(VendorPO).where(
                VendorPO.vendor_po_id == revision.vendor_po_id
            ).with_for_update())
            if po is None or po.is_deleted:
                raise HTTPException(404, 'Vendor PO not found')
            if po.current_revision_no + 1 != revision.revision_no:
                raise HTTPException(409, 'Vendor PO changed after this revision was created')
            _apply_vendor_revision(db, po, revision, actor_id)
        revision.approval_status = 'approved'
        revision.status = 'applied'
        revision.approved_by_user_id = actor_id
        from app.core.db import utcnow
        revision.approved_at = utcnow()
        audit(db, 'po_revisions', revision.po_revision_id, 'approve', actor_id,
              {'approval_status': 'pending'}, {'approval_status': 'approved'})
        audit(db, f'{revision.po_kind}_pos', revision.client_po_id or revision.vendor_po_id,
              'revision_applied', actor_id, {'revision_no': revision.revision_no - 1},
              {'revision_no': revision.revision_no})
        _commit(db)
        return {'po_revision_id': str(revision.po_revision_id), 'approval_status': revision.approval_status}
    except Exception:
        db.rollback()
        raise


def _read_client_po_file(filename: str, content: bytes) -> list[tuple[int, dict[str, Any]]]:
    extension = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    if extension == 'csv':
        try:
            text_content = content.decode('utf-8-sig')
        except UnicodeDecodeError as exc:
            raise HTTPException(400, 'CSV must be UTF-8 encoded') from exc
        reader = csv.DictReader(io.StringIO(text_content))
        if not reader.fieldnames:
            raise HTTPException(400, 'CSV file has no header row')
        return [
            (row_number, {str(key).strip().lower(): value for key, value in row.items() if key})
            for row_number, row in enumerate(reader, 2)
        ]
    if extension == 'xlsx':
        try:
            workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except Exception as exc:
            raise HTTPException(400, 'Could not read Excel workbook') from exc
        sheet = workbook.active
        rows = sheet.iter_rows(values_only=True)
        headers = next(rows, None)
        if not headers:
            raise HTTPException(400, 'Excel file has no header row')
        normalized = [str(value).strip().lower() if value is not None else '' for value in headers]
        return [
            (row_number, {normalized[index]: value for index, value in enumerate(values)
                          if index < len(normalized) and normalized[index]})
            for row_number, values in enumerate(rows, 2)
            if any(value is not None for value in values)
        ]
    raise HTTPException(400, 'Upload a .csv or .xlsx file')


def _as_decimal(value, field: str, row_number: int, errors: list[dict],
                required: bool = False) -> Decimal | None:
    if value is None or str(value).strip() == '':
        if required:
            errors.append({'row': row_number, 'field': field, 'message': 'Required value is missing'})
        return None
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, TypeError, ValueError):
        errors.append({'row': row_number, 'field': field, 'message': 'Must be a valid number'})
        return None


def _infer_import_kind(db: Session, item_code: str, explicit: str | None) -> tuple[str, Any, uuid.UUID, str]:
    candidates = [explicit] if explicit else ['profile', 'gasket', 'thermal_break']
    found = []
    for kind in candidates:
        try:
            item, item_ref_id, default_unit = _catalogue_item(db, kind, item_code)
            found.append((kind, item, item_ref_id, default_unit))
        except HTTPException:
            if explicit:
                raise
    if not found:
        raise HTTPException(400, f'Unknown item_code: {item_code}')
    if len(found) > 1:
        raise HTTPException(400, f'item_code {item_code} is ambiguous; include item_kind')
    return found[0]


def import_client_pos(db: Session, filename: str, content: bytes,
                      actor_id: uuid.UUID, dry_run: bool = True) -> dict:
    rows = _read_client_po_file(filename, content)
    errors: list[dict] = []
    groups: dict[str, dict] = {}
    for row_number, row in rows:
        po_no = str(row.get('po_no') or '').strip()
        item_code = str(row.get('item_code') or '').strip()
        project_ref = str(row.get('project_ref') or '').strip()
        if not po_no:
            errors.append({'row': row_number, 'field': 'po_no', 'message': 'Required value is missing'})
        if not item_code:
            errors.append({'row': row_number, 'field': 'item_code', 'message': 'Required value is missing'})
        if not project_ref:
            errors.append({'row': row_number, 'field': 'project_ref', 'message': 'Required value is missing'})
        if not po_no or not item_code or not project_ref:
            continue
        project = db.scalar(select(Project).where(
            Project.project_ref == project_ref, Project.is_deleted.is_(False)
        ))
        if project is None:
            errors.append({'row': row_number, 'field': 'project_ref', 'message': f'Unknown project_ref {project_ref}'})
            continue
        fab_name = str(row.get('fabricator') or '').strip()
        if fab_name and (project.fabricator is None or project.fabricator.name != fab_name):
            errors.append({'row': row_number, 'field': 'fabricator',
                           'message': 'Fabricator does not match the selected project'})
            continue
        group = groups.setdefault(po_no, {
            'po_date': None,
            'project': project,
            'notes': None,
            'lines': [],
            'source_rows': [],
        })
        if group['project'].project_id != project.project_id:
            errors.append({'row': row_number, 'field': 'project_ref', 'message': 'PO rows use different projects'})
            continue
        if row.get('date'):
            try:
                po_date = row['date'] if isinstance(row['date'], date) else date.fromisoformat(str(row['date']).strip())
            except (TypeError, ValueError):
                errors.append({'row': row_number, 'field': 'date', 'message': 'Use an ISO date (YYYY-MM-DD)'})
                continue
            if group['po_date'] is not None and group['po_date'] != po_date:
                errors.append({'row': row_number, 'field': 'date', 'message': 'PO rows use different dates'})
                continue
            group['po_date'] = po_date
        qty = _as_decimal(row.get('qty'), 'qty', row_number, errors, required=True)
        length = _as_decimal(row.get('length_mm'), 'length_mm', row_number, errors)
        rate = _as_decimal(row.get('rate_inr', row.get('rate')), 'rate_inr', row_number, errors)
        gst = _as_decimal(row.get('gst_pct'), 'gst_pct', row_number, errors)
        if gst is None:
            gst = Decimal('18')
        if qty is not None and qty <= 0:
            errors.append({'row': row_number, 'field': 'qty', 'message': 'Must be greater than zero'})
        if length is not None and length <= 0:
            errors.append({'row': row_number, 'field': 'length_mm', 'message': 'Must be greater than zero'})
        if rate is not None and rate < 0:
            errors.append({'row': row_number, 'field': 'rate_inr', 'message': 'Must be non-negative'})
        if not ZERO <= gst <= ONE_HUNDRED:
            errors.append({'row': row_number, 'field': 'gst_pct', 'message': 'Must be between 0 and 100'})
        item_kind = str(row.get('item_kind') or '').strip() or None
        try:
            kind, item, item_ref_id, default_unit = _infer_import_kind(db, item_code, item_kind)
            finish_code = str(row.get('finish_code') or '').strip() or None
            finish = _finish(db, finish_code)
            _check_finish(db, item, kind, finish)
        except HTTPException as exc:
            errors.append({'row': row_number, 'field': 'item_code', 'message': str(exc.detail)})
            continue
        if qty is None:
            continue
        unit = str(row.get('unit') or '').strip() or ('pcs' if kind == 'profile' else default_unit)
        group['lines'].append({
            'line_no': len(group['lines']) + 1,
            'item_kind': kind,
            'item_code': item_code,
            'item_ref_id': item_ref_id,
            'finish_id': finish.finish_id if finish else None,
            'qty': qty,
            'length_mm': length,
            'unit': unit,
            'rate': rate,
            'gst_pct': gst,
            'state_code': str(row.get('state_code') or '').strip().upper() or None,
            'notes': str(row.get('notes') or '').strip() or None,
        })
        group['source_rows'].append(row_number)
    if not rows:
        errors.append({'row': 1, 'field': 'file', 'message': 'No PO line rows found'})
    for po_no, group in groups.items():
        if db.scalar(select(ClientPO.client_po_id).where(ClientPO.po_no == po_no)):
            errors.append({'row': group['source_rows'][0], 'field': 'po_no',
                           'message': f'PO {po_no} already exists; create a revision instead'})
        if not group['lines']:
            errors.append({'row': group['source_rows'][0], 'field': 'lines',
                           'message': 'PO has no valid lines'})
    report = {
        'dry_run': dry_run,
        'rows_seen': len(rows),
        'po_count': len(groups),
        'created': 0,
        'errors': errors,
    }
    if errors or dry_run:
        return report
    try:
        created = []
        for po_no, group in groups.items():
            project = group['project']
            po = ClientPO(
                po_no=po_no,
                po_date=group['po_date'],
                project_id=project.project_id,
                fabricator_id=project.fabricator_id,
                status='draft',
                notes=group['notes'],
            )
            db.add(po)
            db.flush()
            for item in group['lines']:
                line = ClientPOLine(
                    client_po_id=po.client_po_id,
                    line_no=item['line_no'],
                    item_kind=item['item_kind'],
                    item_code=item['item_code'],
                    item_ref_id=item['item_ref_id'],
                    finish_id=item['finish_id'],
                    qty=item['qty'],
                    length_mm=item['length_mm'],
                    uom=item['unit'],
                    rate_inr=item['rate'],
                    gst_pct=item['gst_pct'],
                    state_code=item['state_code'],
                    notes=item['notes'],
                    status='active',
                )
                db.add(line)
            db.flush()
            audit(db, 'client_pos', po.client_po_id, 'import', actor_id, None,
                  _client_po_dict(db, po))
            created.append({'client_po_id': str(po.client_po_id), 'po_no': po.po_no})
        _commit(db)
        report['created'] = len(created)
        report['items'] = created
        report['dry_run'] = False
        return report
    except Exception:
        db.rollback()
        raise


def _delivered_qty(db: Session, vendor_line_id: uuid.UUID) -> Decimal:
    return db.scalar(select(func.coalesce(func.sum(DeliveryLine.delivered_qty), 0)).join(
        Delivery, Delivery.delivery_id == DeliveryLine.delivery_id
    ).where(DeliveryLine.vendor_po_line_id == vendor_line_id,
            Delivery.status != 'cancelled')) or ZERO


def _line_delivered_share(db: Session, allocation: POLineAllocation,
                          vendor_line: VendorPOLine) -> Decimal:
    if vendor_line.qty <= 0:
        return ZERO
    return allocation.allocated_qty * min(Decimal('1'), _delivered_qty(db, vendor_line.vendor_po_line_id) / vendor_line.qty)


def _service_view(db: Session, parent: VendorPOLine, client_line: ClientPOLine) -> list[dict]:
    services = db.scalars(select(VendorPOLine).where(
        VendorPOLine.parent_line_id == parent.vendor_po_line_id,
        VendorPOLine.item_kind == 'service',
        VendorPOLine.status != 'cancelled',
    ).order_by(VendorPOLine.line_no)).all()
    result = []
    for line in services:
        po = db.get(VendorPO, line.vendor_po_id)
        vendor = db.get(Vendor, po.vendor_id)
        finish = db.get(Finish, line.finish_id) if line.finish_id else None
        result.append({
            **_vendor_line_dict(line, finish, vendor),
            'vendor_po_no': po.po_no,
            'vendor_po_status': po.status,
            'delivered_qty': _delivered_qty(db, line.vendor_po_line_id),
        })
    return result


def trace_client_po(db: Session, client_po_id: uuid.UUID) -> dict:
    po = _client_po(db, client_po_id)
    project = _project(db, po.project_id)
    client_lines = db.scalars(select(ClientPOLine).where(
        ClientPOLine.client_po_id == po.client_po_id
    ).order_by(ClientPOLine.line_no)).all()
    tree = []
    warnings = []
    ordered_total = ZERO
    delivered_total = ZERO
    for line in client_lines:
        finish = db.get(Finish, line.finish_id) if line.finish_id else None
        bom_lines = db.scalars(select(BOMLine).where(
            BOMLine.source_client_po_line_id == line.client_po_line_id
        ).order_by(BOMLine.bom_line_id)).all()
        allocations = db.execute(select(POLineAllocation, VendorPOLine).join(
            VendorPOLine, VendorPOLine.vendor_po_line_id == POLineAllocation.vendor_po_line_id
        ).where(POLineAllocation.client_po_line_id == line.client_po_line_id)).all()
        allocation_views = []
        allocated_qty = ZERO
        line_delivered = ZERO
        for allocation, vendor_line in allocations:
            vendor_po = _vendor_po(db, vendor_line.vendor_po_id)
            vendor = db.get(Vendor, vendor_po.vendor_id)
            is_counted = vendor_po.status in {'issued', 'partially_delivered', 'delivered'}
            if is_counted and vendor_line.status != 'cancelled':
                allocated_qty += allocation.allocated_qty
                line_delivered += _line_delivered_share(db, allocation, vendor_line)
            material_view = {
                **_vendor_line_dict(vendor_line,
                                    db.get(Finish, vendor_line.finish_id) if vendor_line.finish_id else None,
                                    vendor),
                'vendor_po_no': vendor_po.po_no,
                'vendor_po_status': vendor_po.status,
                'allocation_qty': allocation.allocated_qty,
                'counts_as_allocated': is_counted,
                'delivered_qty': _line_delivered_share(db, allocation, vendor_line),
                'deliveries': [],
                'coating_lines': [],
            }
            for delivery_line in db.scalars(select(DeliveryLine).where(
                DeliveryLine.vendor_po_line_id == vendor_line.vendor_po_line_id
            )).all():
                delivery = db.get(Delivery, delivery_line.delivery_id)
                if delivery.status != 'cancelled':
                    material_view['deliveries'].append({
                        'delivery_ref': delivery.delivery_ref,
                        'date': delivery.delivery_date,
                        'lr_vehicle_no': delivery.lr_vehicle_no,
                        'status': delivery.status,
                        'qty': delivery_line.delivered_qty,
                    })
            if vendor_line.item_kind != 'service':
                material_view['coating_lines'] = _service_view(db, vendor_line, line)
                if finish is not None and not any(
                    coating['vendor_po_status'] in {'issued', 'partially_delivered', 'delivered'}
                    for coating in material_view['coating_lines']
                ):
                    warnings.append({
                        'code': 'coating_service_missing',
                        'client_po_line_id': str(line.client_po_line_id),
                        'vendor_po_line_id': str(vendor_line.vendor_po_line_id),
                        'message': f'Bare material for coated client line {line.line_no} has no service coverage',
                    })
            allocation_views.append(material_view)
        ordered_total += line.qty
        delivered_total += min(line.qty, line_delivered)
        tree.append({
            **_client_line_dict(line, finish),
            'allocated_qty': allocated_qty,
            'unallocated_qty': max(ZERO, line.qty - allocated_qty),
            'delivered_qty': min(line.qty, line_delivered),
            'bom_lines': [_bom_line_view(db, bom) for bom in bom_lines],
            'vendor_lines': allocation_views,
        })
    fulfillment = (delivered_total / ordered_total * ONE_HUNDRED) if ordered_total else ZERO
    return {
        'client_po': _client_po_dict(db, po, include_lines=False),
        'project': {'project_id': str(project.project_id), 'project_ref': project.project_ref, 'name': project.name},
        'lines': tree,
        'fulfilment_pct': min(ONE_HUNDRED, fulfillment),
        'warnings': warnings,
    }


def trace_project(db: Session, project_id: uuid.UUID) -> dict:
    project = _project(db, project_id)
    client_pos = db.scalars(select(ClientPO).where(
        ClientPO.project_id == project.project_id,
        ClientPO.is_deleted.is_(False),
    ).order_by(ClientPO.po_no)).all()
    traces = [trace_client_po(db, po.client_po_id) for po in client_pos]
    return {
        'project': project_detail(db, project.project_id),
        'client_pos': traces,
        'warnings': [warning for trace in traces for warning in trace['warnings']],
    }


def trace_vendor_po_line(db: Session, vendor_line_id: uuid.UUID) -> dict:
    vendor_line = _vendor_line(db, vendor_line_id)
    vendor_po = _vendor_po(db, vendor_line.vendor_po_id)
    result = {
        'vendor_line': {
            **_vendor_line_dict(vendor_line,
                                db.get(Finish, vendor_line.finish_id) if vendor_line.finish_id else None,
                                db.get(Vendor, vendor_po.vendor_id)),
            'vendor_po_no': vendor_po.po_no,
            'vendor_po_status': vendor_po.status,
            'delivered_qty': _delivered_qty(db, vendor_line.vendor_po_line_id),
        },
        'client_lines': [],
    }
    target = vendor_line
    if vendor_line.item_kind == 'service' and vendor_line.parent_line_id:
        target = _vendor_line(db, vendor_line.parent_line_id)
    allocations = db.execute(select(POLineAllocation, ClientPOLine).join(
        ClientPOLine, ClientPOLine.client_po_line_id == POLineAllocation.client_po_line_id
    ).where(POLineAllocation.vendor_po_line_id == target.vendor_po_line_id)).all()
    for allocation, client_line in allocations:
        client_po = _client_po(db, client_line.client_po_id)
        result['client_lines'].append({
            'client_po_no': client_po.po_no,
            'client_po_status': client_po.status,
            **_client_line_dict(client_line,
                                db.get(Finish, client_line.finish_id) if client_line.finish_id else None),
            'allocated_qty': allocation.allocated_qty,
            'service_lines': _service_view(db, target, client_line),
        })
    return result


def trace_export_rows(db: Session, client_po_id: uuid.UUID) -> list[list]:
    trace = trace_client_po(db, client_po_id)
    rows = []
    for client_line in trace['lines']:
        if not client_line['vendor_lines']:
            rows.append([client_line['line_no'], client_line['item_code'], client_line['finish_code'] or '',
                         str(client_line['qty']), str(client_line['allocated_qty']), str(client_line['delivered_qty']),
                         '', '', '', '', ''])
            continue
        for vendor_line in client_line['vendor_lines']:
            if vendor_line['coating_lines']:
                for coating in vendor_line['coating_lines']:
                    rows.append([client_line['line_no'], client_line['item_code'], client_line['finish_code'] or '',
                                 str(client_line['qty']), str(client_line['allocated_qty']),
                                 str(client_line['delivered_qty']), vendor_line['vendor_po_no'],
                                 vendor_line['item_code'], coating['vendor_po_no'], coating['item_code'],
                                 coating['delivered_qty']])
            else:
                rows.append([client_line['line_no'], client_line['item_code'], client_line['finish_code'] or '',
                             str(client_line['qty']), str(client_line['allocated_qty']),
                             str(client_line['delivered_qty']), vendor_line['vendor_po_no'],
                             vendor_line['item_code'], '', '', ''])
    return rows
=======
def _validate_client_po_transition(current: str, new: str):
    allowed = ALLOWED_TRANSITIONS.get(current, set())
    if new not in allowed:
        raise ClientPOStatusError(
            f'Cannot transition client PO from {current!r} to {new!r}. '
            f'Allowed: {sorted(allowed)}'
        )


def create_client_po(db, data, actor_id):
    """Create a client PO with header + lines.

    data: dict with po_no, po_date, fabricator_name, project_ref, internal_ref,
          status, notes, lines (list of line dicts)
    """
    fabricator = None
    if data.get('fabricator_name'):
        fabricator = _get_fabricator_by_name(db, data['fabricator_name'])

    project = None
    if data.get('project_ref'):
        project = db.scalar(select(Project).where(Project.project_ref == data['project_ref']))
        if not project:
            raise HTTPException(400, f'Unknown project_ref: {data["project_ref"]}')

    numbering = NumberingService(db)
    internal_ref = data.get('internal_ref') or numbering.next_client_po_internal_id()

    po_no = data.get('po_no')
    if not po_no:
        raise HTTPException(400, 'po_no is required')
    if db.scalar(select(ClientPO).where(ClientPO.po_no == po_no)):
        raise HTTPException(409, 'po_no already exists')

    status = data.get('status') or 'draft'
    po_date = data.get('po_date')
    if isinstance(po_date, str):
        try:
            po_date = datetime.strptime(po_date, '%Y-%m-%d').date()
        except ValueError:
            raise HTTPException(400, f'Invalid po_date: {po_date}')

    po = ClientPO(
        po_no=po_no,
        po_date=po_date,
        fabricator_id=fabricator.fabricator_id if fabricator else None,
        project_id=project.project_id if project else None,
        internal_ref=internal_ref,
        status=status,
        current_revision_no=0,
        notes=data.get('notes'),
    )
    db.add(po)
    db.flush()

    for idx, line in enumerate(data.get('lines', []), start=1):
        _add_client_po_line(db, po.client_po_id, idx, line)

    _audit(db, 'client_pos', po.client_po_id, 'create', actor_id, None, {
        'po_no': po.po_no, 'status': po.status, 'line_count': len(data.get('lines', []))
    })
    _commit(db)
    return po


def _add_client_po_line(db, client_po_id, line_no, line):
    item_code = line.get('item_code')
    if not item_code:
        raise HTTPException(400, f'Line {line_no}: item_code is required')

    finish = None
    if line.get('finish_code'):
        finish = _get_finish_by_code(db, line['finish_code'])

    qty = line.get('qty')
    if qty is None or Decimal(str(qty)) <= 0:
        raise HTTPException(400, f'Line {line_no}: qty must be > 0')

    line_obj = ClientPOLine(
        client_po_id=client_po_id,
        line_no=line_no,
        item_kind=line.get('item_kind') or 'profile',
        item_code=item_code,
        finish_id=finish.finish_id if finish else None,
        qty=Decimal(str(qty)),
        length_mm=Decimal(str(line['length_mm'])) if line.get('length_mm') else None,
        uom=line.get('uom') or 'mm',
        rate_inr=Decimal(str(line['rate_inr'])) if line.get('rate_inr') is not None else None,
        gst_pct=Decimal(str(line.get('gst_pct', 18))),
        state_code=line.get('state_code'),
        notes=line.get('notes'),
        status='active',
    )
    db.add(line_obj)


def update_client_po_status(db, client_po_id, new_status, reason, actor_id):
    """Transition client PO status with audit."""
    po = get_client_po(db, client_po_id)
    try:
        _validate_client_po_transition(po.status, new_status)
    except ClientPOStatusError as exc:
        raise HTTPException(400, str(exc))

    before = {'status': po.status, 'current_revision_no': po.current_revision_no}
    po.status = new_status
    if reason:
        po.notes = (po.notes or '') + f'\n[status change {before["status"]} -> {new_status}: {reason}]'
    _audit(db, 'client_pos', po.client_po_id, 'status_transition', actor_id, before,
           {'status': po.status, 'reason': reason})
    _commit(db)
    db.refresh(po)
    return po


def import_client_pos(db, rows, actor_id, dry_run=False):
    """Import client POs from CSV rows (grouped by po_no).

    Each row: po_no, date, fabricator, project_ref, item_code, finish_code,
              qty, length_mm, rate_inr, gst_pct
    """
    errors = []
    created = 0
    by_po = {}
    for idx, row in enumerate(rows, start=2):
        po_no = (row.get('po_no') or '').strip()
        if not po_no:
            errors.append({'row': idx, 'field': 'po_no', 'message': 'required'})
            continue
        by_po.setdefault(po_no, []).append((idx, row))

    for po_no, line_rows in by_po.items():
        first = line_rows[0][1]
        try:
            fabricator = _get_fabricator_by_name(db, first['fabricator'].strip()) if first.get('fabricator') else None
            project = None
            if first.get('project_ref'):
                project = db.scalar(select(Project).where(Project.project_ref == first['project_ref'].strip()))
                if not project:
                    errors.append({'row': line_rows[0][0], 'field': 'project_ref',
                                   'message': f'unknown project: {first["project_ref"]}'})
                    continue

            existing = db.scalar(select(ClientPO).where(ClientPO.po_no == po_no))
            if existing:
                continue  # skip existing

            numbering = NumberingService(db)
            internal_ref = numbering.next_client_po_internal_id()

            po_date = None
            if first.get('date'):
                try:
                    po_date = datetime.strptime(first['date'], '%Y-%m-%d').date()
                except ValueError:
                    errors.append({'row': line_rows[0][0], 'field': 'date',
                                   'message': 'invalid date (YYYY-MM-DD)'})
                    continue

            po = ClientPO(
                po_no=po_no,
                po_date=po_date,
                fabricator_id=fabricator.fabricator_id if fabricator else None,
                project_id=project.project_id if project else None,
                internal_ref=internal_ref,
                status='draft',
                current_revision_no=0,
                notes=None,
            )
            db.add(po)
            db.flush()

            for line_idx, (row_idx, row) in enumerate(line_rows, start=1):
                try:
                    qty = _parse_decimal(row.get('qty'))
                    if qty is None or qty <= 0:
                        errors.append({'row': row_idx, 'field': 'qty', 'message': 'must be > 0'})
                        continue
                    length = _parse_decimal(row.get('length_mm'))
                    rate = _parse_decimal(row.get('rate_inr'))
                    gst = _parse_decimal(row.get('gst_pct')) or Decimal('18')
                    finish = _get_finish_by_code(db, row.get('finish_code')) if row.get('finish_code') else None
                    db.add(ClientPOLine(
                        client_po_id=po.client_po_id,
                        line_no=line_idx,
                        item_kind='profile',
                        item_code=row['item_code'].strip(),
                        finish_id=finish.finish_id if finish else None,
                        qty=qty,
                        length_mm=length,
                        uom='mm',
                        rate_inr=rate,
                        gst_pct=gst,
                        status='active',
                    ))
                    created += 1
                except Exception as exc:  # noqa: BLE001
                    errors.append({'row': row_idx, 'field': 'item_code', 'message': str(exc)})

            _audit(db, 'client_pos', po.client_po_id, 'import_create', actor_id, None, {
                'po_no': po_no, 'line_count': len(line_rows)
            })
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            errors.append({'row': line_rows[0][0], 'field': 'po_no', 'message': str(exc)})

    if dry_run or errors:
        db.rollback()
    else:
        _commit(db)

    return {'created': created, 'errors': errors, 'dry_run': dry_run}


def _parse_decimal(value):
    if value is None or str(value).strip() == '':
        return None
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None


def _to_uuid(value):
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return value
    return uuid.UUID(str(value))
>>>>>>> 97c5127 (feat: Stage 2 - order chain, traceability, allocations, revisions, deliveries)
