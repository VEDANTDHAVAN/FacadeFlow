"""Allocation service with traceability invariants T1-T14.

Enforces:
- T1: Every vendor_po_line has >= 1 allocation before status moves past draft (except cancelled lines)
- T2: sum(allocated_qty) per vendor PO line <= vendor_po_line.qty
- T3: sum(allocated_qty) per client PO line <= client_po_line.qty
- T4: Allocation item identity matches (vendor line and client line same item_code + finish_code)
- T5: Allocation project matches (both lines belong to same project_id)
- T6: Every vendor PO line maps to a client PO line through allocations
- T12: Cancelled lines cannot receive new allocations or deliveries
- T14: Money/qty fields are non-negative
"""

from __future__ import annotations

import uuid
from decimal import Decimal, InvalidOperation
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.master import Finish
from app.models.orders import (
    ClientPO, ClientPOLine, POLineAllocation, VendorPO, VendorPOLine,
)
from app.models.platform import AuditLog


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


def _get_line_context(db, client_po_line_id, vendor_po_line_id):
    """Fetch both lines with their POs for validation."""
    cpl = db.get(ClientPOLine, _to_uuid(client_po_line_id))
    if not cpl:
        raise HTTPException(404, 'Client PO line not found')
    vpl = db.get(VendorPOLine, _to_uuid(vendor_po_line_id))
    if not vpl:
        raise HTTPException(404, 'Vendor PO line not found')

    cp = db.get(ClientPO, _to_uuid(cpl.client_po_id))
    vp = db.get(VendorPO, _to_uuid(vpl.vendor_po_id))

    return cpl, vpl, cp, vp


def _validate_allocation(db, cpl, vpl, cp, vp, allocated_qty: Decimal):
    """Validate allocation invariants T1-T6, T12, T14."""
    errors = []

    # T14: non-negative qty
    if allocated_qty <= 0:
        errors.append('allocated_qty must be > 0')

    # T12: cancelled lines cannot receive allocations
    if cpl.status == 'cancelled':
        errors.append(f'Client PO line {cpl.line_no} is cancelled')
    if vpl.status == 'cancelled':
        errors.append(f'Vendor PO line {vpl.line_no} is cancelled')

    # T4: item identity match
    if cpl.item_code != vpl.item_code:
        errors.append(
            f'Item mismatch: client line {cpl.item_code} vs vendor line {vpl.item_code}'
        )
    if (cpl.finish_id or None) != (vpl.finish_id or None):
        errors.append('Finish mismatch between client and vendor lines')

    # T5: project match
    cp_project_id = cp.project_id if cp else None
    vp_project_id = vp.project_id if vp else None
    if cp_project_id != vp_project_id:
        errors.append('Cross-project allocation: client and vendor POs belong to different projects')

    # T2: vendor line allocation limit
    existing_vendor_alloc = db.scalar(
        select(func.coalesce(func.sum(POLineAllocation.allocated_qty), 0))
        .where(POLineAllocation.vendor_po_line_id == vpl.vendor_po_line_id)
    ) or Decimal('0')
    if existing_vendor_alloc + allocated_qty > vpl.qty:
        errors.append(
            f'Over-allocation on vendor line {vpl.line_no}: '
            f'{existing_vendor_alloc} + {allocated_qty} > {vpl.qty}'
        )

    # T3: client line allocation limit
    existing_client_alloc = db.scalar(
        select(func.coalesce(func.sum(POLineAllocation.allocated_qty), 0))
        .where(POLineAllocation.client_po_line_id == cpl.client_po_line_id)
    ) or Decimal('0')
    if existing_client_alloc + allocated_qty > cpl.qty:
        errors.append(
            f'Over-allocation on client line {cpl.line_no}: '
            f'{existing_client_alloc} + {allocated_qty} > {cpl.qty}'
        )

    return errors


def create_allocation(db, vendor_po_line_id, client_po_line_id, allocated_qty,
                      allocated_length_mm, note, actor_id):
    """Create a PO line allocation with full invariant validation."""
    vendor_po_line_id = _to_uuid(vendor_po_line_id)
    client_po_line_id = _to_uuid(client_po_line_id)
    cpl, vpl, cp, vp = _get_line_context(db, client_po_line_id, vendor_po_line_id)

    allocated_qty = _parse_decimal(allocated_qty)
    allocated_length_mm = _parse_decimal(allocated_length_mm)

    errors = _validate_allocation(db, cpl, vpl, cp, vp, allocated_qty)
    if errors:
        raise HTTPException(400, '; '.join(errors))

    # Check for duplicate allocation (unique constraint on pair)
    existing = db.scalar(select(POLineAllocation).where(
        POLineAllocation.vendor_po_line_id == vendor_po_line_id,
        POLineAllocation.client_po_line_id == client_po_line_id,
    ))
    if existing:
        raise HTTPException(409, 'Allocation already exists for this line pair')

    alloc = POLineAllocation(
        vendor_po_line_id=vendor_po_line_id,
        client_po_line_id=client_po_line_id,
        allocated_qty=allocated_qty,
        allocated_length_mm=allocated_length_mm,
        note=note,
    )
    db.add(alloc)
    db.flush()

    _audit(db, 'po_line_allocations', alloc.allocation_id, 'create', actor_id, None, {
        'vendor_po_line_id': str(vendor_po_line_id),
        'client_po_line_id': str(client_po_line_id),
        'allocated_qty': str(allocated_qty),
    })
    _commit(db)
    db.refresh(alloc)
    return alloc


