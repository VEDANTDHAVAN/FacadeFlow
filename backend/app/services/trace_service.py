"""Trace view service.

Forward trace: Client PO line -> BOM line -> Vendor PO line(s) -> Coating line -> Deliveries
Reverse trace: Vendor PO line -> Client PO lines
"""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.orders import (
    BOMLine, ClientPO, ClientPOLine, Delivery, DeliveryLine,
    POLineAllocation, VendorPO, VendorPOLine,
)


def _to_decimal(value) -> Optional[Decimal]:
    if value is None:
        return None
    return Decimal(str(value))


def trace_forward(db, client_po_line_id: str) -> dict:
    """Forward trace: client PO line -> BOM -> vendor PO lines -> deliveries."""
    cpl = db.get(ClientPOLine, client_po_line_id)
    if not cpl:
        raise HTTPException(404, 'Client PO line not found')

    cp = db.get(ClientPO, cpl.client_po_id)

    # BOM lines from this client PO line
    bom_lines = db.scalars(select(BOMLine).where(
        BOMLine.source_client_po_line_id == client_po_line_id
    )).all()

    # Allocations from this client PO line
    allocations = db.scalars(select(POLineAllocation).where(
        POLineAllocation.client_po_line_id == client_po_line_id
    )).all()

    vendor_lines = []
    for alloc in allocations:
        vpl = db.get(VendorPOLine, alloc.vendor_po_line_id)
        if not vpl:
            continue
        vpo = db.get(VendorPO, vpl.vendor_po_id)

        # Deliveries for this vendor PO line
        delivery_lines = db.scalars(select(DeliveryLine).where(
            DeliveryLine.vendor_po_line_id == vpl.vendor_po_line_id
        )).all()
        delivered_qty = sum((dl.delivered_qty for dl in delivery_lines), Decimal('0'))

        # Check if this is a coating service line (has parent)
        is_coating = vpl.item_kind == 'service'
        parent_line = None
        if vpl.parent_line_id:
            parent_line = db.get(VendorPOLine, vpl.parent_line_id)

        vendor_lines.append({
            'vendor_po_line_id': str(vpl.vendor_po_line_id),
            'vendor_po_no': vpo.po_no if vpo else None,
            'vendor_po_status': vpo.status if vpo else None,
            'line_no': vpl.line_no,
            'item_kind': vpl.item_kind,
            'item_code': vpl.item_code,
            'is_coating_service': is_coating,
            'parent_line_id': str(vpl.parent_line_id) if vpl.parent_line_id else None,
            'parent_line_no': parent_line.line_no if parent_line else None,
            'qty_ordered': vpl.qty,
            'qty_allocated': alloc.allocated_qty,
            'qty_delivered': delivered_qty,
            'status': vpl.status,
        })

    return {
        'client_po_line_id': str(cpl.client_po_line_id),
        'client_po_no': cp.po_no if cp else None,
        'client_po_status': cp.status if cp else None,
        'line_no': cpl.line_no,
        'item_kind': cpl.item_kind,
        'item_code': cpl.item_code,
        'qty_ordered': cpl.qty,
        'qty_allocated': sum((a.allocated_qty for a in allocations), Decimal('0')),
        'status': cpl.status,
        'bom_lines': [{
            'bom_line_id': str(b.bom_line_id),
            'item_code': b.item_code,
            'qty': b.qty,
            'derived_qty': b.derived_qty,
            'status': b.status,
        } for b in bom_lines],
        'vendor_lines': vendor_lines,
    }


def trace_reverse(db, vendor_po_line_id: str) -> dict:
    """Reverse trace: vendor PO line -> client PO lines."""
    vpl = db.get(VendorPOLine, vendor_po_line_id)
    if not vpl:
        raise HTTPException(404, 'Vendor PO line not found')

    vpo = db.get(VendorPO, vpl.vendor_po_id)

    # Allocations to this vendor PO line
    allocations = db.scalars(select(POLineAllocation).where(
        POLineAllocation.vendor_po_line_id == vendor_po_line_id
    )).all()

    client_lines = []
    for alloc in allocations:
        cpl = db.get(ClientPOLine, alloc.client_po_line_id)
        if not cpl:
            continue
        cp = db.get(ClientPO, cpl.client_po_id)

        # Deliveries for this vendor PO line
        delivery_lines = db.scalars(select(DeliveryLine).where(
            DeliveryLine.vendor_po_line_id == vpl.vendor_po_line_id
        )).all()
        delivered_qty = sum((dl.delivered_qty for dl in delivery_lines), Decimal('0'))

        client_lines.append({
            'client_po_line_id': str(cpl.client_po_line_id),
            'client_po_no': cp.po_no if cp else None,
            'client_po_status': cp.status if cp else None,
            'line_no': cpl.line_no,
            'item_code': cpl.item_code,
            'qty_ordered': cpl.qty,
            'qty_allocated': alloc.allocated_qty,
            'qty_delivered': delivered_qty,
            'vendor_po_line_qty': vpl.qty,
            'status': cpl.status,
        })

    return {
        'vendor_po_line_id': str(vpl.vendor_po_line_id),
        'vendor_po_no': vpo.po_no if vpo else None,
        'vendor_po_status': vpo.status if vpo else None,
        'line_no': vpl.line_no,
        'item_code': vpl.item_code,
        'qty_ordered': vpl.qty,
        'qty_allocated': sum((a.allocated_qty for a in allocations), Decimal('0')),
        'status': vpl.status,
        'client_lines': client_lines,
    }


def trace_project(db, project_id: str) -> dict:
    """Project-level trace: all client POs with allocation/delivery summary."""
    client_pos = db.scalars(select(ClientPO).where(ClientPO.project_id == project_id)).all()

    project_summary = []
    for cp in client_pos:
        lines = db.scalars(select(ClientPOLine).where(
            ClientPOLine.client_po_id == cp.client_po_id
        )).all()

        line_details = []
        for line in lines:
            allocated = db.scalar(
                select(func.coalesce(func.sum(POLineAllocation.allocated_qty), 0))
                .where(POLineAllocation.client_po_line_id == line.client_po_line_id)
            ) or Decimal('0')
            line_details.append({
                'line_no': line.line_no,
                'item_code': line.item_code,
                'qty_ordered': line.qty,
                'qty_allocated': allocated,
                'unallocated': line.qty - allocated,
                'status': line.status,
            })

        project_summary.append({
            'client_po_id': str(cp.client_po_id),
            'po_no': cp.po_no,
            'status': cp.status,
            'lines': line_details,
        })

    return {
        'project_id': project_id,
        'client_pos': project_summary,
    }
