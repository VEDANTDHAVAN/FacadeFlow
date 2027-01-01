"""Seed helpers used by the seed script and the test suite.

Bootstraps roles + admin user and loads ``data/examples_FAKE/demo`` through the
normal import path (``app.services.master_import``). All data is FAKE demo data
(codes start with ``FK-``); never load real business data here.
"""

from __future__ import annotations

import csv
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Iterable

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / 'backend' / 'scripts') not in sys.path:
    sys.path.insert(0, str(ROOT / 'backend' / 'scripts'))
from validate_inputs import SCHEMA  # noqa: E402

from app.core.config import settings
from app.core.security import hash_password
from app.models.master import (
    Fabricator, Finish, Gasket, Profile, Project, ServiceItem, System,
    ThermalBreak, Vendor, VendorRate,
)
from app.models.orders import ClientPO, ClientPOLine, VendorPO, VendorPOLine
from app.models.platform import Role, User
from app.services.master_import import MASTER_TABLES, import_table

ROLE_CODES = ['admin', 'sales_estimator', 'purchase', 'viewer']
ROLE_NAMES = {
    'admin': 'Administrator',
    'sales_estimator': 'Sales / Estimator',
    'purchase': 'Purchase',
    'viewer': 'Viewer',
}

# Order matters: referenced parents must exist before children.
IMPORT_ORDER = [
    'finishes', 'vendors', 'profiles', 'gaskets', 'thermal_breaks',
    'vendor_rates', 'fabricators', 'projects',
]


