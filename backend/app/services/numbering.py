"""Concurrency-safe document/PO numbering service.

Generates per-series, per-year sequential numbers using
``pg_advisory_xact_lock`` on PostgreSQL so parallel requests never produce
duplicates or gaps caused by races. Falls back to a simple MAX()+1 scan on
SQLite (optional fast test mode).
"""

from __future__ import annotations

import re
from datetime import date
from typing import Optional

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.master import Project
from app.models.orders import ClientPO, VendorPO


class NumberingError(Exception):
    pass


def _year_today() -> str:
    return date.today().strftime('%y')


def _parse_counter(value: str, prefix: str) -> Optional[int]:
    """Extract the trailing integer counter from e.g. 'FO-27-001' -> 1."""
    m = re.search(rf'{re.escape(prefix)}-(\d+)$', value)
    if not m:
        return None
    return int(m.group(1))


class NumberingService:
    """Generates sequential numbers per series and year."""

    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------------ #
    # Project refs: FO-YY-NNN
    # ------------------------------------------------------------------ #
    def next_project_ref(self, series: str = 'FO', year: Optional[str] = None) -> str:
        year = year or _year_today()
        prefix = f'{series}-{year}'
        lock_key = abs(hash((series, year, 'project'))) % (2**63)
        return self._next_number(
            lock_key=lock_key,
            table=Project.__table__,
            column='project_ref',
            prefix=prefix,
            fmt='{prefix}-{counter:03d}',
            query=(
                "SELECT MAX(CAST(substring(project_ref FROM '\\d+$') AS INTEGER)) "
                "FROM projects WHERE project_ref LIKE :pat"
            ),
            params={'pat': f'{prefix}-%'},
        )

    # ------------------------------------------------------------------ #
    # Vendor PO numbers: VPO-YY-NNNN
    # ------------------------------------------------------------------ #
    def next_vendor_po_no(self, year: Optional[str] = None) -> str:
        year = year or _year_today()
        prefix = f'VPO-{year}'
        lock_key = abs(hash(('VPO', year, 'vendor_po'))) % (2**63)
        return self._next_number(
            lock_key=lock_key,
            table=VendorPO.__table__,
            column='po_no',
            prefix=prefix,
            fmt='{prefix}-{counter:04d}',
            query=(
                "SELECT MAX(CAST(substring(po_no FROM '\\d+$') AS INTEGER)) "
                "FROM vendor_pos WHERE po_no LIKE :pat"
            ),
            params={'pat': f'{prefix}-%'},
        )

    # ------------------------------------------------------------------ #
    # Internal client PO ids: CPI-YY-NNNN  (internal id; client keeps own PO no)
    # ------------------------------------------------------------------ #
    def next_client_po_internal_id(self, year: Optional[str] = None) -> str:
        year = year or _year_today()
        prefix = f'CPI-{year}'
        lock_key = abs(hash(('CPI', year, 'client_po'))) % (2**63)
        return self._next_number(
            lock_key=lock_key,
            table=ClientPO.__table__,
            column='internal_ref',
            prefix=prefix,
            fmt='{prefix}-{counter:04d}',
            query=(
                "SELECT MAX(CAST(substring(internal_ref FROM '\\d+$') AS INTEGER)) "
                "FROM client_pos WHERE internal_ref LIKE :pat"
            ),
            params={'pat': f'{prefix}-%'},
        )

    # ------------------------------------------------------------------ #
    # Core: advisory lock + MAX counter
    # ------------------------------------------------------------------ #
    def _next_number(
        self,
        lock_key: int,
        table,
        column: str,
        prefix: str,
        fmt: str,
        query: str,
        params: dict,
    ) -> str:
        is_pg = self.db.get_bind().dialect.name == 'postgresql'

        if is_pg:
            # pg_advisory_xact_lock is released automatically at transaction end.
            self.db.execute(text("SELECT pg_advisory_xact_lock(:k)"), {'k': lock_key})
            row = self.db.execute(text(query), params).scalar()
        else:
            # SQLite fallback: MAX()+1 over existing numbers with this prefix.
            # Use a Python-side filter since SQLite lacks regex substring.
            col = getattr(table.c, column)
            rows = self.db.execute(select(col).where(col.like(f'{prefix}-%'))).scalars().all()
            existing_nums = []
            for val in rows:
                num = _parse_counter(val, prefix)
                if num is not None:
                    existing_nums.append(num)
            row = max(existing_nums) if existing_nums else None

        counter = (row or 0) + 1

        # Sanity: never hand out a number that already exists (defensive).
        candidate = fmt.format(prefix=prefix, counter=counter)
        existing = self.db.execute(
            select(table).where(getattr(table.c, column) == candidate)
        ).first()
        if existing:
            raise NumberingError(f'Generated number {candidate} already exists')

        return candidate
