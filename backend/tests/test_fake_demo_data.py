import csv
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'backend' / 'scripts'))

from app.services.importer import import_directory  # noqa: E402
from generate_fake_data import MTO_SPECS, detect_mto_problems  # noqa: E402
from validate_inputs import SCHEMA, main, validate  # noqa: E402

DEMO = ROOT / 'data' / 'examples_FAKE' / 'demo'
MTO = ROOT / 'data' / 'examples_FAKE' / 'mto'
EXPECTED = MTO / 'expected'


def read_rows(path):
    with path.open(encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle))


def catalogue_maps():
    profiles = read_rows(DEMO / 'profiles.csv')
    gaskets = read_rows(DEMO / 'gaskets.csv')
    thermals = read_rows(DEMO / 'thermal_breaks.csv')
    finishes = read_rows(DEMO / 'finishes.csv')
    rates = read_rows(DEMO / 'vendor_rates.csv')
    return {
        'profiles': {r['die_no']: r for r in profiles},
        'gaskets': {r['item_code']: r for r in gaskets},
        'thermal_breaks': {r['item_code']: r for r in thermals},
        'thermals': {r['item_code']: r for r in thermals},
        'finishes': {r['finish_code']: r for r in finishes},
        'rate_lookup': {(r['vendor_code'], r['item_code'], r['finish_code']): r['rate_inr']
                        for r in rates},
    }


def test_demo_csvs_pass_validator_with_zero_errors_and_warnings():
    report = validate(DEMO)
    assert not report.errors, '\n'.join(f'{i.file}:{i.row} {i.message}' for i in report.errors)
    assert not report.warnings, '\n'.join(f'{i.file}:{i.row} {i.message}' for i in report.warnings)
    assert 'Result: PASS' in report.render()


def test_cli_validator_on_demo_data(capsys):
    assert main([str(DEMO)]) == 0
    assert 'Result: PASS (0 errors, 0 warnings)' in capsys.readouterr().out


def test_demo_row_counts_and_headers():
    expected_counts = {
        'profiles': 60, 'gaskets': 25, 'thermal_breaks': 10, 'finishes': 12,
        'vendors': 8, 'client_pos': 582, 'vendor_pos': 895,
    }
    for name, columns in SCHEMA.items():
        with (DEMO / f'{name}.csv').open(encoding='utf-8', newline='') as handle:
            reader = csv.reader(handle)
            assert next(reader) == columns
            count = sum(1 for _ in reader)
        if name in expected_counts:
            assert count == expected_counts[name]
        else:
            assert count > 0


def test_fake_marking_and_no_real_contact_details():
    cat = catalogue_maps()
    assert all(code.startswith('FK-') for code in cat['profiles'])
    assert all(code.startswith('FK-') for code in cat['gaskets'])
    assert all(code.startswith('FK-') for code in cat['thermals'])
    assert all(code.startswith('FK-') for code in cat['finishes'])
    vendors = read_rows(DEMO / 'vendors.csv')
    assert all(v['vendor_code'].startswith('FK-') for v in vendors)
    assert all('(Demo)' in v['name'] for v in vendors)
    assert all('FKAAA' in v['gstin'] for v in vendors)
    assert all(v['phone'].startswith('90000 00') for v in vendors)
    assert all(v['email'].endswith('@example.com') for v in vendors)
    fabricators = {r['fabricator'] for r in read_rows(DEMO / 'client_pos.csv')}
    assert len(fabricators) == 6
    assert all(name.endswith('(Demo)') for name in fabricators)


def test_catalogue_constraints():
    cat = catalogue_maps()
    assert len({r['system_name'] for r in cat['profiles'].values()}) == 3
    assert all(0.5 <= float(r['weight_kg_per_m']) <= 6.0 for r in cat['profiles'].values())
    assert all(int(r['std_length_mm']) in (6000, 6500) for r in cat['profiles'].values())
    assert all(1 <= len(r['allowed_finishes'].split('|')) <= 4 for r in cat['profiles'].values())
    assert all(r['material'] == 'EPDM' for r in cat['gaskets'].values())
    assert all(r['material'] == 'PA66-GF25' for r in cat['thermals'].values())
    assert all(14 <= int(r['width_mm']) <= 34 for r in cat['thermals'].values())
    assert len(cat['finishes']) == 12
    assert {r['type'] for r in cat['finishes'].values()} == {'powder', 'anodised'}
    assert any('Woodgrain' in r['ral_or_spec'] for r in cat['finishes'].values())


def test_vendor_rates_and_po_consistency():
    cat = catalogue_maps()
    vendors = {r['vendor_code']: r for r in read_rows(DEMO / 'vendors.csv')}
    assert {v['category'] for v in vendors.values()} == {
        'extrusion', 'powder_coating', 'gasket', 'thermal_break'
    }
    assert 7 <= min(int(v['lead_time_days']) for v in vendors.values())
    assert max(int(v['lead_time_days']) for v in vendors.values()) <= 35
    rates = read_rows(DEMO / 'vendor_rates.csv')
    assert len({(r['vendor_code'], r['item_code'], r['finish_code']) for r in rates}) == len(rates)
    for row in rates:
        assert row['rate_inr'] == cat['rate_lookup'][
            (row['vendor_code'], row['item_code'], row['finish_code'])
        ]
    client = read_rows(DEMO / 'client_pos.csv')
    vendor = read_rows(DEMO / 'vendor_pos.csv')
    assert len({r['po_no'] for r in client}) == 10
    assert len({r['project_ref'] for r in client}) == 10
    counts = Counter(r['po_no'] for r in client)
    assert min(counts.values()) >= 15 and max(counts.values()) <= 120
    for row in vendor:
        key = (row['vendor'], row['item_code'], row['finish_code'])
        assert key in cat['rate_lookup']
        assert row['rate_inr'] == cat['rate_lookup'][key]


