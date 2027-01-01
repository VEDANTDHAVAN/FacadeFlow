import csv
import io
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
import uuid

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import func, select

from app.models.documents import ImpactAlert
from app.models.master import Profile, Project, ServiceItem, Vendor, VendorRate
from app.models.orders import (
    ClientPO, ClientPOLine, DeliveryLine, POLineAllocation, PORevision,
    VendorPO, VendorPOLine,
)
from app.models.platform import AuditLog
from app.schemas.master import (
    FabricatorIn, FinishIn, ProfileIn, ProjectIn, ServiceItemIn, SystemIn,
    VendorIn, VendorRateIn,
)
from app.schemas.orders import (
    AllocationIn, ClientPOIn, ClientPOLineIn, DeliveryIn, DeliveryLineIn,
    RevisionIn, VendorPOIn, VendorPOLineIn, VendorRevisionIn,
)
from app.services import master_service, order_service
from app.services.seed_service import ensure_admin_user, ensure_roles
from tests.helpers import auth_headers_for, make_user


ROOT = Path(__file__).resolve().parents[2]
FAKE_DEMO = ROOT / 'data' / 'examples_FAKE' / 'demo'


def _setup(db):
    roles = ensure_roles(db)
    actor = ensure_admin_user(db, roles).user_id
    master_service.create_system(db, SystemIn(system_code='SYS-T', name='Test system'), actor)
    master_service.create_finish(db, FinishIn(finish_code='FX-1', type='powder'), actor)
    master_service.create_finish(db, FinishIn(finish_code='FX-2', type='anodised'), actor)
    master_service.create_vendor(db, VendorIn(
        vendor_code='V-EXT', name='Extrusion vendor', category='extrusion',
        gstin='27ABCDE1234F1Z5', lead_time_days=8,
    ), actor)
    master_service.create_vendor(db, VendorIn(
        vendor_code='V-POW', name='Coating vendor', category='powder_coating',
        gstin='29ABCDE1234F1Z5', lead_time_days=3,
    ), actor)
    master_service.create_profile(db, ProfileIn(
        die_no='DIE-1', description='Profile one', system_code='SYS-T',
        weight_kg_per_m=Decimal('2'), std_length_mm=6000,
        allowed_finish_codes=['FX-1', 'FX-2'],
    ), actor)
    master_service.create_profile(db, ProfileIn(
        die_no='DIE-2', description='Profile two', system_code='SYS-T',
        weight_kg_per_m=Decimal('1.5'), std_length_mm=6000,
        allowed_finish_codes=['FX-1', 'FX-2'],
    ), actor)
    master_service.create_service_item(db, ServiceItemIn(
        service_code='SVC-COAT', name='Powder coating',
        category='powder_coating', unit='pcs',
    ), actor)
    master_service.create_fabricator(db, FabricatorIn(name='Fabricator T'), actor)
    project = master_service.create_project(db, ProjectIn(
        name='Project T', fabricator_name='Fabricator T',
    ), actor)
    return actor, project


def _client_po(db, actor, project, *, qty=Decimal('10'), item='DIE-1',
               finish='FX-1', status='active'):
    po = order_service.create_client_po(db, ClientPOIn(
        po_no=f'CPO-{uuid.uuid4().hex[:8]}',
        project_id=project.project_id,
        lines=[ClientPOLineIn(
            line_no=1, item_kind='profile', item_code=item, finish_code=finish,
            qty=qty, length_mm=Decimal('1000'), unit='pcs', status=status,
        )],
    ), actor)
    return po, uuid.UUID(po['lines'][0]['client_po_line_id'])


def _vendor_po(db, actor, project, *, vendor='V-EXT', item='DIE-1',
               finish=None, qty=Decimal('10'), unit='pcs', length=Decimal('1000')):
    po = order_service.create_vendor_po(db, VendorPOIn(
        vendor_code=vendor,
        project_id=project.project_id,
        lines=[VendorPOLineIn(
            item_kind='profile', item_code=item, finish_code=finish,
            qty=qty, length_mm=length, unit=unit, rate=Decimal('10'),
        )],
    ), actor)
    return po, uuid.UUID(po['lines'][0]['vendor_po_line_id'])


