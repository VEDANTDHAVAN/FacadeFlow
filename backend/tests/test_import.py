"""Import service tests using the valid / invalid / missing_columns fixtures."""

import csv
from decimal import Decimal
from pathlib import Path

from app.services.master_import import import_table, read_upload, MASTER_TABLES
from app.models.master import Finish, System, Vendor, Profile, Gasket, ThermalBreak

FIXTURES = Path(__file__).resolve().parents[2] / 'data' / 'examples_FAKE'


def read_csv_rows(path: Path):
    with path.open('r', encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def _import(db, table, name, *, dry_run=False):
    rows = read_csv_rows(FIXTURES / name / f'{table}.csv')
    return import_table(db, table, rows, dry_run=dry_run, actor_id=None)


def test_import_valid_finishes(db):
    report = _import(db, 'finishes', 'valid')
    assert report.ok, report.errors
    assert report.total_rows == 2
    assert report.created == 2
    assert db.query(Finish).count() == 2


def test_import_valid_vendors(db):
    report = _import(db, 'vendors', 'valid')
    assert report.ok, report.errors
    assert report.created == 4


def test_import_invalid_reports_row_level_errors(db):
    report = _import(db, 'finishes', 'invalid')
    assert not report.ok
    assert len(report.errors) >= 2
    # row-level shape
    for err in report.errors:
        assert err.row and err.field and err.message
    # types present
    fields = {err.field for err in report.errors}
    assert 'finish_code' in fields or 'type' in fields


def test_import_invalid_rolls_back_no_partial_commit(db):
    # fresh db: invalid file has a valid first row but errors later -> nothing committed
    report = _import(db, 'finishes', 'invalid')
    assert not report.ok
    assert db.query(Finish).count() == 0


def test_import_missing_columns_tolerates_missing_optional(db):
    # notes/gloss are absent but optional; required finish_code+type are present
    report = _import(db, 'finishes', 'missing_columns')
    assert report.ok, report.errors
    assert report.created == 1


def test_import_missing_required_column(db):
    rows = [{'type': 'powder', 'ral_or_spec': 'RAL9005'}]  # finish_code missing
    report = import_table(db, 'finishes', rows, dry_run=False, actor_id=None)
    assert not report.ok
    assert len(report.errors) >= 1
    assert db.query(Finish).count() == 0  # rolled back


def test_import_dry_run_does_not_persist(db):
    report = _import(db, 'finishes', 'valid', dry_run=True)
    assert report.ok
    assert report.created == 2  # preview counts
    assert db.query(Finish).count() == 0  # nothing persisted


def test_import_profiles_with_parents(db):
    # parents required by profiles: system, finishes, vendor
    db.add(System(system_code='FAKE-SYS-60', name='FAKE-SYS-60'))
    db.add(Finish(finish_code='FAKE-POW-BLK', type='powder'))
    db.add(Finish(finish_code='FAKE-ANOD-CLR', type='anodised'))
    db.add(Vendor(vendor_code='FAKE-V-EXT', name='FAKE Ext', category='extrusion'))
    db.commit()
    report = _import(db, 'profiles', 'valid')
    assert report.ok, report.errors
    assert report.created == 2
    assert db.query(Profile).count() == 2


def test_import_vendor_rates_with_parents(db):
    db.add(System(system_code='FAKE-SYS-60', name='FAKE-SYS-60'))
    db.add(Vendor(vendor_code='FAKE-V-EXT', name='FAKE Ext', category='extrusion'))
    db.add(Vendor(vendor_code='FAKE-V-GSK', name='FAKE Gasket', category='gasket'))
    db.add(Vendor(vendor_code='FAKE-V-THB', name='FAKE THB', category='thermal_break'))
    db.add(Finish(finish_code='FAKE-POW-BLK', type='powder'))
    db.add(Finish(finish_code='FAKE-ANOD-CLR', type='anodised'))
    db.commit()
    system_id = db.query(System).first().system_id
    db.add(Profile(die_no='FAKE-DIE-01', description='d', system_id=system_id,
                   weight_kg_per_m=Decimal('1'), std_length_mm=6000))
    db.add(Profile(die_no='FAKE-DIE-02', description='d', system_id=system_id,
                   weight_kg_per_m=Decimal('1'), std_length_mm=6000))
    db.add(Gasket(item_code='FAKE-GSK-01', description='d', system_id=system_id,
                  material='EPDM', unit='m', std_length_m=Decimal('50')))
    db.add(ThermalBreak(item_code='FAKE-THB-01', description='d', system_id=system_id,
                        material='PA66', width_mm=Decimal('24'), std_length_mm=6000))
    db.commit()
    report = _import(db, 'vendor_rates', 'valid')
    assert report.ok, report.errors
    assert report.created == 4
