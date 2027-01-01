"""API tests for authentication and role-based permission checks."""

from app.models.platform import Role, User
from app.services.seed_service import ensure_admin_user, ensure_roles
from tests.helpers import auth_headers_for


def test_login_success(client, db):
    roles = ensure_roles(db)
    admin = ensure_admin_user(db, roles)
    resp = client.post('/api/v1/auth/login-json', json={'email': admin.email, 'password': 'admin123'})
    assert resp.status_code == 200
    data = resp.json()
    assert data['access_token']
    assert data['token_type'] == 'bearer'


def test_login_wrong_password(client, db):
    roles = ensure_roles(db)
    ensure_admin_user(db, roles)
    resp = client.post('/api/v1/auth/login-json', json={'email': 'admin@example.com', 'password': 'wrong'})
    assert resp.status_code == 401


def test_login_unknown_user(client, db):
    resp = client.post('/api/v1/auth/login-json', json={'email': 'none@example.com', 'password': 'x'})
    assert resp.status_code == 401


def test_me_returns_roles(client, db):
    roles = ensure_roles(db)
    admin = ensure_admin_user(db, roles)
    headers = {'Authorization': 'Bearer ' + client.post(
        '/api/v1/auth/login-json', json={'email': admin.email, 'password': 'admin123'}
    ).json()['access_token']}
    resp = client.get('/api/v1/auth/me', headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data['email'] == admin.email
    assert 'admin' in data['roles']


def test_me_requires_auth(client):
    resp = client.get('/api/v1/auth/me')
    assert resp.status_code == 401


def test_admin_can_create_system(client, db):
    ensure_roles(db)
    ensure_admin_user(db)
    headers = auth_headers_for(client, 'admin@example.com', 'admin123')
    resp = client.post('/api/v1/systems', json={
        'system_code': 'SYS-1', 'name': 'System One', 'notes': 'n'
    }, headers=headers)
    assert resp.status_code == 201 or resp.status_code == 200, resp.text
    assert resp.json()['system_code'] == 'SYS-1'


def test_viewer_cannot_create_system(client, db):
    roles = ensure_roles(db)
    ensure_admin_user(db, roles)
    from app.core.security import hash_password
    viewer = User(email='viewer@example.com', name='Viewer', password_hash=hash_password('pw'), is_active=True)
    viewer.roles.append(roles['viewer'])
    db.add(viewer)
    db.commit()
    headers = auth_headers_for(client, 'viewer@example.com', 'pw')
    resp = client.post('/api/v1/systems', json={
        'system_code': 'SYS-2', 'name': 'System Two'
    }, headers=headers)
    assert resp.status_code == 403, resp.text


def test_unauthenticated_cannot_read_systems(client):
    resp = client.get('/api/v1/systems')
    assert resp.status_code == 401


def test_duplicate_system_code_rejected(client, db):
    ensure_roles(db)
    ensure_admin_user(db)
    headers = auth_headers_for(client, 'admin@example.com', 'admin123')
    client.post('/api/v1/systems', json={'system_code': 'DUP', 'name': 'One'}, headers=headers)
    resp = client.post('/api/v1/systems', json={'system_code': 'DUP', 'name': 'Two'}, headers=headers)
    assert resp.status_code == 409, resp.text