def _allocate(db, actor, vendor_line_id, client_line_id, qty=Decimal('10')):
    return order_service.create_allocation(db, AllocationIn(
        vendor_po_line_id=vendor_line_id,
        client_po_line_id=client_line_id,
        qty_allocated=qty,
    ), actor)


def _issue(db, actor, vendor_po_id):
    order_service.submit_vendor_po(db, vendor_po_id, actor)
    return order_service.approve_vendor_po(db, vendor_po_id, actor)


def test_project_numbering_status_transitions_and_bom_weight(db):
    actor, project = _setup(db)
    assert re.fullmatch(r'FO-\d{2}-\d{3}', project.project_ref)
    po, _ = _client_po(db, actor, project)
    with pytest.raises(HTTPException) as exc:
        order_service.transition_client_po(db, uuid.UUID(po['client_po_id']), 'in_progress', actor)
    assert exc.value.status_code == 409
    order_service.transition_client_po(db, uuid.UUID(po['client_po_id']), 'confirmed', actor)
    order_service.transition_client_po(db, uuid.UUID(po['client_po_id']), 'in_progress', actor)
    bom = order_service.bom_for_client_po(db, uuid.UUID(po['client_po_id']), actor)
    assert bom[0]['weight_kg'] == Decimal('20')
    assert bom[0]['coating_area_sqm'] is None
    assert db.scalar(select(AuditLog).where(AuditLog.entity_type == 'client_pos',
                                            AuditLog.action == 'status_change'))


def test_material_allocations_enforce_t1_to_t6_and_t12(db):
    actor, project = _setup(db)
    po, client_line_id = _client_po(db, actor, project)
    vendor_po, vendor_line_id = _vendor_po(db, actor, project)
    with pytest.raises(HTTPException) as exc:
        _issue(db, actor, uuid.UUID(vendor_po['vendor_po_id']))
    assert exc.value.status_code == 409
    assert order_service.vendor_po_detail(db, uuid.UUID(vendor_po['vendor_po_id']))['status'] == 'pending_approval'
    _allocate(db, actor, vendor_line_id, client_line_id)
    assert order_service.approve_vendor_po(db, uuid.UUID(vendor_po['vendor_po_id']), actor)['status'] == 'issued'
    with pytest.raises(HTTPException) as exc:
        _allocate(db, actor, vendor_line_id, client_line_id)
    assert exc.value.status_code == 409  # T6: duplicate pair

    too_large_po, too_large_client = _client_po(db, actor, project, qty=Decimal('20'))
    short_vendor, short_vendor_line = _vendor_po(db, actor, project, qty=Decimal('10'))
    with pytest.raises(HTTPException) as exc:
        _allocate(db, actor, short_vendor_line, too_large_client, Decimal('11'))
    assert exc.value.status_code == 409  # T2: vendor line capacity

    small_client_po, small_client = _client_po(db, actor, project, qty=Decimal('10'))
    large_vendor, large_vendor_line = _vendor_po(db, actor, project, qty=Decimal('20'))
    with pytest.raises(HTTPException) as exc:
        _allocate(db, actor, large_vendor_line, small_client, Decimal('11'))
    assert exc.value.status_code == 409  # T3: client line capacity

    mismatched_po, mismatched_line = _vendor_po(db, actor, project, item='DIE-2')
    with pytest.raises(HTTPException) as exc:
        _allocate(db, actor, mismatched_line, client_line_id)
    assert exc.value.status_code == 400  # T4: item identity

    other_project = master_service.create_project(db, ProjectIn(
        name='Project other', fabricator_name='Fabricator T',
    ), actor)
    other_client_po, other_client_line = _client_po(db, actor, other_project)
    cross_project_vendor_po, cross_project_vendor_line = _vendor_po(db, actor, project)
    with pytest.raises(HTTPException) as exc:
        _allocate(db, actor, cross_project_vendor_line, other_client_line)
    assert exc.value.status_code == 400  # T5: project identity

    cancelled_po, cancelled_client = _client_po(db, actor, project, status='cancelled')
    another_vendor, another_vendor_line = _vendor_po(db, actor, project)
    with pytest.raises(HTTPException) as exc:
        _allocate(db, actor, another_vendor_line, cancelled_client)
    assert exc.value.status_code == 409  # T12: cancelled client line
    assert db.scalar(select(func.count()).select_from(POLineAllocation)) == 1


