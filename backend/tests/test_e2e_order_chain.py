"""End-to-end test: client PO -> BOM -> vendor POs -> allocate -> deliver ->
revise -> verify alerts and trace.

Uses the FastAPI TestClient against SQLite/PostgreSQL.
"""

from fastapi.testclient import TestClient

from app.main import app
from app.services.seed_service import ensure_admin_user, ensure_roles


def _login(client: TestClient, email: str, password: str = 'admin123') -> str:
    r = client.post('/api/v1/auth/login-json', json={'email': email, 'password': password})
    assert r.status_code == 200, r.text
    return r.json()['access_token']


def _seed_basic_data(client: TestClient, token: str, db):
    """Create system, finish, vendor, fabricator, project via API."""
    headers = {'Authorization': f'Bearer {token}'}

    # System
    r = client.post('/api/v1/systems', json={'system_code': 'SYS-1', 'name': 'System One'},
                    headers=headers)
    assert r.status_code in (200, 201), r.text

    # Finish
    r = client.post('/api/v1/finishes', json={
        'finish_code': 'FK-PC-7035', 'type': 'powder', 'ral_or_spec': 'RAL 7035'
    }, headers=headers)
    assert r.status_code in (200, 201), r.text

    # Profile
    r = client.post('/api/v1/profiles', json={
        'die_no': 'FK-DIE-001',
        'description': 'Test profile',
        'system_code': 'SYS-1',
        'weight_kg_per_m': 2.5,
        'std_length_mm': 6000,
        'allowed_finish_codes': ['FK-PC-7035'],
    }, headers=headers)
    assert r.status_code in (200, 201), r.text

    # Vendor
    r = client.post('/api/v1/vendors', json={
        'vendor_code': 'FK-V-EXT-1', 'name': 'Vendor One', 'category': 'extrusion',
        'city': 'Pune'
    }, headers=headers)
    assert r.status_code in (200, 201), r.text

    # Fabricator
    r = client.post('/api/v1/fabricators', json={'name': 'Fab One'}, headers=headers)
    assert r.status_code in (200, 201), r.text

    # Project (auto-numbered FO-YY-NNN)
    r = client.post('/api/v1/projects', json={
        'fabricator_name': 'Fab One', 'name': 'Test Project', 'status': 'active'
    }, headers=headers)
    assert r.status_code in (200, 201), r.text
    return r.json()


