"""Alembic migration smoke test: upgrade head creates the full schema on SQLite."""

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
import os
from pathlib import Path

from app.models.base import Base

EXPECTED_TABLES = {
    'roles', 'users', 'user_roles', 'audit_log',
    'systems', 'finishes', 'service_items', 'vendors', 'profiles',
    'profile_allowed_finishes', 'gaskets', 'thermal_breaks', 'vendor_rates',
    'fabricators', 'projects',
    'client_pos', 'client_po_lines', 'vendor_pos', 'vendor_po_lines',
    'bom_lines', 'po_line_allocations', 'po_revisions',
    'deliveries', 'delivery_lines',
    'mto_uploads', 'mto_parse_runs', 'mto_extracted_lines',
    'documents', 'document_revisions', 'approvals', 'impact_alerts',
}

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _alembic_cfg(sqlite_url: str) -> Config:
    os.environ['FF_DATABASE_URL'] = sqlite_url
    cfg = Config(str(BACKEND_DIR / 'alembic.ini'))
    cfg.set_main_option('script_location', str(BACKEND_DIR / 'alembic'))
    cfg.set_main_option('sqlalchemy.url', sqlite_url)
    return cfg


def test_alembic_upgrade_head_creates_all_tables(tmp_path):
    db_file = tmp_path / 'facadeflow.db'
    url = f'sqlite:///{db_file}'
    cfg = _alembic_cfg(url)
    command.upgrade(cfg, 'head')

    engine = create_engine(url)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    missing = EXPECTED_TABLES - tables
    assert not missing, f'missing tables: {sorted(missing)}'