def test_allocation_length_capacity_and_valid_length(db):
    actor, project = _setup(db)
    _, client_line_id = _client_po(db, actor, project)
    vendor_po, vendor_line_id = _vendor_po(db, actor, project)
    with pytest.raises(HTTPException) as exc:
        order_service.create_allocation(db, AllocationIn(
            vendor_po_line_id=vendor_line_id,
            client_po_line_id=client_line_id,
            qty_allocated=Decimal('10'),
            allocated_length_mm=Decimal('1001'),
        ), actor)
    assert exc.value.status_code == 409
    allocation = order_service.create_allocation(db, AllocationIn(
        vendor_po_line_id=vendor_line_id,
        client_po_line_id=client_line_id,
        qty_allocated=Decimal('10'),
        allocated_length_mm=Decimal('1000'),
    ), actor)
    assert allocation['allocated_length_mm'] == Decimal('1000')


def test_allocation_rejects_finish_mismatch_but_allows_bare_parent_for_coating(db):
    actor, project = _setup(db)
    _, client_line_id = _client_po(db, actor, project)
    _, wrong_finish_line = _vendor_po(db, actor, project, finish='FX-2')
    with pytest.raises(HTTPException) as exc:
        _allocate(db, actor, wrong_finish_line, client_line_id)
    assert exc.value.status_code == 400

    _, parent_line_id = _vendor_po(db, actor, project, finish=None)
    _allocate(db, actor, parent_line_id, client_line_id)
    assert db.scalar(select(POLineAllocation).where(
        POLineAllocation.vendor_po_line_id == parent_line_id
    )) is not None


def test_service_parent_coverage_conversion_issue_and_warning_rules(db):
    actor, project = _setup(db)
    client_po, client_line_id = _client_po(db, actor, project)
    bare_po, parent_line_id = _vendor_po(db, actor, project)
    _allocate(db, actor, parent_line_id, client_line_id)

    with pytest.raises(HTTPException) as exc:
        order_service.create_vendor_po(db, VendorPOIn(
            vendor_code='V-POW', project_id=project.project_id,
            lines=[VendorPOLineIn(item_kind='service', line_type='service',
                                  item_code='SVC-COAT', finish_code='FX-1',
                                  qty=Decimal('1'), unit='pcs', rate=Decimal('1'))],
        ), actor)
    assert exc.value.status_code == 400  # T7: parent required

    service_po = order_service.create_vendor_po(db, VendorPOIn(
        vendor_code='V-POW', project_id=project.project_id,
        lines=[VendorPOLineIn(item_kind='service', line_type='service',
                              item_code='SVC-COAT', finish_code='FX-1',
                              qty=Decimal('20'), unit='kg', rate=Decimal('1'),
                              parent_line_id=parent_line_id)],
    ), actor)
    service_po_id = uuid.UUID(service_po['vendor_po_id'])
    service_line_id = uuid.UUID(service_po['lines'][0]['vendor_po_line_id'])
    assert service_po['lines'][0]['line_type'] == 'service'
    assert db.scalar(select(func.count()).select_from(POLineAllocation).where(
        POLineAllocation.vendor_po_line_id == service_line_id
    )) == 0

    with pytest.raises(HTTPException) as exc:
        order_service.add_vendor_po_line(db, service_po_id, VendorPOLineIn(
            item_kind='service', line_type='service', item_code='SVC-COAT',
            finish_code='FX-1', qty=Decimal('0.01'), unit='kg',
            parent_line_id=parent_line_id, rate=Decimal('1'),
        ), actor)
    assert exc.value.status_code == 409  # T15: converted aggregate exceeds allowed coverage

    order_service.submit_vendor_po(db, service_po_id, actor)
    with pytest.raises(HTTPException) as exc:
        order_service.approve_vendor_po(db, service_po_id, actor)
    assert exc.value.status_code == 409  # T16: parent PO is not issued yet
    _issue(db, actor, uuid.UUID(bare_po['vendor_po_id']))
    assert order_service.approve_vendor_po(db, service_po_id, actor)['status'] == 'issued'

    trace = order_service.trace_client_po(db, uuid.UUID(client_po['client_po_id']))
    assert trace['warnings'] == []
    assert trace['lines'][0]['vendor_lines'][0]['coating_lines'][0]['vendor_po_no'] == service_po['po_no']

    other_po, other_line = _vendor_po(db, actor, project, item='DIE-2')
    uncoated_po, uncoated_line = _client_po(db, actor, project, item='DIE-2', finish='FX-1')
    _allocate(db, actor, other_line, uncoated_line)
    _issue(db, actor, uuid.UUID(other_po['vendor_po_id']))
    warning_trace = order_service.trace_client_po(db, uuid.UUID(uncoated_po['client_po_id']))
    assert warning_trace['warnings'][0]['code'] == 'coating_service_missing'  # T17