def test_e2e_order_chain(client, db):
    # Seed admin user first
    ensure_roles(db)
    ensure_admin_user(db)

    token = _login(client, 'admin@example.com')
    headers = {'Authorization': f'Bearer {token}'}
    project = _seed_basic_data(client, token, db)
    project_id = project['project_id']

    # 1. Create client PO with lines
    r = client.post('/api/v1/client-pos', json={
        'po_no': 'CPO-E2E-001',
        'po_date': '2026-02-01',
        'fabricator_name': 'Fab One',
        'project_ref': project['project_ref'],
        'status': 'draft',
        'lines': [
            {
                'line_no': 1,
                'item_code': 'FK-DIE-001',
                'finish_code': 'FK-PC-7035',
                'qty': 100,
                'length_mm': 6000,
                'rate_inr': 500,
                'gst_pct': 18,
            }
        ],
    }, headers=headers)
    assert r.status_code in (200, 201), r.text
    client_po = r.json()
    client_po_id = client_po['client_po_id']
    client_line_id = client_po['lines'][0]['client_po_line_id']

    # 2. Confirm client PO
    r = client.patch(f'/api/v1/client-pos/{client_po_id}/status', json={
        'status': 'confirmed', 'reason': 'Ready for production'
    }, headers=headers)
    assert r.status_code == 200, r.text

    # 3. Generate BOM from client PO line
    r = client.post(f'/api/v1/client-pos/{client_po_id}/bom', params={'wastage_pct': 0},
                    headers=headers)
    assert r.status_code in (200, 201), r.text
    bom = r.json()
    assert bom['item_code'] == 'FK-DIE-001'

    # 4. Create vendor PO
    r = client.post('/api/v1/vendor-pos', json={
        'vendor_code': 'FK-V-EXT-1',
        'po_date': '2026-02-02',
        'project_ref': project['project_ref'],
        'status': 'draft',
        'lines': [
            {
                'line_no': 1,
                'item_code': 'FK-DIE-001',
                'line_type': 'material',
                'finish_code': 'FK-PC-7035',
                'qty': 100,
                'length_mm': 6000,
                'rate_inr': 300,
                'gst_pct': 18,
            }
        ],
    }, headers=headers)
    assert r.status_code in (200, 201), r.text
    vendor_po = r.json()
    vendor_po_id = vendor_po['vendor_po_id']
    vendor_line_id = vendor_po['lines'][0]['vendor_po_line_id']

    # 5. Issue vendor PO
    r = client.patch(f'/api/v1/vendor-pos/{vendor_po_id}/status', json={
        'status': 'pending_approval', 'reason': 'Ready for approval'
    }, headers=headers)
    assert r.status_code == 200, r.text
    r = client.patch(f'/api/v1/vendor-pos/{vendor_po_id}/status', json={
        'status': 'issued', 'reason': 'Approved'
    }, headers=headers)
    assert r.status_code == 200, r.text

    # 6. Allocate client line to vendor line
    r = client.post('/api/v1/allocations', json={
        'vendor_po_line_id': vendor_line_id,
        'client_po_line_id': client_line_id,
        'allocated_qty': 100,
        'note': 'Full allocation'
    }, headers=headers)
    assert r.status_code in (200, 201), r.text

    # 7. Create delivery
    r = client.post('/api/v1/deliveries', json={
        'delivery_ref': 'DEL-E2E-001',
        'vendor_po_id': vendor_po_id,
        'delivery_date': '2026-02-15',
        'status': 'partial',
        'challan_ref': 'CH-001',
        'lr_vehicle_no': 'KA-01-1234',
        'lines': [
            {'vendor_po_line_id': vendor_line_id, 'delivered_qty': 40,
             'delivered_length_mm': 2400}
        ],
    }, headers=headers)
    assert r.status_code in (200, 201), r.text
    delivery = r.json()
    assert delivery['vendor_po_id'] == vendor_po_id
    assert delivery['delivery_date'] == '2026-02-15'

    # 8. Forward trace: client line -> vendor line -> delivery
    r = client.get(f'/api/v1/trace/client-po-line/{client_line_id}', headers=headers)
    assert r.status_code == 200, r.text
    trace = r.json()
    assert trace['line_no'] == 1
    assert len(trace['vendor_lines']) == 1
    assert trace['vendor_lines'][0]['qty_allocated'] == 100

    # 9. Reverse trace: vendor line -> client line
    r = client.get(f'/api/v1/trace/vendor-po-line/{vendor_line_id}', headers=headers)
    assert r.status_code == 200, r.text
    rtrace = r.json()
    assert len(rtrace['client_lines']) == 1

    # 10. Create client PO revision (change qty)
    r = client.post(f'/api/v1/client-pos/{client_po_id}/revisions', json={
        'po_kind': 'client',
        'po_id': client_po_id,
        'reason': 'Qty increase',
        'changed_lines': [
            {'line_no': 1, 'field': 'qty', 'old_value': 100, 'new_value': 150}
        ],
    }, headers=headers)
    assert r.status_code in (200, 201), r.text
    revision = r.json()
    revision_id = revision['po_revision_id']

    # 11. Approve revision as admin
    r = client.post(f'/api/v1/po-revisions/{revision_id}/approve', headers=headers)
    assert r.status_code == 200, r.text

    # 12. Verify trace still works after revision
    r = client.get(f'/api/v1/trace/client-po-line/{client_line_id}', headers=headers)
    assert r.status_code == 200, r.text
