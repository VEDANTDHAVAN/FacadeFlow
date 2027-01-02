"""Tests for deliveries (Stage 2 scope)."""

from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.models.master import Finish, Profile, System, Vendor
from app.models.orders import (
    ClientPO, ClientPOLine, Delivery, DeliveryLine, POLineAllocation,
    VendorPO, VendorPOLine,
)
from app.services.delivery_service import create_delivery, list_deliveries
from app.services.seed_service import ensure_roles, ensure_admin_user
from app.core.security import hash_password


def _seed(db):
    roles = ensure_roles(db)
    admin = ensure_admin_user(db, roles)
    sys = System(system_code='SYS-1', name='System One')
    db.add(sys)
    db.flush()
    db.add(Profile(die_no='FK-DIE-001', description='Test', system_id=sys.system_id,
                   weight_kg_per_m=Decimal('2.5'), std_length_mm=6000))
    db.add(Finish(finish_code='FK-PC-7035', type='powder'))
    vendor = Vendor(vendor_code='FK-V-EXT-1', name='Vendor One', category='extrusion')
    db.add(vendor)
    db.commit()

    cp = ClientPO(po_no='CPO-001', status='confirmed', current_revision_no=0)
    db.add(cp)
    db.flush()
    cpl = ClientPOLine(
        client_po_id=cp.client_po_id, line_no=1, item_kind='profile',
        item_code='FK-DIE-001', finish_id=None, qty=Decimal('100'),
        length_mm=Decimal('6000'), uom='mm', rate_inr=Decimal('500'),
        gst_pct=Decimal('18'), status='active',
    )
    db.add(cpl)
    db.flush()

    vp = VendorPO(po_no='VPO-001', status='issued', current_revision_no=0, vendor_id=vendor.vendor_id)
    db.add(vp)
    db.flush()
    vpl = VendorPOLine(
        vendor_po_id=vp.vendor_po_id, line_no=1, item_kind='profile',
        item_code='FK-DIE-001', finish_id=None, qty=Decimal('100'),
        length_mm=Decimal('6000'), uom='mm', rate_inr=Decimal('300'),
        gst_pct=Decimal('18'), status='open',
    )
    db.add(vpl)
    db.commit()

    return admin, cp.client_po_id, cpl.client_po_line_id, vp.vendor_po_id, vpl.vendor_po_line_id


def test_create_delivery(db):
    admin, cpo_id, cpl_id, vpo_id, vpl_id = _seed(db)
    delivery = create_delivery(db, {
        'delivery_ref': 'DEL-001',
        'vendor_po_id': vpo_id,
        'delivery_date': '2026-02-15',
        'status': 'partial',
        'challan_ref': 'CH-001',
        'lr_vehicle_no': 'KA-01-1234',
        'lines': [
            {'vendor_po_line_id': vpl_id, 'delivered_qty': 40,
             'delivered_length_mm': 2400, 'remarks': 'Partial'},
        ],
    }, admin.user_id)
    assert delivery.delivery_ref == 'DEL-001'
    assert delivery.status == 'partial'


def test_delivery_exceeds_remaining_rejected(db):
    admin, cpo_id, cpl_id, vpo_id, vpl_id = _seed(db)
    # First delivery of 80
    create_delivery(db, {
        'delivery_ref': 'DEL-001',
        'vendor_po_id': vpo_id,
        'lines': [{'vendor_po_line_id': vpl_id, 'delivered_qty': 80}],
    }, admin.user_id)
    # Second delivery of 30 would exceed remaining 20
    with pytest.raises(HTTPException) as exc:
        create_delivery(db, {
            'delivery_ref': 'DEL-002',
            'vendor_po_id': vpo_id,
            'lines': [{'vendor_po_line_id': vpl_id, 'delivered_qty': 30}],
        }, admin.user_id)
    assert exc.value.status_code == 400


def test_list_deliveries(db):
    admin, cpo_id, cpl_id, vpo_id, vpl_id = _seed(db)
    create_delivery(db, {
        'delivery_ref': 'DEL-001',
        'vendor_po_id': vpo_id,
        'lines': [{'vendor_po_line_id': vpl_id, 'delivered_qty': 40}],
    }, admin.user_id)
    items, total = list_deliveries(db, None, None, vpo_id, 1, 50)
    assert total == 1
