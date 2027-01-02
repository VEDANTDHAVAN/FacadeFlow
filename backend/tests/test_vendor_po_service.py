"""Tests for vendor POs (Stage 2 scope)."""

from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.models.master import Finish, System, Vendor
from app.models.orders import VendorPO, VendorPOLine
from app.models.platform import Role, User
from app.services.seed_service import ensure_roles, ensure_admin_user
from app.services.vendor_po_service import (
    create_vendor_po, get_vendor_po, list_vendor_pos, suggest_rate,
    update_vendor_po_status, ALLOWED_TRANSITIONS, VendorPOStatusError,
)
from app.core.security import hash_password


def _seed(db):
    roles = ensure_roles(db)
    admin = ensure_admin_user(db, roles)
    sys = System(system_code='SYS-1', name='System One')
    db.add(sys)
    db.flush()
    from app.models.master import Profile
    db.add(Profile(die_no='FK-DIE-001', description='Test profile', system_id=sys.system_id,
                   weight_kg_per_m=Decimal('2.5'), std_length_mm=6000))
    db.add(Finish(finish_code='FK-PC-7035', type='powder'))
    db.add(Vendor(vendor_code='FK-V-EXT-1', name='Vendor One', category='extrusion'))
    db.add(Vendor(vendor_code='FK-V-EXT-2', name='Vendor Two', category='extrusion'))
    db.commit()
    return admin


def _vendor_po_payload():
    return {
        'vendor_code': 'FK-V-EXT-1',
        'po_date': '2026-02-02',
        'status': 'draft',
        'notes': 'Test vendor PO',
        'lines': [
            {'item_code': 'FK-DIE-001', 'finish_code': 'FK-PC-7035', 'qty': 100,
             'length_mm': 6000, 'rate_inr': 300, 'gst_pct': 18, 'state_code': 'MH'},
        ],
    }


def test_create_vendor_po(db):
    admin = _seed(db)
    payload = _vendor_po_payload()
    payload['po_no'] = 'VPO-TEST-001'
    po = create_vendor_po(db, payload, admin.user_id)
    assert po.po_no == 'VPO-TEST-001'
    assert po.status == 'draft'


def test_vendor_po_auto_numbering(db):
    admin = _seed(db)
    p1 = create_vendor_po(db, _vendor_po_payload(), admin.user_id)
    payload2 = _vendor_po_payload()
    payload2['po_no'] = None  # auto-generate
    p2 = create_vendor_po(db, payload2, admin.user_id)
    assert p1.po_no != p2.po_no
    assert p1.po_no.startswith('VPO-')
    assert p2.po_no.startswith('VPO-')


def test_create_vendor_po_duplicate(db):
    admin = _seed(db)
    payload = _vendor_po_payload()
    payload['po_no'] = 'VPO-TEST-001'
    create_vendor_po(db, payload, admin.user_id)
    with pytest.raises(HTTPException) as exc:
        create_vendor_po(db, payload, admin.user_id)
    assert exc.value.status_code == 409


def test_vendor_po_status_transitions(db):
    admin = _seed(db)
    payload = _vendor_po_payload()
    po = create_vendor_po(db, payload, admin.user_id)

    po = update_vendor_po_status(db, po.vendor_po_id, 'pending_approval', 'Submit', admin.user_id)
    assert po.status == 'pending_approval'

    po = update_vendor_po_status(db, po.vendor_po_id, 'issued', 'Approve', admin.user_id)
    assert po.status == 'issued'


def test_vendor_po_invalid_transition(db):
    admin = _seed(db)
    payload = _vendor_po_payload()
    po = create_vendor_po(db, payload, admin.user_id)

    with pytest.raises(HTTPException) as exc:
        update_vendor_po_status(db, po.vendor_po_id, 'delivered', 'Skip', admin.user_id)
    assert exc.value.status_code == 400


def test_suggest_rate(db):
    admin = _seed(db)
    # No rates yet - should return None
    result = suggest_rate(db, 'FK-DIE-001', 'FK-PC-7035', 'profile')
    assert result is None


def test_allowed_transitions():
    assert 'pending_approval' in ALLOWED_TRANSITIONS['draft']
    assert 'issued' in ALLOWED_TRANSITIONS['pending_approval']
    assert 'partially_delivered' in ALLOWED_TRANSITIONS['issued']
    assert not ALLOWED_TRANSITIONS['delivered']
    assert not ALLOWED_TRANSITIONS['cancelled']


def test_gst_type_different_states():
    from app.services.vendor_po_service import _gst_type
    assert _gst_type('MH', 'GJ') == 'IGST'
    assert _gst_type('MH', 'MH') == 'CGST/SGST'
    assert _gst_type(None, 'MH') == 'IGST'
    assert _gst_type('MH', None) == 'IGST'
