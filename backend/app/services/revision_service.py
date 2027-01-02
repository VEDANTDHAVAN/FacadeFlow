"""Revision service with immutable snapshots, approval workflow, impact alerts.

Enforces:
- PO revisions are immutable: creates po_revisions row with before/after snapshot
- Client PO revision needs Sales approval; vendor PO revision needs Purchase approval
- When a client PO revision is approved, create impact alerts (T11)
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.master import Finish
from app.models.orders import (
    ClientPO, ClientPOLine, PORevision, VendorPO, VendorPOLine, POLineAllocation,
)
from app.models.documents import ImpactAlert
from app.models.platform import AuditLog, User
from app.services.allocation_service import unallocated_report


def _audit(db: Session, entity_type: str, entity_id, action: str, actor_id, before=None, after=None):
    db.add(AuditLog(entity_type=entity_type, entity_id=str(entity_id), action=action,
                    actor_user_id=actor_id, before_json=before, after_json=after))


def _commit(db: Session):
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise


def _json_safe(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


def _snapshot_client_po(db, po: ClientPO) -> dict:
    lines = []
    for line in po.client_po_lines:
        lines.append({
            'line_no': line.line_no,
            'item_code': line.item_code,
            'finish_code': line.finish.finish_code if line.finish else None,
            'qty': line.qty,
            'length_mm': line.length_mm,
            'rate_inr': line.rate_inr,
            'gst_pct': line.gst_pct,
            'status': line.status,
        })
    return {
        'po_no': po.po_no,
        'status': po.status,
        'current_revision_no': po.current_revision_no,
        'notes': po.notes,
        'lines': lines,
    }


def _snapshot_vendor_po(db, po: VendorPO) -> dict:
    lines = []
    for line in po.vendor_po_lines:
        lines.append({
            'line_no': line.line_no,
            'item_code': line.item_code,
            'item_kind': line.item_kind,
            'qty': line.qty,
            'length_mm': line.length_mm,
            'rate_inr': line.rate_inr,
            'gst_pct': line.gst_pct,
            'status': line.status,
        })
    return {
        'po_no': po.po_no,
        'status': po.status,
        'current_revision_no': po.current_revision_no,
        'notes': po.notes,
        'lines': lines,
    }


def create_po_revision(db, po_kind: str, po_id: str, reason: str,
                       changed_lines: list[dict], actor_id) -> PORevision:
    """Create a PO revision with before/after snapshot (pending approval)."""
    if po_kind == 'client':
        po = db.get(ClientPO, po_id)
        if not po:
            raise HTTPException(404, 'Client PO not found')
        before = _snapshot_client_po(db, po)
        after = _snapshot_client_po(db, po)
        for change in changed_lines:
            for line in after['lines']:
                if line['line_no'] == change['line_no']:
                    line[change['field']] = change['new_value']
        revision = PORevision(
            po_kind=po_kind,
            client_po_id=po_id,
            revision_no=po.current_revision_no + 1,
            revised_by_user_id=actor_id,
            reason=reason,
            before_snapshot=_json_safe(before),
            after_snapshot=_json_safe(after),
            status='draft',
            approval_status='pending',
        )
    elif po_kind == 'vendor':
        po = db.get(VendorPO, po_id)
        if not po:
            raise HTTPException(404, 'Vendor PO not found')
        before = _snapshot_vendor_po(db, po)
        after = _snapshot_vendor_po(db, po)
        for change in changed_lines:
            for line in after['lines']:
                if line['line_no'] == change['line_no']:
                    line[change['field']] = change['new_value']
        revision = PORevision(
            po_kind=po_kind,
            vendor_po_id=po_id,
            revision_no=po.current_revision_no + 1,
            revised_by_user_id=actor_id,
            reason=reason,
            before_snapshot=_json_safe(before),
            after_snapshot=_json_safe(after),
            status='draft',
            approval_status='pending',
        )
    else:
        raise HTTPException(400, f'Invalid po_kind: {po_kind}')

    db.add(revision)
    db.flush()

    _audit(db, 'po_revisions', revision.po_revision_id, 'create', actor_id, None, {
        'po_kind': po_kind, 'revision_no': revision.revision_no, 'reason': reason,
    })
    _commit(db)
    db.refresh(revision)
    return revision


def approve_po_revision(db, revision_id: str, actor_id) -> PORevision:
    """Approve a pending revision. Sales for client PO, Purchase for vendor PO."""
    revision = db.get(PORevision, revision_id)
    if not revision:
        raise HTTPException(404, 'Revision not found')
    if revision.approval_status != 'pending':
        raise HTTPException(400, f'Revision already {revision.approval_status}')

    required_role = 'sales_estimator' if revision.po_kind == 'client' else 'purchase'
    user = db.get(User, actor_id)
    user_roles = {r.code for r in user.roles} if user else set()
    if 'admin' not in user_roles and required_role not in user_roles:
        raise HTTPException(403, f'{required_role.upper()} approval required')

    if revision.po_kind == 'client':
        po = db.get(ClientPO, revision.client_po_id)
        after = revision.after_snapshot or {}
        po.status = after.get('status', po.status)
        po.notes = after.get('notes', po.notes)
        po.current_revision_no = revision.revision_no

        for change_line in after.get('lines', []):
            line = db.scalar(select(ClientPOLine).where(
                ClientPOLine.client_po_id == po.client_po_id,
                ClientPOLine.line_no == change_line['line_no'],
            ))
            if line:
                for field, value in change_line.items():
                    if field == 'line_no':
                        continue
                    if field == 'finish_code':
                        from app.services.master_service import _get_finish_by_code
                        finish = _get_finish_by_code(db, value) if value else None
                        line.finish_id = finish.finish_id if finish else None
                    else:
                        setattr(line, field, value)

        _create_impact_alerts_for_revision(db, po, revision)

    elif revision.po_kind == 'vendor':
        po = db.get(VendorPO, revision.vendor_po_id)
        after = revision.after_snapshot or {}
        po.status = after.get('status', po.status)
        po.notes = after.get('notes', po.notes)
        po.current_revision_no = revision.revision_no

    revision.approval_status = 'approved'
    revision.approved_by_user_id = actor_id
    revision.approved_at = datetime.utcnow()
    revision.status = 'applied'

    _audit(db, 'po_revisions', revision.po_revision_id, 'approve', actor_id,
           {'approval_status': 'pending'}, {'approval_status': 'approved'})
    _commit(db)
    db.refresh(revision)
    return revision


def _create_impact_alerts_for_revision(db, po: ClientPO, revision: PORevision):
    """Create impact alerts for affected vendor PO lines (T11)."""
    client_line_ids = [str(l.client_po_line_id) for l in po.client_po_lines]
    if not client_line_ids:
        return

    allocations = db.scalars(select(POLineAllocation).where(
        POLineAllocation.client_po_line_id.in_(client_line_ids)
    )).all()

    for alloc in allocations:
        vpl = db.get(VendorPOLine, alloc.vendor_po_line_id)
        if vpl and vpl.status not in ('cancelled', 'delivered'):
            alert = ImpactAlert(
                project_id=po.project_id,
                trigger_kind='po_revision',
                trigger_entity_id=revision.po_revision_id,
                affected_entity_kind='vendor_po_line',
                affected_entity_id=alloc.vendor_po_line_id,
                severity='warning',
                message=(f'Client PO {po.po_no} revision {revision.revision_no} '
                         f'affects allocated vendor line {vpl.line_no}'),
                status='open',
            )
            db.add(alert)

    db.flush()