def test_traceability_partial_deliveries_and_revision():
    manifest = json.loads((DEMO / 'traceability.json').read_text(encoding='utf-8'))
    assert manifest['fake'] is True
    client = read_rows(DEMO / 'client_pos.csv')
    vendor = read_rows(DEMO / 'vendor_pos.csv')
    client_by_po = {}
    for row in client:
        client_by_po.setdefault(row['po_no'], []).append(row)
    vendor_by_po = {}
    for row in vendor:
        vendor_by_po.setdefault(row['po_no'], []).append(row)

    links = manifest['traceability']
    assert len(links) == len(vendor)
    for link in links:
        vrow = vendor_by_po[link['vendor_po_no']][link['vendor_line_no'] - 1]
        crow = client_by_po[link['client_po_no']][link['client_line_no'] - 1]
        assert vrow['vendor'] == link['vendor']
        assert vrow['item_code'] == crow['item_code'] == link['item_code']
        assert vrow['finish_code'] == crow['finish_code'] == link['finish_code']
        assert vrow['qty'] == crow['qty'] == str(link['qty'])
        assert vrow['length_mm'] == crow['length_mm'] == str(link['length_mm'])
        assert vrow['project_ref'] == crow['project_ref'] == link['project_ref']

    assert len(manifest['partial_deliveries']) == 2
    for delivery in manifest['partial_deliveries']:
        assert delivery['status'] == 'partial'
        assert 0 < delivery['delivered_qty'] < delivery['ordered_qty']
        assert delivery['delivered_qty'] + delivery['balance_qty'] == delivery['ordered_qty']
        assert any(l['vendor_po_no'] == delivery['vendor_po_no']
                   and l['client_po_no'] == delivery['client_po_no'] for l in links)

    assert len(manifest['po_revisions']) == 1
    revision = manifest['po_revisions'][0]
    change = revision['changes'][0]
    crow = client_by_po[revision['client_po_no']][change['client_line_no'] - 1]
    assert crow['qty'] == str(change['new_value'])
    assert crow['qty'] != str(change['old_value'])


def test_import_path_loads_demo_data():
    result = import_directory(DEMO)
    assert result.ok
    assert result.counts['profiles'] == 60
    assert result.counts['vendor_pos'] == 895
    assert len(result.records['finishes']) == 12


def test_mto_gold_files_and_planted_problems():
    cat = catalogue_maps()
    item_codes = set(cat['profiles']) | set(cat['gaskets']) | set(cat['thermals'])
    gold_files = sorted(EXPECTED.glob('*_expected.json'))
    assert len(gold_files) == len(MTO_SPECS) == 8

    problem_types = Counter()
    total_lines = 0
    for spec in MTO_SPECS:
        gold = json.loads((EXPECTED / f'{spec["name"]}_expected.json').read_text(encoding='utf-8'))
        source = MTO / gold['source_file']
        assert source.exists()
        assert gold['fake'] is True
        assert gold['total_lines'] == len(gold['lines']) == spec['count']
        detected = detect_mto_problems(gold['lines'], cat)
        assert detected == gold['problems']
        assert len(detected) == (1 if spec['problem'] else 0)
        for issue in detected:
            problem_types[issue['type']] += 1
        for line in gold['lines']:
            if line['status'] == 'ok':
                assert line['item_code'] in item_codes
                assert line['length_mm'] is not None
                if line['item_code'] in cat['profiles']:
                    assert line['finish_code'] in cat['finishes']
                    assert line['finish_code'] in cat['profiles'][line['item_code']]['allowed_finishes']
        total_lines += len(gold['lines'])

    assert set(problem_types) == {
        'unknown_item_code', 'typo_item_code', 'missing_finish',
        'ambiguous_unit', 'duplicate_line',
    }
    assert sum(problem_types.values()) == 5
    assert 4.0 <= 100 * sum(problem_types.values()) / total_lines <= 6.0


def test_mto_source_files_match_gold_rows():
    for spec in MTO_SPECS:
        gold = json.loads((EXPECTED / f'{spec["name"]}_expected.json').read_text(encoding='utf-8'))
        source = MTO / gold['source_file']
        if spec['format'] == 'xlsx':
            wb = load_workbook(source, data_only=True)
            ws = wb[gold['sheet']]
            for line in gold['lines']:
                row = line['row']
                assert str(ws.cell(row=row, column=1).value) == line['raw'][spec['headers'][0]]
        else:
            assert source.stat().st_size > 1000
            if spec['format'] == 'scanned':
                assert source.with_suffix('.png').exists()


def test_generator_is_reproducible(tmp_path):
    script = ROOT / 'backend' / 'scripts' / 'generate_fake_data.py'
    for out in (tmp_path / 'run1', tmp_path / 'run2'):
        subprocess.run([sys.executable, str(script), '--seed', '42', '--out', str(out)],
                       check=True, capture_output=True)
    for name in SCHEMA:
        assert (tmp_path / 'run1' / 'demo' / f'{name}.csv').read_bytes() == \
               (tmp_path / 'run2' / 'demo' / f'{name}.csv').read_bytes()
    assert (tmp_path / 'run1' / 'demo' / 'traceability.json').read_bytes() == \
           (tmp_path / 'run2' / 'demo' / 'traceability.json').read_bytes()