def test_delivery_partial_completion_and_po_scope_rules(db):
    actor, project = _setup(db)
    _, client_line_id = _client_po(db, actor, project)
    po, line_id = _vendor_po(db, actor, project)
    _allocate(db, actor, line_id, client_line_id)
    _issue(db, actor, uuid.UUID(po['vendor_po_id']))

    partial = order_service.create_delivery(db, DeliveryIn(
        delivery_ref='LR-1',
        vendor_po_id=uuid.UUID(po['vendor_po_id']),
        delivery_date=date.today(),
        lines=[DeliveryLineIn(vendor_po_line_id=line_id, delivered_qty=Decimal('4'))],
    ), actor)
    assert partial['status'] == 'partial'
    current = order_service.vendor_po_detail(db, uuid.UUID(po['vendor_po_id']))
    assert current['status'] == 'partially_delivered'

    with pytest.raises(HTTPException) as exc:
        order_service.create_delivery(db, DeliveryIn(
            delivery_ref='LR-over',
            vendor_po_id=uuid.UUID(po['vendor_po_id']),
            delivery_date=date.today(),
            lines=[DeliveryLineIn(vendor_po_line_id=line_id, delivered_qty=Decimal('7'))],
        ), actor)
    assert exc.value.status_code == 409  # T8: cannot deliver beyond remaining

    other_po, other_line = _vendor_po(db, actor, project, item='DIE-2')
    with pytest.raises(HTTPException) as exc:
        order_service.create_delivery(db, DeliveryIn(
            delivery_ref='LR-wrong-po',
            vendor_po_id=uuid.UUID(po['vendor_po_id']),
            delivery_date=date.today(),
            lines=[DeliveryLineIn(vendor_po_line_id=other_line, delivered_qty=Decimal('1'))],
        ), actor)
    assert exc.value.status_code == 400  # T9

    complete = order_service.create_delivery(db, DeliveryIn(
        delivery_ref='LR-2',
        vendor_po_id=uuid.UUID(po['vendor_po_id']),
        delivery_date=date.today(),
        lines=[DeliveryLineIn(vendor_po_line_id=line_id, delivered_qty=Decimal('6'))],
    ), actor)
    assert complete['status'] == 'delivered'
    assert order_service.vendor_po_detail(db, uuid.UUID(po['vendor_po_id']))['status'] == 'delivered'
    assert order_service.trace_client_po(db, uuid.UUID(_client_po(db, actor, project)[0]['client_po_id']))['fulfilment_pct'] == 0


