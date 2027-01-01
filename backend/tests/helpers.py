"""Test helpers: seed roles/admin and obtain auth headers."""

from sqlalchemy import select

from app.core.security import hash_password
from app.models.platform import Role, User
from app.services.seed_service import ensure_admin_user, ensure_roles


def seed_roles_and_admin(db):
    """Seed roles + admin user in the test DB. Returns (roles, admin_user)."""
    roles = ensure_roles(db)
    admin = ensure_admin_user(db, roles)
    return roles, admin


def make_user(db, email: str, role_code: str, password: str = 'password123'):
    role = db.scalar(select(Role).where(Role.code == role_code))
    if role is None:
        role = ensure_roles(db)[role_code]
    user = User(email=email, name=email.split('@')[0], password_hash=hash_password(password),
                is_active=True)
    user.roles.append(role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def auth_headers_for(client, email: str, password: str):
    """Log in and return {Authorization: Bearer <token>} headers."""
    resp = client.post('/api/v1/auth/login-json', json={'email': email, 'password': password})
    assert resp.status_code == 200, resp.text
    token = resp.json()['access_token']
    return {'Authorization': f'Bearer {token}'}
