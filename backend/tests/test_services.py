"""Unit tests for the master data service layer."""

from datetime import date
from decimal import Decimal

from app.services import master_service as svc
from app.models.master import System, Finish, Vendor, Profile, Gasket, ThermalBreak
from app.models.platform import Role, User
from app.services.seed_service import ensure_roles, ensure_admin_user
from app.schemas.master import SystemIn, FinishIn, VendorIn, ProfileIn, VendorRateIn, ProjectIn, FabricatorIn


def _actor(db):
    roles = ensure_roles(db)
    return ensure_admin_user(db, roles).user_id


# ---- systems ----

def test_create_and_list_system(db):
    actor = _actor(db)
    obj = svc.create_system(db, SystemIn(system_code='SYS-1', name='One', notes=None), actor)
    assert obj.system_code == 'SYS-1'
    items, total = svc.list_systems(db, None, 1, 50)
    assert total == 1 and items[0].system_code == 'SYS-1'


def test_create_system_duplicate_code(db):
    actor = _actor(db)
    from app.schemas.master import SystemIn
    svc.create_system(db, SystemIn(system_code='SYS-1', name='One'), actor)
    try:
        svc.create_system(db, SystemIn(system_code='SYS-1', name='Two'), actor)
        assert False, 'expected 409'
    except Exception as exc:
        assert 'already exists' in str(exc)


def test_search_and_pagination(db):
    actor = _actor(db)
    from app.schemas.master import SystemIn
    for i in range(5):
        svc.create_system(db, SystemIn(system_code=f'SYS-{i:02d}', name=f'One {i}'), actor)
    items, total = svc.list_systems(db, 'SYS-00', 1, 50)
    assert total == 1
    items, total = svc.list_systems(db, None, 1, 2)
    assert total == 5 and len(items) == 2


def test_soft_delete_system(db):
    actor = _actor(db)
    from app.schemas.master import SystemIn
    obj = svc.create_system(db, SystemIn(system_code='DEL-1', name='Del'), actor)
    svc.soft_delete_system(db, obj.system_id, actor)
    items, total = svc.list_systems(db, None, 1, 50)
    assert total == 0


# ---- finishes ----

def test_create_finish_check_type_enforced_in_db(db):
    actor = _actor(db)
    from app.schemas.master import FinishIn
    from sqlalchemy.exc import IntegrityError
    svc.create_finish(db, FinishIn(finish_code='FX', type='powder'), actor)
    try:
        svc.create_finish(db, FinishIn(finish_code='FX2', type='bogus'), actor)
        assert False, 'expected IntegrityError'
    except IntegrityError:
        db.rollback()


def test_update_and_delete_finish(db):
    actor = _actor(db)
    from app.schemas.master import FinishIn
    obj = svc.create_finish(db, FinishIn(finish_code='FX', type='powder'), actor)
    updated = svc.update_finish(db, obj.finish_id, FinishIn(finish_code='FX', type='anodised'), actor)
    assert updated.type == 'anodised'
    svc.soft_delete_finish(db, obj.finish_id, actor)
    items, _ = svc.list_finishes(db, None, 1, 50)
    assert len(items) == 0


# ---- vendors ----

def test_create_vendor(db):
    actor = _actor(db)
    from app.schemas.master import VendorIn
    obj = svc.create_vendor(db, VendorIn(vendor_code='V-1', name='Vendor One', category='extrusion'), actor)
    assert obj.vendor_code == 'V-1'


# ---- profiles ----

def test_create_profile_with_system_and_finishes(db):
    actor = _actor(db)
    from app.schemas.master import SystemIn, FinishIn, ProfileIn
    svc.create_system(db, SystemIn(system_code='SYS-1', name='One'), actor)
    svc.create_finish(db, FinishIn(finish_code='PC-1', type='powder'), actor)
    obj = svc.create_profile(db, ProfileIn(
        die_no='DIE-1', description='d', system_code='SYS-1', weight_kg_per_m=Decimal('2.5'),
        std_length_mm=6000, allowed_finish_codes=['PC-1'], vendor_default_code=None), actor)
    assert obj.die_no == 'DIE-1'
    assert [f.finish_code for f in obj.allowed_finishes] == ['PC-1']


# ---- vendor rates ----

def test_create_vendor_rate_resolves_item(db):
    actor = _actor(db)
    from app.schemas.master import SystemIn, VendorIn, FinishIn, ProfileIn, VendorRateIn
    from datetime import date
    svc.create_system(db, SystemIn(system_code='SYS-1', name='One'), actor)
    svc.create_vendor(db, VendorIn(vendor_code='V-1', name='Vendor One', category='extrusion'), actor)
    svc.create_finish(db, FinishIn(finish_code='PC-1', type='powder'), actor)
    svc.create_profile(db, ProfileIn(die_no='DIE-1', description='d', system_code='SYS-1',
                                     weight_kg_per_m=Decimal('2.5'), std_length_mm=6000,
                                     allowed_finish_codes=['PC-1']), actor)
    obj = svc.create_vendor_rate(db, VendorRateIn(
        vendor_code='V-1', item_code='DIE-1', finish_code='PC-1', rate_inr=Decimal('100'),
        unit='kg', valid_from=date(2026, 1, 1)), actor)
    assert obj.vendor.vendor_code == 'V-1'
    assert obj.finish.finish_code == 'PC-1'


def test_vendor_rate_duplicate_key_rejected(db):
    actor = _actor(db)
    from app.schemas.master import SystemIn, VendorIn, FinishIn, ProfileIn, VendorRateIn
    from datetime import date
    svc.create_system(db, SystemIn(system_code='SYS-1', name='One'), actor)
    svc.create_vendor(db, VendorIn(vendor_code='V-1', name='Vendor One', category='extrusion'), actor)
    svc.create_finish(db, FinishIn(finish_code='PC-1', type='powder'), actor)
    svc.create_profile(db, ProfileIn(die_no='DIE-1', description='d', system_code='SYS-1',
                                     weight_kg_per_m=Decimal('2.5'), std_length_mm=6000,
                                     allowed_finish_codes=['PC-1']), actor)
    svc.create_vendor_rate(db, VendorRateIn(vendor_code='V-1', item_code='DIE-1', finish_code='PC-1',
                                            rate_inr=Decimal('100'), unit='kg', valid_from=date(2026, 1, 1)), actor)
    try:
        svc.create_vendor_rate(db, VendorRateIn(vendor_code='V-1', item_code='DIE-1', finish_code='PC-1',
                                                rate_inr=Decimal('200'), unit='kg', valid_from=date(2026, 1, 1)), actor)
        assert False, 'expected 409'
    except Exception as exc:
        assert exc.status_code == 409


# ---- projects ----

def test_create_project(db):
    actor = _actor(db)
    from app.schemas.master import ProjectIn, FabricatorIn
    svc.create_fabricator(db, FabricatorIn(name='Fab One'), actor)
    obj = svc.create_project(db, ProjectIn(project_ref='P-1', fabricator_name='Fab One', name='Project One'), actor)
    assert obj.project_ref == 'P-1'
