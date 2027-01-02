"""BOM (Bill of Materials) service.

Generates BOM lines from client PO lines. Each BOM line references a
catalogue item and finish, with computed weight (kg/m x length x qty)
and coating area (m2) where area_m2_per_m is known on the profile.
"""

from __future__ import annotations

import uuid
from decimal import Decimal, InvalidOperation
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.master import Finish, Gasket, Profile, Project, ThermalBreak
from app.models.orders import BOMLine, ClientPOLine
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


def _compute_weight(item_kind: str, item, qty: Decimal, length_mm: Optional[Decimal]) -> Optional[Decimal]:
    """Compute weight in kg: kg_per_m * length(m) * qty."""
    if item_kind != 'profile' or not length_mm:
        return None
    weight_kg_per_m = getattr(item, 'weight_kg_per_m', None)
    if not weight_kg_per_m:
        return None
    length_m = length_mm / Decimal('1000')
    return weight_kg_per_m * length_m * qty


def _compute_coating_area(item, qty: Decimal, length_mm: Optional[Decimal],
                          area_m2_per_m: Optional[Decimal]) -> Optional[Decimal]:
    """Compute coating area in m2: area_m2_per_m * length(m) * qty."""
    if not area_m2_per_m or not length_mm:
        return None
    length_m = length_mm / Decimal('1000')
    return area_m2_per_m * length_m * qty


def list_bom_lines(db, project_id, q, page, page_size):
    from app.services.master_service import paginate
    stmt = select(BOMLine).where(BOMLine.project_id == project_id)
    if q:
        like = f'%{q}%'
        stmt = stmt.where(BOMLine.item_code.ilike(like))
    stmt = stmt.order_by(BOMLine.bom_line_id)
    return paginate(stmt, db, page, page_size)


def generate_bom_from_client_po_line(db, project_id, client_po_line_id, actor_id,
                                     wastage_pct: Decimal = Decimal('0')):
    """Generate a BOM line from a client PO line.

    Computes weight and coating area from the profile catalogue.
    """
    cpl = db.get(ClientPOLine, uuid.UUID(str(client_po_line_id)))
    if not cpl:
        raise HTTPException(404, 'Client PO line not found')

    project = db.get(Project, uuid.UUID(str(project_id)))
    if not project:
        raise HTTPException(404, 'Project not found')

    # Resolve catalogue item
    item = None
    item_kind = cpl.item_kind
    if item_kind == 'profile':
        item = db.scalar(select(Profile).where(Profile.die_no == cpl.item_code))
    elif item_kind == 'gasket':
        from app.models.master import Gasket
        item = db.scalar(select(Gasket).where(Gasket.item_code == cpl.item_code))
    elif item_kind == 'thermal_break':
        from app.models.master import ThermalBreak
        item = db.scalar(select(ThermalBreak).where(ThermalBreak.item_code == cpl.item_code))

    if not item:
        raise HTTPException(400, f'Unknown {item_kind}: {cpl.item_code}')

    finish = None
    if cpl.finish_id:
        finish = db.get(Finish, cpl.finish_id)

    weight = _compute_weight(item_kind, item, cpl.qty, cpl.length_mm)
    area_m2 = _compute_coating_area(item, cpl.qty, cpl.length_mm,
                                    getattr(item, 'area_m2_per_m', None))

    # Derived qty accounts for wastage
    derived_qty = cpl.qty * (Decimal('1') + wastage_pct / Decimal('100'))

    bom = BOMLine(
        project_id=project_id,
        source_client_po_line_id=cpl.client_po_line_id,
        item_kind=item_kind,
        item_code=cpl.item_code,
        finish_id=cpl.finish_id,
        qty=cpl.qty,
        length_mm=cpl.length_mm,
        wastage_pct=wastage_pct,
        derived_qty=derived_qty,
        source='client_po',
        status='draft',
    )
    db.add(bom)
    db.flush()

    # Store computed values in a structured way (could extend model)
    _audit(db, 'bom_lines', bom.bom_line_id, 'create', actor_id, None, {
        'item_code': bom.item_code, 'qty': str(bom.qty),
        'computed_weight_kg': str(weight) if weight else None,
        'computed_area_m2': str(area_m2) if area_m2 else None,
        'derived_qty': str(derived_qty),
    })
    _commit(db)
    db.refresh(bom)
    return {
        'bom_line': bom,
        'computed_weight_kg': weight,
        'computed_coating_area_m2': area_m2,
    }