def test_duplicate_delivery_lines_aggregate_and_parent_cancellation_alerts(db):
    actor, project = _setup(db)
    _, client_line_id = _client_po(db, actor, project)
    material_po, material_line_id = _vendor_po(db, actor, project)
    _allocate(db, actor, material_line_id, client_line_id)
    service_po = order_service.create_vendor_po(db, VendorPOIn(
        vendor_code='V-POW', project_id=project.project_id,
        lines=[VendorPOLineIn(
            line_type='service', item_kind='service', item_code='SVC-COAT',
            finish_code='FX-1', qty=Decimal('10'), unit='pcs',
            parent_line_id=material_line_id, rate=Decimal('1'),
        )],
    ), actor)
    _issue(db, actor, uuid.UUID(material_po['vendor_po_id']))
    _issue(db, actor, uuid.UUID(service_po['vendor_po_id']))
    delivered = order_service.create_delivery(db, DeliveryIn(
        delivery_ref='LR-DUP',
        vendor_po_id=uuid.UUID(material_po['vendor_po_id']),
        delivery_date=date.today(),
        lines=[
            DeliveryLineIn(vendor_po_line_id=material_line_id, delivered_qty=Decimal('4')),
            DeliveryLineIn(vendor_po_line_id=material_line_id, delivered_qty=Decimal('2')),
        ],
    ), actor)
    assert delivered['status'] == 'partial'
    assert sum(line['delivered_qty'] for line in delivered['lines']) == Decimal('6')

    order_service.cancel_vendor_po(db, uuid.UUID(material_po['vendor_po_id']), actor)
    assert db.scalar(select(ImpactAlert).where(
        ImpactAlert.trigger_kind == 'vendor_parent_cancelled',
        ImpactAlert.affected_entity_id == uuid.UUID(service_po['lines'][0]['vendor_po_line_id']),
    )) is not None


def test_client_revision_approval_snapshot_impact_alerts_and_trace(db):
    actor, project = _setup(db)
    client_po, client_line_id = _client_po(db, actor, project)
    vendor_po, vendor_line_id = _vendor_po(db, actor, project)
    _allocate(db, actor, vendor_line_id, client_line_id)
    _issue(db, actor, uuid.UUID(vendor_po['vendor_po_id']))
    order_service.create_delivery(db, DeliveryIn(
        delivery_ref='LR-rev',
        vendor_po_id=uuid.UUID(vendor_po['vendor_po_id']),
        delivery_date=date.today(),
        lines=[DeliveryLineIn(vendor_po_line_id=vendor_line_id, delivered_qty=Decimal('4'))],
    ), actor)

    revised = order_service.create_client_revision(db, uuid.UUID(client_po['client_po_id']), RevisionIn(
        reason='FAKE client quantity change',
        lines=[ClientPOLineIn(
            line_no=1, item_kind='profile', item_code='DIE-1', finish_code='FX-1',
            qty=Decimal('12'), length_mm=Decimal('1000'), unit='pcs',
        )],
    ), actor)
    assert revised['approval_status'] == 'pending'
    assert order_service.client_po_detail(db, uuid.UUID(client_po['client_po_id']))['lines'][0]['qty'] == Decimal('10')
    order_service.decide_revision(db, uuid.UUID(revised['po_revision_id']), True, actor)

    revision = db.get(PORevision, uuid.UUID(revised['po_revision_id']))
    assert revision.approval_status == 'approved'
    assert revision.before_snapshot['lines'][0]['qty'] == 10
    assert revision.after_snapshot['lines'][0]['qty'] == 12
    changed = order_service.client_po_detail(db, uuid.UUID(client_po['client_po_id']))
    assert changed['current_revision_no'] == 1
    assert changed['lines'][0]['qty'] == Decimal('12')

    alerts = db.scalars(select(ImpactAlert).where(
        ImpactAlert.trigger_entity_id == revision.po_revision_id
    )).all()
    assert any(alert.affected_entity_kind == 'vendor_po_line' for alert in alerts)
    assert any(alert.affected_entity_kind == 'delivery_line' for alert in alerts)
    trace = order_service.trace_client_po(db, uuid.UUID(client_po['client_po_id']))
    assert trace['lines'][0]['delivered_qty'] == Decimal('4')
    assert trace['fulfilment_pct'] == Decimal('33.33333333333333333333333333')


