"""Tests for allocations and traceability invariants (Stage 2 scope)."""

from decimal import Decimal

from sqlalchemy import select

import pytest
from fastapi import HTTPException

from app.models.master import Finish, Profile, System, Vendor
from app.models.orders import (
    ClientPO, ClientPOLine, POLineAllocation, VendorPO, VendorPOLine,
)
from app.models.platform import Role, User
from app.services.allocation_service import (
    create_allocation, delete_allocation, list_allocations, unallocated_report,
    update_allocation,
)
from app.services.seed_service import ensure_roles, ensure_admin_user
from app.core.security import hash_password


def _seed(db):
    roles = ensure_roles(db)
    admin = ensure_admin_user(db, roles)
    sys = System(system_code='SYS-1', name='System One')
    db.add(sys)
    db.flush()
    db.add(Profile(die_no='FK-DIE-001', description='Test profile', system_id=sys.system_id,
                   weight_kg_per_m=Decimal('2.5'), std_length_mm=6000))
    db.add(Finish(finish_code='FK-PC-7035', type='powder'))
    db.add(Vendor(vendor_code='FK-V-EXT-1', name='Vendor One', category='extrusion'))
    db.commit()

    # Create project + client PO + line
    cp = ClientPO(
        po_no='CPO-001', status='confirmed', current_revision_no=0,
        project_id=None, fabricator_id=None,
    )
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

    # Create vendor PO + line
    vendor = db.scalar(select(Vendor).where(Vendor.vendor_code == 'FK-V-EXT-1'))
    vp = VendorPO(
        po_no='VPO-001', status='issued', current_revision_no=0,
        vendor_id=vendor.vendor_id,
    )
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


def test_create_allocation_success(db):
    admin, cpo_id, cpl_id, vpo_id, vpl_id = _seed(db)
    alloc = create_allocation(db, vpl_id, cpl_id, Decimal('50'), None, 'Test alloc', admin.user_id)
    assert alloc.allocated_qty == Decimal('50')


def test_allocation_t2_over_allocation_vendor(db):
    admin, cpo_id, cpl_id, vpo_id, vpl_id = _seed(db)
    # First allocation of 80
    create_allocation(db, vpl_id, cpl_id, Decimal('80'), None, 'First', admin.user_id)
    # Second allocation of 30 would exceed vendor qty of 100
    with pytest.raises(HTTPException) as exc:
        create_allocation(db, vpl_id, cpl_id, Decimal('30'), None, 'Second', admin.user_id)
    assert exc.value.status_code == 400
    assert 'Over-allocation' in str(exc.value.detail)


def test_allocation_t3_over_allocation_client(db):
    admin, cpo_id, cpl_id, vpo_id, vpl_id = _seed(db)
    # First allocation of 80
    create_allocation(db, vpl_id, cpl_id, Decimal('80'), None, 'First', admin.user_id)
    # Second allocation of 30 would exceed client qty of 100
    with pytest.raises(HTTPException) as exc:
        create_allocation(db, vpl_id, cpl_id, Decimal('30'), None, 'Second', admin.user_id)
    assert exc.value.status_code == 400


def test_allocation_t4_item_mismatch(db):
    admin, cpo_id, cpl_id, vpo_id, vpl_id = _seed(db)
    # Change vendor line item code
    vpl = db.get(VendorPOLine, vpl_id)
    vpl.item_code = 'WRONG-ITEM'
    db.commit()

    with pytest.raises(HTTPException) as exc:
        create_allocation(db, vpl_id, cpl_id, Decimal('10'), None, 'Mismatch', admin.user_id)
    assert exc.value.status_code == 400
    assert 'Item mismatch' in str(exc.value.detail)


def test_allocation_t12_cancelled_line(db):
    admin, cpo_id, cpl_id, vpo_id, vpl_id = _seed(db)
    cpl = db.get(ClientPOLine, cpl_id)
    cpl.status = 'cancelled'
    db.commit()

    with pytest.raises(HTTPException) as exc:
        create_allocation(db, vpl_id, cpl_id, Decimal('10'), None, 'Cancelled', admin.user_id)
    assert exc.value.status_code == 400


def test_allocation_delete_not_draft(db):
    admin, cpo_id, cpl_id, vpo_id, vpl_id = _seed(db)
    alloc = create_allocation(db, vpl_id, cpl_id, Decimal('50'), None, 'Test', admin.user_id)
    # Vendor PO is already 'issued', not 'draft'
    with pytest.raises(HTTPException) as exc:
        delete_allocation(db, alloc.allocation_id, admin.user_id)
    assert exc.value.status_code == 400


def test_list_allocations(db):
    admin, cpo_id, cpl_id, vpo_id, vpl_id = _seed(db)
    create_allocation(db, vpl_id, cpl_id, Decimal('50'), None, 'Test', admin.user_id)
    items, total = list_allocations(db, client_po_line_id=cpl_id, page=1, page_size=50)
    assert total == 1


def test_unallocated_report(db):
    admin, cpo_id, cpl_id, vpo_id, vpl_id = _seed(db)
    create_allocation(db, vpl_id, cpl_id, Decimal('30'), None, 'Test', admin.user_id)
    report = unallocated_report(db, cpo_id)
    assert len(report) == 1
    assert report[0]['unallocated_qty'] == Decimal('70')
    assert report[0]['fully_allocated'] is False
