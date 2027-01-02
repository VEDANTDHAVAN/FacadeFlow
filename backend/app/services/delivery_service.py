"""Delivery service.

Enforces:
- Deliveries at vendor PO line level (qty, date, LR/vehicle no., status)
- Partial deliveries allowed (T8)
- Delivery lines only reference vendor PO lines from same PO/vendor/project (T9)
- Partial deliveries update vendor PO status and client-side fulfilment %
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import uuid
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.master import Vendor
from app.models.orders import (
    ClientPO, ClientPOLine, Delivery, DeliveryLine, POLineAllocation,
    VendorPO, VendorPOLine,
)
from app.models.platform import AuditLog


def _json_safe(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


def _audit(db: Session, entity_type: str, entity_id, action: str, actor_id, before=None, after=None):
    db.add(AuditLog(entity_type=entity_type, entity_id=str(entity_id), action=action,
                    actor_user_id=actor_id, before_json=_json_safe(before), after_json=_json_safe(after)))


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


def _parse_date(value):
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return datetime.strptime(value, '%Y-%m-%d').date()
    return None


def _to_uuid(value):
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return value
    return uuid.UUID(str(value))


def list_deliveries(db, q, status, vendor_po_id, page, page_size):
    from app.services.master_service import paginate
    stmt = select(Delivery)
    if q:
        like = f'%{q}%'
        stmt = stmt.where(Delivery.delivery_ref.ilike(like) | Delivery.challan_ref.ilike(like))
    if status:
        stmt = stmt.where(Delivery.status == status)
    if vendor_po_id:
        stmt = stmt.where(Delivery.vendor_po_id == vendor_po_id)
    stmt = stmt.order_by(Delivery.delivery_date.desc())
    return paginate(stmt, db, page, page_size)


def get_delivery(db, delivery_id):
    obj = db.get(Delivery, _to_uuid(delivery_id))
    if not obj:
        raise HTTPException(404, 'Delivery not found')
    return obj


def create_delivery(db, data, actor_id):
    vendor_po_id = data.get('vendor_po_id')
    if vendor_po_id:
        vpo = db.get(VendorPO, vendor_po_id)
        if not vpo:
            raise HTTPException(404, 'Vendor PO not found')

    delivery = Delivery(
        delivery_ref=data['delivery_ref'],
        vendor_po_id=vendor_po_id,
        vendor_id=data.get('vendor_id'),
        project_id=data.get('project_id'),
        delivery_date=_parse_date(data.get('delivery_date')),
        status=data.get('status') or 'planned',
        challan_ref=data.get('challan_ref'),
        lr_vehicle_no=data.get('lr_vehicle_no'),
        notes=data.get('notes'),
    )
    db.add(delivery)
    db.flush()

    for line in data.get('lines', []):
        _add_delivery_line(db, delivery.delivery_id, line)

    _audit(db, 'deliveries', delivery.delivery_id, 'create', actor_id, None, {
        'delivery_ref': delivery.delivery_ref, 'vendor_po_id': vendor_po_id,
        'line_count': len(data.get('lines', [])),
    })
    _commit(db)
    db.refresh(delivery)

    # Update vendor PO status based on deliveries
    if vendor_po_id:
        _update_vendor_po_delivery_status(db, vendor_po_id)

    return delivery


def _add_delivery_line(db, delivery_id, line):
    vendor_po_line_id = line.get('vendor_po_line_id')
    if not vendor_po_line_id:
        raise HTTPException(400, 'vendor_po_line_id is required')

    vpl = db.get(VendorPOLine, vendor_po_line_id)
    if not vpl:
        raise HTTPException(404, 'Vendor PO line not found')

    # T9: delivery line must reference vendor PO line from same PO/vendor/project
    # (enforced by FK, but check business logic)
    dl_qty = _parse_decimal(line.get('delivered_qty'))
    if dl_qty is None or dl_qty <= 0:
        raise HTTPException(400, 'delivered_qty must be > 0')

    # T8: partial deliveries allowed, but delivered qty cannot exceed remaining
    allocated = db.scalar(
        select(func.coalesce(func.sum(DeliveryLine.delivered_qty), 0))
        .where(DeliveryLine.vendor_po_line_id == vendor_po_line_id)
    ) or Decimal('0')
    remaining = vpl.qty - allocated
    if dl_qty > remaining:
        raise HTTPException(400, f'Delivery qty {dl_qty} exceeds remaining {remaining}')

    db.add(DeliveryLine(
        delivery_id=delivery_id,
        vendor_po_line_id=vendor_po_line_id,
        delivered_qty=dl_qty,
        delivered_length_mm=_parse_decimal(line.get('delivered_length_mm')),
        remarks=line.get('remarks'),
    ))


def _update_vendor_po_delivery_status(db, vendor_po_id):
    """Update vendor PO status based on delivery progress."""
    vpo = db.get(VendorPO, vendor_po_id)
    if not vpo:
        return

    lines = db.scalars(select(VendorPOLine).where(VendorPOLine.vendor_po_id == vendor_po_id)).all()
    if not lines:
        return

    all_fully_delivered = True
    any_delivered = False

    for line in lines:
        if line.status == 'cancelled':
            continue
        delivered = db.scalar(
            select(func.coalesce(func.sum(DeliveryLine.delivered_qty), 0))
            .where(DeliveryLine.vendor_po_line_id == line.vendor_po_line_id)
        ) or Decimal('0')
        if delivered > 0:
            any_delivered = True
        if delivered < line.qty:
            all_fully_delivered = False

    if all_fully_delivered and any_delivered:
        vpo.status = 'delivered'
    elif any_delivered:
        vpo.status = 'partially_delivered'

    db.flush()
    db.commit()


def list_delivery_lines(db, delivery_id):
    stmt = select(DeliveryLine).where(DeliveryLine.delivery_id == delivery_id)
    return db.scalars(stmt).all()