def test_vendor_revision_requires_purchase_decision_and_preserves_impacts(db):
    actor, project = _setup(db)
    _, client_line_id = _client_po(db, actor, project)
    vendor_po, vendor_line_id = _vendor_po(db, actor, project)
    _allocate(db, actor, vendor_line_id, client_line_id)
    _issue(db, actor, uuid.UUID(vendor_po['vendor_po_id']))
    revised = order_service.create_vendor_revision(db, uuid.UUID(vendor_po['vendor_po_id']), VendorRevisionIn(
        reason='FAKE rate update',
        lines=[VendorPOLineIn(
            line_no=1, item_kind='profile', item_code='DIE-1', qty=Decimal('12'),
            length_mm=Decimal('1000'), unit='pcs', rate=Decimal('11'),
        )],
    ), actor)
    order_service.decide_revision(db, uuid.UUID(revised['po_revision_id']), True, actor)
    updated = order_service.vendor_po_detail(db, uuid.UUID(vendor_po['vendor_po_id']))
    assert updated['current_revision_no'] == 1
    assert updated['lines'][0]['rate'] == Decimal('11')
    assert db.scalar(select(ImpactAlert).where(
        ImpactAlert.trigger_entity_id == uuid.UUID(revised['po_revision_id']),
        ImpactAlert.affected_entity_kind == 'client_po_line',
    ))


def test_client_po_import_is_row_validated_and_atomic(db):
    actor, project = _setup(db)
    rows = [
        ['CPO-IMPORT', '2027-01-01', 'Fabricator T', project.project_ref, 'DIE-1', 'FX-1', '2', '1000', 'pcs', '50', '18'],
        ['CPO-IMPORT', '2027-01-01', 'Fabricator T', project.project_ref, 'NOT-A-CODE', '', '1', '', 'pcs', '0', '0'],
    ]
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(['po_no', 'date', 'fabricator', 'project_ref', 'item_code', 'finish_code',
                     'qty', 'length_mm', 'unit', 'rate_inr', 'gst_pct'])
    writer.writerows(rows)
    invalid = order_service.import_client_pos(db, 'client_pos.csv', stream.getvalue().encode(),
                                              actor, dry_run=False)
    assert invalid['created'] == 0
    assert invalid['errors'][0]['row'] == 3
    assert db.scalar(select(ClientPO).where(ClientPO.po_no == 'CPO-IMPORT')) is None

    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(['po_no', 'date', 'fabricator', 'project_ref', 'item_code', 'finish_code',
                     'qty', 'length_mm', 'unit', 'rate_inr', 'gst_pct'])
    writer.writerows(rows[:1] * 2)
    imported = order_service.import_client_pos(db, 'client_pos.csv', stream.getvalue().encode(),
                                               actor, dry_run=True)
    assert imported['created'] == 0 and imported['rows_seen'] == 2
    imported = order_service.import_client_pos(db, 'client_pos.csv', stream.getvalue().encode(),
                                               actor, dry_run=False)
    assert imported['created'] == 1
    po = db.scalar(select(ClientPO).where(ClientPO.po_no == 'CPO-IMPORT'))
    lines = db.scalars(select(ClientPOLine).where(ClientPOLine.client_po_id == po.client_po_id)
                       .order_by(ClientPOLine.line_no)).all()
    assert [line.line_no for line in lines] == [1, 2]
    assert all(line.gst_pct == Decimal('18') for line in lines)