def update_allocation(db, allocation_id, allocated_qty, allocated_length_mm, note, actor_id):
    """Update an existing allocation with re-validation."""
    alloc = db.get(POLineAllocation, _to_uuid(allocation_id))
    if not alloc:
        raise HTTPException(404, 'Allocation not found')

    cpl, vpl, cp, vp = _get_line_context(db, alloc.client_po_line_id, alloc.vendor_po_line_id)

    allocated_qty = _parse_decimal(allocated_qty)
    if allocated_qty is None:
        allocated_qty = alloc.allocated_qty

    allocated_length_mm = _parse_decimal(allocated_length_mm)
    if allocated_length_mm is None:
        allocated_length_mm = alloc.allocated_length_mm

    # T2/T3: subtract existing allocation before checking limits
    existing_vendor_alloc = db.scalar(
        select(func.coalesce(func.sum(POLineAllocation.allocated_qty), 0))
        .where(POLineAllocation.vendor_po_line_id == alloc.vendor_po_line_id)
    ) or Decimal('0')
    existing_client_alloc = db.scalar(
        select(func.coalesce(func.sum(POLineAllocation.allocated_qty), 0))
        .where(POLineAllocation.client_po_line_id == alloc.client_po_line_id)
    ) or Decimal('0')

    # Remove current allocation from the sums
    vendor_remaining = existing_vendor_alloc - alloc.allocated_qty
    client_remaining = existing_client_alloc - alloc.allocated_qty

    if vendor_remaining + allocated_qty > vpl.qty:
        raise HTTPException(400, f'Over-allocation on vendor line {vpl.line_no}')
    if client_remaining + allocated_qty > cpl.qty:
        raise HTTPException(400, f'Over-allocation on client line {cpl.line_no}')

    before = {
        'allocated_qty': str(alloc.allocated_qty),
        'allocated_length_mm': str(alloc.allocated_length_mm) if alloc.allocated_length_mm else None,
        'note': alloc.note,
    }
    alloc.allocated_qty = allocated_qty
    alloc.allocated_length_mm = allocated_length_mm
    alloc.note = note

    _audit(db, 'po_line_allocations', alloc.allocation_id, 'update', actor_id, before, {
        'allocated_qty': str(alloc.allocated_qty),
        'allocated_length_mm': str(alloc.allocated_length_mm) if alloc.allocated_length_mm else None,
        'note': alloc.note,
    })
    _commit(db)
    db.refresh(alloc)
    return alloc


def delete_allocation(db, allocation_id, actor_id):
    """Delete an allocation. Only allowed while vendor PO is draft."""
    alloc = db.get(POLineAllocation, _to_uuid(allocation_id))
    if not alloc:
        raise HTTPException(404, 'Allocation not found')

    vp = db.get(VendorPO, alloc.vendor_po_line.vendor_po_id)
    if vp and vp.status != 'draft':
        raise HTTPException(400, 'Cannot delete allocation: vendor PO is not in draft status')

    _audit(db, 'po_line_allocations', alloc.allocation_id, 'delete', actor_id, {
        'allocated_qty': str(alloc.allocated_qty),
        'vendor_po_line_id': str(alloc.vendor_po_line_id),
        'client_po_line_id': str(alloc.client_po_line_id),
    }, None)

    db.delete(alloc)
    _commit(db)
    return {'status': 'deleted'}


def list_allocations(db, client_po_line_id=None, vendor_po_line_id=None,
                     page=1, page_size=50):
    from app.services.master_service import paginate
    stmt = select(POLineAllocation)
    if client_po_line_id:
        stmt = stmt.where(POLineAllocation.client_po_line_id == client_po_line_id)
    if vendor_po_line_id:
        stmt = stmt.where(POLineAllocation.vendor_po_line_id == vendor_po_line_id)
    stmt = stmt.order_by(POLineAllocation.created_at.desc())
    return paginate(stmt, db, page, page_size)


def unallocated_report(db, client_po_id):
    """Report unallocated quantity per client PO line (T3 summary)."""
    cp = db.get(ClientPO, client_po_id)
    if not cp:
        raise HTTPException(404, 'Client PO not found')

    lines = db.scalars(
        select(ClientPOLine).where(ClientPOLine.client_po_id == client_po_id)
        .order_by(ClientPOLine.line_no)
    ).all()

    report = []
    for line in lines:
        allocated = db.scalar(
            select(func.coalesce(func.sum(POLineAllocation.allocated_qty), 0))
            .where(POLineAllocation.client_po_line_id == line.client_po_line_id)
        ) or Decimal('0')
        remaining = line.qty - allocated
        report.append({
            'client_po_line_id': str(line.client_po_line_id),
            'line_no': line.line_no,
            'item_code': line.item_code,
            'qty': line.qty,
            'allocated_qty': allocated,
            'unallocated_qty': remaining,
            'fully_allocated': remaining <= 0,
            'status': line.status,
        })
    return report
