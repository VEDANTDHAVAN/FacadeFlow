"""Vendor PO service.

Enforces:
- Vendor PO numbering VPO-YY-NNNN (concurrency-safe via numbering service)
- Header + lines with material lines and coating service lines
  (line_type, parent_line_id linking to bare profile line)
- Vendor/rate suggestion from vendor_rates (lowest rate / shortest lead time)
- GST with CGST/SGST vs IGST by state code of buyer and seller
- Statuses: draft -> pending_approval -> issued -> partially_delivered -> delivered/cancelled
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import uuid
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.master import Finish, Vendor, VendorRate
from app.models.orders import VendorPO, VendorPOLine
from app.models.platform import AuditLog
from app.services.master_service import paginate
from app.services.numbering import NumberingService
from app.services.units import convert, UnitConversionError


class VendorPOStatusError(ValueError):
    pass


ALLOWED_TRANSITIONS = {
    'draft': {'pending_approval', 'cancelled'},
    'pending_approval': {'issued', 'cancelled'},
    'issued': {'partially_delivered', 'delivered', 'cancelled'},
    'partially_delivered': {'delivered', 'cancelled'},
    'delivered': set(),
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


def _parse_decimal(value) -> Optional[Decimal]:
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


def _gst_type(buyer_state: Optional[str], seller_state: Optional[str]) -> str:
    """Return 'IGST' if buyer and seller are in different states, else 'CGST/SGST'."""
    if not buyer_state or not seller_state:
        return 'IGST'  # conservative default when state unknown
    return 'IGST' if buyer_state.strip().upper() != seller_state.strip().upper() else 'CGST/SGST'


def _suggest_vendor_rate(db, item_code: str, finish_code: Optional[str],
                         item_kind: str = 'profile') -> Optional[dict]:
    """Suggest the best vendor rate: lowest rate, then shortest lead time."""
    from app.models.master import Profile, Gasket, ThermalBreak, ServiceItem

    # Resolve item ref
    item_ref_id = None
    if item_kind == 'profile':
        item = db.scalar(select(Profile).where(Profile.die_no == item_code))
        if item:
            item_ref_id = item.profile_id
    elif item_kind == 'gasket':
        from app.models.master import Gasket
        item = db.scalar(select(Gasket).where(Gasket.item_code == item_code))
        if item:
            item_ref_id = item.gasket_id
    elif item_kind == 'thermal_break':
        from app.models.master import ThermalBreak
        item = db.scalar(select(ThermalBreak).where(ThermalBreak.item_code == item_code))
        if item:
            item_ref_id = item.thermal_break_id
    elif item_kind == 'service':
        from app.models.master import ServiceItem
        item = db.scalar(select(ServiceItem).where(ServiceItem.service_code == item_code))
        if item:
            item_ref_id = item.service_item_id

    if not item_ref_id:
        return None

    query = select(VendorRate, Vendor).join(
        Vendor, VendorRate.vendor_id == Vendor.vendor_id
    ).where(
        VendorRate.item_code == item_code,
        VendorRate.is_deleted == False,
        Vendor.is_deleted == False,
    )
    if finish_code:
        query = query.where(VendorRate.finish_id == db.scalar(
            select(Finish.finish_id).where(Finish.finish_code == finish_code)
        ))

    rates = db.scalars(query).all()
    if not rates:
        return None

    # Sort by rate asc, then lead_time_days asc
    best = min(rates, key=lambda r: (
        float(r.rate_inr),
        r.vendor.lead_time_days or 999999,
    ))
    return {
        'vendor_code': best.vendor.vendor_code,
        'vendor_name': best.vendor.name,
        'rate_inr': best.rate_inr,
        'unit': best.unit,
        'lead_time_days': best.vendor.lead_time_days,
    }


def list_vendor_pos(db, q, status, vendor_code, page, page_size):
    stmt = select(VendorPO).where(VendorPO.is_deleted == False)  # noqa: E712
    if q:
        like = f'%{q}%'
        stmt = stmt.where(or_(VendorPO.po_no.ilike(like), VendorPO.notes.ilike(like)))
    if status:
        stmt = stmt.where(VendorPO.status == status)
    if vendor_code:
        stmt = stmt.join(Vendor, VendorPO.vendor_id == Vendor.vendor_id).where(
            Vendor.vendor_code == vendor_code)
    stmt = stmt.order_by(VendorPO.po_no)
    return paginate(stmt, db, page, page_size)


def get_vendor_po(db, vendor_po_id):
    obj = db.get(VendorPO, _to_uuid(vendor_po_id))
    if not obj or obj.is_deleted:
        raise HTTPException(404, 'Vendor PO not found')
    return obj


def _validate_vendor_po_transition(current: str, new: str):
    allowed = ALLOWED_TRANSITIONS.get(current, set())
    if new not in allowed:
        raise VendorPOStatusError(
            f'Cannot transition vendor PO from {current!r} to {new!r}. '
            f'Allowed: {sorted(allowed)}'
        )


def create_vendor_po(db, data, actor_id):
    numbering = NumberingService(db)
    po_no = data.get('po_no') or numbering.next_vendor_po_no()

    if db.scalar(select(VendorPO).where(VendorPO.po_no == po_no)):
        raise HTTPException(409, 'po_no already exists')

    vendor = db.scalar(select(Vendor).where(Vendor.vendor_code == data['vendor_code']))
    if not vendor:
        raise HTTPException(400, f'Unknown vendor_code: {data["vendor_code"]}')

    project = None
    if data.get('project_ref'):
        from app.models.master import Project
        project = db.scalar(select(Project).where(Project.project_ref == data['project_ref']))
        if not project:
            raise HTTPException(400, f'Unknown project_ref: {data["project_ref"]}')

    status = data.get('status') or 'draft'
    po_date = data.get('po_date')
    if isinstance(po_date, str):
        try:
            po_date = datetime.strptime(po_date, '%Y-%m-%d').date()
        except ValueError:
            raise HTTPException(400, f'Invalid po_date: {po_date}')

    po = VendorPO(
        po_no=po_no,
        po_date=po_date,
        vendor_id=vendor.vendor_id,
        project_id=project.project_id if project else None,
        status=status,
        current_revision_no=0,
        notes=data.get('notes'),
    )
    db.add(po)
    db.flush()

    for idx, line in enumerate(data.get('lines', []), start=1):
        _add_vendor_po_line(db, po.vendor_po_id, idx, line)

    _audit(db, 'vendor_pos', po.vendor_po_id, 'create', actor_id, None, {
        'po_no': po.po_no, 'vendor_code': vendor.vendor_code,
        'status': po.status, 'line_count': len(data.get('lines', []))
    })
    _commit(db)
    db.refresh(po)
    return po


def _add_vendor_po_line(db, vendor_po_id, line_no, line):
    item_code = line.get('item_code')
    if not item_code:
        raise HTTPException(400, f'Line {line_no}: item_code is required')

    item_kind = line.get('item_kind') or 'profile'
    line_type = line.get('line_type') or ('service' if item_kind == 'service' else 'material')

    # Coating service lines need a parent_line_id
    parent_line_id = line.get('parent_line_id')
    if line_type == 'service' and not parent_line_id:
        raise HTTPException(400, f'Line {line_no}: coating service line requires parent_line_id')

    finish = None
    if line.get('finish_code'):
        finish = db.scalar(select(Finish).where(Finish.finish_code == line['finish_code']))
        if not finish:
            raise HTTPException(400, f'Line {line_no}: unknown finish_code {line["finish_code"]}')

    qty = _parse_decimal(line.get('qty'))
    if qty is None or qty <= 0:
        raise HTTPException(400, f'Line {line_no}: qty must be > 0')

    gst_pct = _parse_decimal(line.get('gst_pct')) or Decimal('18')
    state_code = line.get('state_code')

    line_obj = VendorPOLine(
        vendor_po_id=vendor_po_id,
        line_no=line_no,
        item_kind=item_kind,
        item_code=item_code,
        service_item_id=line.get('service_item_id'),
        finish_id=finish.finish_id if finish else None,
        qty=qty,
        length_mm=_parse_decimal(line.get('length_mm')),
        uom=line.get('uom') or 'mm',
        rate_inr=_parse_decimal(line.get('rate_inr')),
        gst_pct=gst_pct,
        state_code=state_code,
        parent_line_id=parent_line_id,
        notes=line.get('notes'),
        status='open',
    )
    db.add(line_obj)
    return line_obj


def update_vendor_po_status(db, vendor_po_id, new_status, reason, actor_id):
    po = get_vendor_po(db, vendor_po_id)
    try:
        _validate_vendor_po_transition(po.status, new_status)
    except VendorPOStatusError as exc:
        raise HTTPException(400, str(exc))

    before = {'status': po.status, 'current_revision_no': po.current_revision_no}
    po.status = new_status
    if reason:
        po.notes = (po.notes or '') + f'\n[status change {before["status"]} -> {new_status}: {reason}]'
    _audit(db, 'vendor_pos', po.vendor_po_id, 'status_transition', actor_id, before,
           {'status': po.status, 'reason': reason})
    _commit(db)
    db.refresh(po)
    return po


def suggest_rate(db, item_code: str, finish_code: Optional[str],
                 item_kind: str = 'profile') -> Optional[dict]:
    """Public wrapper for _suggest_vendor_rate."""
    return _suggest_vendor_rate(db, item_code, finish_code, item_kind)