def test_auto_allocate_preview_consolidates_and_only_issued_counts(db):
    actor, project = _setup(db)
    po = order_service.create_client_po(db, ClientPOIn(
        po_no='CPO-CONSOLIDATE',
        project_id=project.project_id,
        lines=[
            ClientPOLineIn(line_no=1, item_code='DIE-1', finish_code='FX-1',
                           qty=Decimal('3'), length_mm=Decimal('1000'), unit='pcs'),
            ClientPOLineIn(line_no=2, item_code='DIE-1', finish_code='FX-1',
                           qty=Decimal('7'), length_mm=Decimal('1000'), unit='pcs'),
        ],
    ), actor)
    master_service.create_vendor_rate(db, VendorRateIn(
        vendor_code='V-EXT', item_code='DIE-1', finish_code='FX-1',
        rate_inr=Decimal('20'), unit='pcs', valid_from=date.today(),
    ), actor)
    client_po_id = uuid.UUID(po['client_po_id'])
    preview = order_service.auto_allocate(db, client_po_id, actor)
    assert preview['applied'] is False
    assert len(preview['groups']) == 1
    assert preview['groups'][0]['qty'] == Decimal('10')
    applied = order_service.auto_allocate(db, client_po_id, actor, apply=True)
    assert len(applied['vendor_pos']) == 1
    assert applied['vendor_pos'][0]['status'] == 'draft'
    report = order_service.unallocated_quantities(db, client_po_id)
    assert sum(row['unallocated_qty'] for row in report) == Decimal('10')
    vendor_po_id = uuid.UUID(applied['vendor_pos'][0]['vendor_po_id'])
    _issue(db, actor, vendor_po_id)
    report = order_service.unallocated_quantities(db, client_po_id)
    assert sum(row['unallocated_qty'] for row in report) == 0


def test_role_permissions_separate_sales_and_purchase(client, db):
    roles = ensure_roles(db)
    admin = ensure_admin_user(db, roles)
    actor = admin.user_id
    _, project = _setup(db)
    make_user(db, 'sales-order@example.com', 'sales_estimator')
    make_user(db, 'purchase-order@example.com', 'purchase')
    sales_headers = auth_headers_for(client, 'sales-order@example.com', 'password123')
    purchase_headers = auth_headers_for(client, 'purchase-order@example.com', 'password123')
    client_payload = {
        'po_no': 'CPO-PERM',
        'project_id': str(project.project_id),
        'lines': [{'item_code': 'DIE-1', 'finish_code': 'FX-1',
                   'qty': 1, 'length_mm': 1000, 'unit': 'pcs'}],
    }
    vendor_payload = {
        'vendor_code': 'V-EXT',
        'project_id': str(project.project_id),
        'lines': [{'item_code': 'DIE-1', 'qty': 1,
                   'length_mm': 1000, 'unit': 'pcs', 'rate': 10}],
    }
    assert client.post('/api/v1/client-pos', json=client_payload,
                       headers=purchase_headers).status_code == 403
    assert client.post('/api/v1/vendor-pos', json=vendor_payload,
                       headers=sales_headers).status_code == 403
    assert client.post('/api/v1/client-pos', json=client_payload,
                       headers=sales_headers).status_code == 200
    assert actor


