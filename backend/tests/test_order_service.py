"""Tests for projects and client POs (Stage 2 scope)."""

from decimal import Decimal
from typing import Any

import pytest
from fastapi import HTTPException

from app.models.master import Fabricator, Project, System
from app.models.orders import ClientPO, ClientPOLine
from app.models.platform import Role, User
from app.schemas.master import ProjectIn
from app.services.master_service import paginate
from app.services.order_service import (
    create_client_po, create_project, get_client_po, get_project,
    import_client_pos, list_client_pos, update_client_po_status,
    ALLOWED_TRANSITIONS, ClientPOStatusError,
)
from app.services.seed_service import ensure_roles, ensure_admin_user
from app.core.security import hash_password


def _seed(db):
    roles = ensure_roles(db)
    admin = ensure_admin_user(db, roles)
    sys = System(system_code='SYS-1', name='System One')
    db.add(sys)
    db.flush()
    fab = Fabricator(name='Fab One')
    db.add(fab)
    db.commit()
    return admin, sys, fab


def _proj(name: str, ref: str | None = None, fab: str | None = 'Fab One') -> ProjectIn:
    return ProjectIn(project_ref=ref, fabricator_name=fab, name=name,
                     status='active', start_date=None, notes=None)


# ---- Projects ----

def test_project_auto_numbering(db):
    admin, sys, fab = _seed(db)
    p1 = create_project(db, _proj('P1'), admin.user_id)
    p2 = create_project(db, _proj('P2', fab=None), admin.user_id)
    assert p1.project_ref.startswith('FO-')
    assert p2.project_ref.startswith('FO-')
    assert p1.project_ref != p2.project_ref


def test_project_custom_ref(db):
    admin, sys, fab = _seed(db)
    p = create_project(db, _proj('Custom', 'FO-27-999'), admin.user_id)
    assert p.project_ref == 'FO-27-999'


def test_project_duplicate_ref_rejected(db):
    admin, sys, fab = _seed(db)
    create_project(db, _proj('P1', 'DUP-27-001'), admin.user_id)
    with pytest.raises(HTTPException) as exc:
        create_project(db, _proj('P2', 'DUP-27-001'), admin.user_id)
    assert exc.value.status_code == 409


# ---- Client POs ----

def _client_po_payload() -> dict[str, Any]:
    return {
        'po_no': 'CPO-001',
        'po_date': '2026-02-01',
        'fabricator_name': 'Fab One',
        'project_ref': None,
        'status': 'draft',
        'notes': 'Test PO',
        'lines': [
            {'item_code': 'FK-DIE-001', 'finish_code': None, 'qty': 100,
             'length_mm': 6000, 'rate_inr': 500, 'gst_pct': 18},
        ],
    }


def test_create_client_po(db):
    admin, sys, fab = _seed(db)
    payload = _client_po_payload()
    po = create_client_po(db, payload, admin.user_id)
    assert po.po_no == 'CPO-001'
    assert po.status == 'draft'
    assert po.internal_ref is not None
    assert po.internal_ref.startswith('CPI-')


def test_create_client_po_duplicate_po_no(db):
    admin, sys, fab = _seed(db)
    payload = _client_po_payload()
    create_client_po(db, payload, admin.user_id)
    with pytest.raises(HTTPException) as exc:
        create_client_po(db, payload, admin.user_id)
    assert exc.value.status_code == 409


def test_client_po_status_transitions(db):
    admin, sys, fab = _seed(db)
    payload = _client_po_payload()
    po = create_client_po(db, payload, admin.user_id)

    po = update_client_po_status(db, po.client_po_id, 'confirmed', 'Ready', admin.user_id)
    assert po.status == 'confirmed'

    po = update_client_po_status(db, po.client_po_id, 'in_progress', 'Started', admin.user_id)
    assert po.status == 'in_progress'

    po = update_client_po_status(db, po.client_po_id, 'completed', 'Done', admin.user_id)
    assert po.status == 'completed'


def test_client_po_invalid_transition(db):
    admin, sys, fab = _seed(db)
    payload = _client_po_payload()
    po = create_client_po(db, payload, admin.user_id)

    with pytest.raises(HTTPException) as exc:
        update_client_po_status(db, po.client_po_id, 'completed', 'Skip', admin.user_id)
    assert exc.value.status_code == 400
    assert 'Cannot transition' in str(exc.value.detail)


def test_client_po_import(db):
    admin, sys, fab = _seed(db)
    rows = [
        {'po_no': 'IMP-001', 'date': '2026-02-01', 'fabricator': 'Fab One',
         'project_ref': '', 'item_code': 'FK-DIE-001', 'finish_code': '',
         'qty': '50', 'length_mm': '6000', 'rate_inr': '300', 'gst_pct': '18'},
        {'po_no': 'IMP-001', 'date': '2026-02-01', 'fabricator': 'Fab One',
         'project_ref': '', 'item_code': 'FK-DIE-002', 'finish_code': '',
         'qty': '25', 'length_mm': '3000', 'rate_inr': '200', 'gst_pct': '18'},
    ]
    report = import_client_pos(db, rows, admin.user_id, dry_run=False)
    assert report['created'] == 2
    assert report['errors'] == []

    pos, total = list_client_pos(db, None, None, 1, 50)
    assert total >= 1


def test_client_po_import_dry_run(db):
    admin, sys, fab = _seed(db)
    rows = [
        {'po_no': 'DRY-001', 'date': '2026-02-01', 'fabricator': 'Fab One',
         'project_ref': '', 'item_code': 'FK-DIE-001', 'finish_code': '',
         'qty': '50', 'length_mm': '6000', 'rate_inr': '300', 'gst_pct': '18'},
    ]
    report = import_client_pos(db, rows, admin.user_id, dry_run=True)
    assert report['dry_run'] is True

    pos, total = list_client_pos(db, None, None, 1, 50)
    assert total == 0


# ---- Allowed transitions ----

def test_allowed_transitions():
    assert 'confirmed' in ALLOWED_TRANSITIONS['draft']
    assert 'cancelled' in ALLOWED_TRANSITIONS['draft']
    assert 'completed' not in ALLOWED_TRANSITIONS['draft']
    assert 'in_progress' in ALLOWED_TRANSITIONS['confirmed']
    assert not ALLOWED_TRANSITIONS['completed']
    assert not ALLOWED_TRANSITIONS['cancelled']
