import csv
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend' / 'scripts'))

from validate_inputs import SCHEMA, main, validate  # noqa: E402

FAKE = ROOT / 'data' / 'examples_FAKE'
TEMPLATES = ROOT / 'data' / 'templates'


def issue_text(report, level=None):
    issues = report.errors if level == 'ERROR' else (
        report.warnings if level == 'WARNING' else report.errors + report.warnings
    )
    return '\n'.join(
        f'{i.level} {i.file} row {i.row}: {i.message} | Fix: {i.hint}' for i in issues
    )


def test_templates_match_schema():
    for name, columns in SCHEMA.items():
        with (TEMPLATES / f'{name}.csv').open(encoding='utf-8', newline='') as handle:
            assert next(csv.reader(handle)) == columns


def test_valid_fake_dataset_passes():
    report = validate(FAKE / 'valid')
    assert not report.errors, issue_text(report, 'ERROR')
    assert not report.warnings, issue_text(report, 'WARNING')
    assert 'Result: PASS' in report.render()


def test_invalid_fake_dataset_reports_all_categories():
    report = validate(FAKE / 'invalid')
    text = issue_text(report, 'ERROR')
    assert report.errors
    assert 'duplicate die_no' in text
    assert 'duplicate finish_code' in text
    assert 'invalid type' in text
    assert 'invalid category' in text
    assert 'invalid unit' in text
    assert 'out of range' in text
    assert 'unknown finish_code' in text
    assert 'unknown vendor_code' in text
    assert 'unknown item_code' in text
    assert 'Fix:' in text
    assert 'Result: FAIL' in report.render()


def test_missing_columns_reported():
    report = validate(FAKE / 'missing_columns')
    text = issue_text(report, 'ERROR')
    assert 'finishes.csv row 1' in text
    assert 'missing required columns: gloss, notes' in text


def test_cli_exit_codes(capsys):
    assert main([str(FAKE / 'valid')]) == 0
    assert 'Result: PASS' in capsys.readouterr().out
    assert main([str(FAKE / 'invalid')]) == 1
    assert 'Result: FAIL' in capsys.readouterr().out


def test_cross_file_references(tmp_path):
    shutil.copytree(FAKE / 'valid', tmp_path, dirs_exist_ok=True)
    rates = tmp_path / 'vendor_rates.csv'
    rows = rates.read_text(encoding='utf-8').splitlines()
    rows[1] = 'FAKE-V-GHOST,FAKE-DIE-01,FAKE-POW-BLK,245.50,kg,2026-01-01,'
    rates.write_text('\n'.join(rows) + '\n', encoding='utf-8')
    report = validate(tmp_path)
    assert 'vendor_rates.csv row 2' in issue_text(report, 'ERROR')
    assert "unknown vendor_code: 'FAKE-V-GHOST'" in issue_text(report, 'ERROR')


@pytest.mark.parametrize('field_name,bad_value,expected', [
    ('rate_inr', '-5', 'rate_inr out of range'),
    ('unit', 'metres', 'invalid unit'),
    ('valid_from', '01-01-2026', 'not YYYY-MM-DD'),
    ('valid_to', '2025-12-31', 'valid_to is before valid_from'),
])
def test_vendor_rates_field_checks(tmp_path, field_name, bad_value, expected):
    shutil.copytree(FAKE / 'valid', tmp_path, dirs_exist_ok=True)
    rates = tmp_path / 'vendor_rates.csv'
    with rates.open(encoding='utf-8', newline='') as handle:
        rows = list(csv.DictReader(handle))
        headers = list(rows[0])
    rows[0][field_name] = bad_value
    with rates.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)
    assert expected in issue_text(validate(tmp_path), 'ERROR')