def read_table(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open('r', encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def ensure_roles(db: Session) -> dict[str, Role]:
    """Create the four platform roles if missing. Returns code -> role."""
    roles: dict[str, Role] = {}
    for code in ROLE_CODES:
        role = db.scalar(select(Role).where(Role.code == code))
        if role is None:
            role = Role(code=code, name=ROLE_NAMES[code])
            db.add(role)
            db.flush()
        roles[code] = role
    db.commit()
    return roles


def ensure_admin_user(db: Session, roles: dict[str, Role] | None = None) -> User:
    """Create the bootstrap admin user if missing."""
    email = getattr(settings, 'admin_email', 'admin@example.com') or 'admin@example.com'
    password = getattr(settings, 'admin_password', 'admin123') or 'admin123'
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            email=email,
            name='Admin',
            password_hash=hash_password(password),
            is_active=True,
        )
        db.add(user)
        db.flush()
    if roles is None:
        roles = ensure_roles(db)
    admin_role = roles.get('admin') or db.scalar(select(Role).where(Role.code == 'admin'))
    if admin_role and admin_role not in user.roles:
        user.roles.append(admin_role)
    db.commit()
    db.refresh(user)
    return user


def _derive_systems(db: Session, directory: Path) -> None:
    """Create System rows from the distinct system_name values referenced by the
    demo catalogue (there is no separate systems.csv in the demo bundle)."""
    names = set()
    for fname in ('profiles.csv', 'gaskets.csv', 'thermal_breaks.csv'):
        for row in read_table(directory / fname):
            name = (row.get('system_name') or row.get('system_code') or '').strip()
            if name:
                names.add(name)
    existing = {r.system_code for r in db.scalars(select(System)).all()}
    for name in sorted(names):
        if name not in existing:
            db.add(System(system_code=name, name=name))
    db.commit()


def _resolve_item_kind(db: Session, item_code: str):
    """Resolve a demo item_code to (item_kind, item_ref_id)."""
    profile = db.scalar(select(Profile).where(Profile.die_no == item_code))
    if profile:
        return 'profile', profile.profile_id
    gasket = db.scalar(select(Gasket).where(Gasket.item_code == item_code))
    if gasket:
        return 'gasket', gasket.gasket_id
    thermal = db.scalar(select(ThermalBreak).where(ThermalBreak.item_code == item_code))
    if thermal:
        return 'thermal_break', thermal.thermal_break_id
    service = db.scalar(select(ServiceItem).where(ServiceItem.service_code == item_code))
    if service:
        return 'service', service.service_item_id
    return None, None


def _resolve_finish(db: Session, finish_code: str):
    if not finish_code:
        return None
    return db.scalar(select(Finish).where(Finish.finish_code == finish_code))


def _uom_for(item_kind: str | None) -> str:
    return {'profile': 'mm', 'thermal_break': 'mm', 'gasket': 'm', 'service': 'pcs'}.get(item_kind, 'pcs')


def load_client_pos(db: Session, directory: Path) -> int:
    """Load client PO header + lines from client_pos.csv via the ORM."""
    rows = read_table(directory / 'client_pos.csv')
    if not rows:
        return 0
    created = 0
    by_po: dict[str, list[dict]] = {}
    for row in rows:
        by_po.setdefault(row['po_no'], []).append(row)
    for po_no, lines in by_po.items():
        existing = db.scalar(select(ClientPO).where(ClientPO.po_no == po_no))
        if existing:
            continue
        first = lines[0]
        fab = db.scalar(select(Fabricator).where(Fabricator.name == first['fabricator'].strip()))
        proj = db.scalar(select(Project).where(Project.project_ref == first['project_ref'].strip()))
        po = ClientPO(
            po_no=po_no,
            po_date=_parse_date(first.get('date')),
            fabricator_id=fab.fabricator_id if fab else None,
            project_id=proj.project_id if proj else None,
            status='active',
            current_revision_no=0,
        )
        db.add(po)
        db.flush()
        for idx, row in enumerate(lines, start=1):
            item_kind, item_ref_id = _resolve_item_kind(db, row['item_code'].strip())
            finish = _resolve_finish(db, (row.get('finish_code') or '').strip())
            db.add(ClientPOLine(
                client_po_id=po.client_po_id,
                line_no=idx,
                item_kind=item_kind or 'profile',
                item_code=row['item_code'].strip(),
                item_ref_id=item_ref_id,
                finish_id=finish.finish_id if finish else None,
                qty=Decimal(row['qty']),
                length_mm=_parse_decimal(row.get('length_mm')),
                uom=_uom_for(item_kind),
                rate_inr=_parse_decimal(row.get('rate_inr')),
                gst_pct=_parse_decimal(row.get('gst_pct')) or Decimal('18'),
                status='active',
            ))
            created += 1
    db.commit()
    return created


def load_vendor_pos(db: Session, directory: Path) -> int:
    """Load vendor PO header + lines from vendor_pos.csv via the ORM."""
    rows = read_table(directory / 'vendor_pos.csv')
    if not rows:
        return 0
    created = 0
    by_po: dict[str, list[dict]] = {}
    for row in rows:
        by_po.setdefault(row['po_no'], []).append(row)
    for po_no, lines in by_po.items():
        existing = db.scalar(select(VendorPO).where(VendorPO.po_no == po_no))
        if existing:
            continue
        first = lines[0]
        vendor = db.scalar(select(Vendor).where(Vendor.vendor_code == first['vendor'].strip()))
        proj = db.scalar(select(Project).where(Project.project_ref == first['project_ref'].strip()))
        po = VendorPO(
            po_no=po_no,
            po_date=_parse_date(first.get('date')),
            vendor_id=vendor.vendor_id if vendor else None,
            project_id=proj.project_id if proj else None,
            status='draft',
            current_revision_no=0,
        )
        db.add(po)
        db.flush()
        for idx, row in enumerate(lines, start=1):
            item_kind, item_ref_id = _resolve_item_kind(db, row['item_code'].strip())
            finish = _resolve_finish(db, (row.get('finish_code') or '').strip())
            service_item_id = item_ref_id if item_kind == 'service' else None
            db.add(VendorPOLine(
                vendor_po_id=po.vendor_po_id,
                line_no=idx,
                item_kind=item_kind or 'profile',
                item_code=row['item_code'].strip(),
                item_ref_id=item_ref_id,
                service_item_id=service_item_id,
                finish_id=finish.finish_id if finish else None,
                qty=Decimal(row['qty']),
                length_mm=_parse_decimal(row.get('length_mm')),
                uom=_uom_for(item_kind),
                rate_inr=_parse_decimal(row.get('rate_inr')),
                gst_pct=_parse_decimal(row.get('gst_pct')) or Decimal('18'),
                status='open',
            ))
            created += 1
    db.commit()
    return created


def load_demo_master_data(db: Session, directory: Path, actor_id) -> dict[str, int]:
    """Load the demo master data through the normal import path, then seed the
    order-chain reference data (fabricators, projects, client/vendor POs)."""
    directory = Path(directory)
    counts: dict[str, int] = {}

    _derive_systems(db, directory)

    for table in IMPORT_ORDER:
        if table not in MASTER_TABLES:
            continue
        rows = read_table(directory / f'{table}.csv')
        if not rows:
            continue
        report = import_table(db, table, rows, dry_run=False, actor_id=actor_id)
        counts[table] = {'created': report.created, 'updated': report.updated, 'errors': len(report.errors)}
        if report.errors:
            raise RuntimeError(f'Demo import failed for {table}: {report.errors}')

    # fabricators and projects have no demo CSV; derive from client/vendor POs.
    _derive_fabricators_projects(db, directory)
    counts['client_pos'] = {'lines': load_client_pos(db, directory)}
    counts['vendor_pos'] = {'lines': load_vendor_pos(db, directory)}
    return counts


def _derive_fabricators_projects(db: Session, directory: Path) -> None:
    fab_names = set()
    proj_refs = set()
    project_fabricators: dict[str, str] = {}
    for fname in ('client_pos.csv', 'vendor_pos.csv'):
        for row in read_table(directory / fname):
            fabricator_name = (row.get('fabricator') or '').strip()
            project_ref = (row.get('project_ref') or '').strip()
            if fabricator_name:
                fab_names.add(fabricator_name)
                if project_ref:
                    project_fabricators.setdefault(project_ref, fabricator_name)
            if project_ref:
                proj_refs.add(project_ref)
    fabricators = {r.name: r for r in db.scalars(select(Fabricator)).all()}
    for name in sorted(fab_names):
        if name not in fabricators:
            fabricator = Fabricator(name=name)
            db.add(fabricator)
            db.flush()
            fabricators[name] = fabricator
    projects = {r.project_ref: r for r in db.scalars(select(Project)).all()}
    for ref in sorted(proj_refs):
        project = projects.get(ref)
        if project is None:
            project = Project(project_ref=ref, name=ref, status='active')
            db.add(project)
            projects[ref] = project
        fabricator_name = project_fabricators.get(ref)
        if fabricator_name and project.fabricator_id is None:
            project.fabricator = fabricators[fabricator_name]
    db.commit()


def _parse_date(value):
    if not value:
        return None
    return datetime.strptime(str(value).strip(), '%Y-%m-%d').date()


def _parse_decimal(value):
    if value is None or str(value).strip() == '':
        return None
    return Decimal(str(value).strip())


def seed(directory: str | Path = None) -> dict:
    """Full seed: roles, admin user, object-storage bucket, demo data."""
    directory = Path(directory or ROOT / 'data' / 'examples_FAKE' / 'demo')
    from app.models.base import Base

    # Honor FF_DATABASE_URL (e.g. sqlite:///./ff.db) so the seed can run without
    # Postgres; otherwise fall back to the configured DATABASE_URL (Postgres).
    db_url = __import__('os').environ.get('FF_DATABASE_URL')
    if db_url:
        eng = create_engine(db_url, pool_pre_ping=True)
        local_session = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    else:
        from app.core.db import SessionLocal, engine
        eng = engine
        local_session = SessionLocal

    # Ensure schema exists (idempotent).
    Base.metadata.create_all(bind=eng)

    db = local_session()
    try:
        roles = ensure_roles(db)
        admin = ensure_admin_user(db, roles)
        counts = load_demo_master_data(db, directory, admin.user_id)
        admin_email = admin.email
        role_codes = [r.code for r in roles.values()]
    finally:
        db.close()

    _create_bucket()
    return {'admin_email': admin_email, 'roles': role_codes, 'counts': counts}


def _create_bucket() -> None:
    """Auto-create the object-storage bucket (MinIO/S3) if missing.

    Non-fatal: object storage is only needed by the parser (Stage 3); if MinIO
    isn't running we warn and continue so the DB seed still completes.
    """
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError

    s3 = boto3.client(
        's3',
        endpoint_url=settings.s3_endpoint,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
    )
    try:
        s3.head_bucket(Bucket=settings.s3_bucket)
    except (BotoCoreError, ClientError, NoCredentialsError):
        try:
            s3.create_bucket(Bucket=settings.s3_bucket)
        except (BotoCoreError, ClientError, NoCredentialsError) as exc:
            print(f'  warning: could not create object-storage bucket: {exc}')
