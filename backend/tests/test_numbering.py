"""Concurrency-safe numbering tests.

The parallel-request test is designed for PostgreSQL, where
pg_advisory_xact_lock serializes counter increments. On SQLite (fast mode),
only format and single-threaded uniqueness are verified.
"""

import threading
from typing import List

from sqlalchemy import select

from app.models.master import Project, System, Vendor
from app.models.orders import VendorPO
from app.models.platform import User, Role
from app.services.numbering import NumberingService
from app.core.security import hash_password


def _seed(sess):
    """Idempotent seed of shared reference data (committed once by main thread)."""
    if not sess.scalar(select(System).where(System.system_code == 'SYS-1')):
        sess.add(System(system_code='SYS-1', name='System One'))
    if not sess.scalar(select(Vendor).where(Vendor.vendor_code == 'V-1')):
        sess.add(Vendor(vendor_code='V-1', name='Vendor One', category='extrusion'))
    if not sess.scalar(select(Role).where(Role.code == 'admin')):
        sess.add(Role(code='admin', name='Admin'))
    sess.flush()
    if not sess.scalar(select(User).where(User.email == 'a@b.com')):
        role = sess.scalar(select(Role).where(Role.code == 'admin'))
        user = User(email='a@b.com', name='A', password_hash=hash_password('pw'), is_active=True)
        user.roles.append(role)
        sess.add(user)
    sess.commit()


def _worker(refs, errors, kind, session_factory):
    """Each worker gets its own session/transaction so advisory locks serialize."""
    try:
        sess = session_factory()
        svc = NumberingService(sess)
        if kind == 'project':
            ref = svc.next_project_ref()
            sess.add(Project(project_ref=ref, name=f'Proj-{ref}'))
        else:
            ref = svc.next_vendor_po_no()
            vendor = sess.scalar(select(Vendor).where(Vendor.vendor_code == 'V-1'))
            sess.add(VendorPO(po_no=ref, vendor_id=vendor.vendor_id))
        sess.commit()
        refs.append(ref)
        sess.close()
    except Exception as exc:  # noqa: BLE001
        errors.append(exc)


def _run_parallel(kind, session_factory, dialect, db_session=None):
    results = []
    errors = []
    if dialect != 'postgresql':
        # SQLite: sequential calls using the shared test session (no races).
        sess = db_session
        svc = NumberingService(sess)
        for _ in range(20):
            if kind == 'project':
                ref = svc.next_project_ref()
                sess.add(Project(project_ref=ref, name=f'Proj-{ref}'))
            else:
                ref = svc.next_vendor_po_no()
                vendor = sess.scalar(select(Vendor).where(Vendor.vendor_code == 'V-1'))
                sess.add(VendorPO(po_no=ref, vendor_id=vendor.vendor_id))
            sess.commit()
            results.append(ref)
    else:
        threads = [
            threading.Thread(target=_worker, args=(results, errors, kind, session_factory))
            for _ in range(20)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    return results, errors


def test_project_refs_unique_under_parallel_requests(db):
    _seed(db)
    dialect = db.get_bind().dialect.name
    from tests.conftest import TestingSessionLocal

    results, errors = _run_parallel('project', TestingSessionLocal, dialect, db)

    assert not errors, f'errors during parallel numbering: {errors}'
    assert len(results) == 20, f'expected 20 refs, got {len(results)}'

    if dialect == 'postgresql':
        assert len(set(results)) == 20, f'duplicate refs generated: {results}'
        counters = sorted(int(r.split('-')[-1]) for r in results)
        assert counters == list(range(1, 21)), f'gaps or out-of-range counters: {counters}'
    else:
        assert len(set(results)) == 20, f'duplicate refs on SQLite: {results}'
        for r in results:
            parts = r.split('-')
            assert parts[0] == 'FO'
            assert len(parts) == 3


def test_vendor_po_numbers_unique_under_parallel_requests(db):
    _seed(db)
    dialect = db.get_bind().dialect.name
    from tests.conftest import TestingSessionLocal

    results, errors = _run_parallel('vendor', TestingSessionLocal, dialect, db)

    assert not errors, f'errors during parallel numbering: {errors}'
    assert len(results) == 20, f'expected 20 vendor PO nos, got {len(results)}'

    if dialect == 'postgresql':
        assert len(set(results)) == 20, f'duplicate vendor PO nos: {results}'
        counters = sorted(int(r.split('-')[-1]) for r in results)
        assert counters == list(range(1, 21)), f'gaps or out-of-range counters: {counters}'
    else:
        assert len(set(results)) == 20, f'duplicate vendor PO nos on SQLite: {results}'
        for r in results:
            parts = r.split('-')
            assert parts[0] == 'VPO'
            assert len(parts) == 3


def test_numbering_format(db):
    _seed(db)
    svc = NumberingService(db)

    ref = svc.next_project_ref()
    parts = ref.split('-')
    assert parts[0] == 'FO'
    assert parts[1].isdigit()  # YY
    assert len(parts[2]) == 3  # NNN

    vpo = svc.next_vendor_po_no()
    parts = vpo.split('-')
    assert parts[0] == 'VPO'
    assert parts[1].isdigit()  # YY
    assert len(parts[2]) == 4  # NNNN