def test_fake_data_end_to_end_import_bom_allocate_partial_revision_trace(db):
    from app.services.seed_service import load_demo_master_data

    roles = ensure_roles(db)
    actor = ensure_admin_user(db, roles).user_id
    load_demo_master_data(db, FAKE_DEMO, actor)
    project = db.scalar(select(Project).where(Project.project_ref == 'FK-PROJ-01'))
    profile = db.scalar(select(Profile).where(Profile.die_no == 'FK-DIE-001'))
    assert project is not None and profile is not None
    finish_code = 'FK-PC-7035'
    from app.models.master import Fabricator
    fabricator = db.get(Fabricator, project.fabricator_id) if project.fabricator_id else None
    assert fabricator is not None
    rows = io.StringIO()
    writer = csv.writer(rows)
    writer.writerow(['po_no', 'date', 'fabricator', 'project_ref', 'item_code', 'finish_code',
                     'qty', 'length_mm', 'unit', 'rate_inr', 'gst_pct'])
    writer.writerow(['FK-E2E-PO-01', '2027-01-01', fabricator.name, project.project_ref,
                     profile.die_no, finish_code, '10', '1000', 'pcs', '100', '18'])
    imported = order_service.import_client_pos(db, 'client_pos.csv', rows.getvalue().encode(), actor, dry_run=False)
    assert imported['created'] == 1
    client_po_id = uuid.UUID(imported['items'][0]['client_po_id'])
    bom = order_service.bom_for_client_po(db, client_po_id, actor)
    assert bom[0]['weight_kg'] == profile.weight_kg_per_m * Decimal('10')

    material_po = order_service.create_vendor_po(db, VendorPOIn(
        vendor_code='FK-V-EXT-1',
        project_id=project.project_id,
        lines=[VendorPOLineIn(item_code=profile.die_no, finish_code=None,
                              qty=Decimal('10'), length_mm=Decimal('1000'),
                              unit='pcs', rate=Decimal('90'))],
    ), actor)
    material_line_id = uuid.UUID(material_po['lines'][0]['vendor_po_line_id'])
    client_line_id = uuid.UUID(order_service.client_po_detail(db, client_po_id)['lines'][0]['client_po_line_id'])
    _allocate(db, actor, material_line_id, client_line_id)
    service_vendor = db.scalar(select(Vendor).where(Vendor.category == 'powder_coating'))
    assert service_vendor is not None
    # The service catalog line is test-only FAKE data; it keeps the coating chain explicit.
    db.add(ServiceItem(service_code='FK-SVC-COAT-E2E', name='FAKE coating service',
                       category='powder_coating', unit='pcs'))
    db.commit()
    service_po = order_service.create_vendor_po(db, VendorPOIn(
        vendor_code=service_vendor.vendor_code,
        project_id=project.project_id,
        lines=[VendorPOLineIn(
            line_type='service', item_kind='service', item_code='FK-SVC-COAT-E2E',
            finish_code=finish_code, qty=Decimal('10'), unit='pcs',
            rate=Decimal('10'), parent_line_id=material_line_id,
        )],
    ), actor)

    _issue(db, actor, uuid.UUID(material_po['vendor_po_id']))
    _issue(db, actor, uuid.UUID(service_po['vendor_po_id']))
    order_service.create_delivery(db, DeliveryIn(
        delivery_ref='FK-E2E-LR-01',
        vendor_po_id=uuid.UUID(material_po['vendor_po_id']),
        delivery_date=date.today(),
        lines=[DeliveryLineIn(vendor_po_line_id=material_line_id, delivered_qty=Decimal('5'))],
    ), actor)
    revision = order_service.create_client_revision(db, client_po_id, RevisionIn(
        reason='FAKE demo revision for end-to-end verification',
        lines=[ClientPOLineIn(
            line_no=1, item_code=profile.die_no, finish_code=finish_code,
            qty=Decimal('12'), length_mm=Decimal('1000'), unit='pcs',
        )],
    ), actor)
    order_service.decide_revision(db, uuid.UUID(revision['po_revision_id']), True, actor)
    trace = order_service.trace_client_po(db, client_po_id)
    assert trace['lines'][0]['allocated_qty'] == Decimal('10')
    assert trace['lines'][0]['delivered_qty'] == Decimal('5')
    assert trace['lines'][0]['vendor_lines'][0]['coating_lines']
    assert trace['fulfilment_pct'] > 0
    assert db.scalar(select(ImpactAlert).where(
        ImpactAlert.trigger_entity_id == uuid.UUID(revision['po_revision_id'])
    ))
