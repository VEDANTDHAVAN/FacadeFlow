"""Validate FacadeFlow Phase 1 input CSVs against the Stage 0 column contract.

Usage:
    python backend/scripts/validate_inputs.py data/examples_FAKE/valid
    python backend/scripts/validate_inputs.py data/seed
"""

import argparse
import csv
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / 'data' / 'templates'

UNITS = {'m', 'pcs', 'roll', 'kg', 'sqm'}
FINISH_TYPES = {'powder', 'anodised'}
VENDOR_CATEGORIES = {'extrusion', 'powder_coating', 'gasket', 'thermal_break'}
GSTIN_RE = re.compile(r'^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$')
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')

SCHEMA = {
    'profiles': ['die_no', 'description', 'system_name', 'weight_kg_per_m',
                 'std_length_mm', 'area_m2_per_m', 'allowed_finishes', 'vendor_default', 'notes'],
    'gaskets': ['item_code', 'description', 'system_name', 'material', 'unit', 'std_length_m'],
    'thermal_breaks': ['item_code', 'description', 'system_name', 'material', 'width_mm',
                       'std_length_mm'],
    'finishes': ['finish_code', 'type', 'ral_or_spec', 'gloss', 'notes'],
    'vendors': ['vendor_code', 'name', 'gstin', 'category', 'city', 'contact_name',
                'phone', 'email', 'payment_terms', 'lead_time_days'],
    'vendor_rates': ['vendor_code', 'item_code', 'finish_code', 'rate_inr', 'unit',
                     'valid_from', 'valid_to'],
    'client_pos': ['po_no', 'date', 'fabricator', 'project_ref', 'item_code',
                   'finish_code', 'qty', 'length_mm', 'unit', 'rate_inr', 'gst_pct'],
    'vendor_pos': ['po_no', 'date', 'vendor', 'project_ref', 'item_code',
                   'finish_code', 'qty', 'length_mm', 'rate_inr', 'gst_pct'],
}

PRIMARY_KEYS = {
    'profiles': 'die_no',
    'gaskets': 'item_code',
    'thermal_breaks': 'item_code',
    'finishes': 'finish_code',
    'vendors': 'vendor_code',
}

ITEM_TABLES = ('profiles', 'gaskets', 'thermal_breaks')


@dataclass
class Issue:
    level: str
    file: str
    row: int | str
    message: str
    hint: str


@dataclass
class Report:
    errors: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)

    def add(self, level, file, row, message, hint):
        (self.errors if level == 'ERROR' else self.warnings).append(
            Issue(level, file, row, message, hint)
        )

    def render(self):
        lines = ['FacadeFlow input validation report', '=' * 40]
        for title, issues in (('ERRORS', self.errors), ('WARNINGS', self.warnings)):
            lines.append(f'{title}: {len(issues)}')
            for issue in issues:
                lines.append(
                    f'  [{issue.level}] {issue.file} row {issue.row}: '
                    f'{issue.message} | Fix: {issue.hint}'
                )
        lines.append('=' * 40)
        status = 'PASS' if not self.errors else 'FAIL'
        lines.append(f'Result: {status} ({len(self.errors)} errors, {len(self.warnings)} warnings)')
        return '\n'.join(lines)


def read_csv(path):
    with path.open('r', encoding='utf-8-sig', newline='') as handle:
        reader = csv.DictReader(handle)
        headers = reader.fieldnames or []
        rows = list(reader)
    return headers, rows


def parse_number(raw, field_name, file, row, report, *, minimum=None, maximum=None,
                 integer=False, required=True, level='ERROR'):
    value = (raw or '').strip()
    if not value:
        if required:
            report.add(level, file, row, f'{field_name} is blank',
                       f'Enter a {"whole number" if integer else "number"}'
                       + (f' >= {minimum}' if minimum is not None else ''))
        return None
    try:
        number = int(value) if integer else float(value)
    except ValueError:
        report.add(level, file, row, f'{field_name} is not numeric: {value!r}',
                   'Use digits and a decimal point only (no currency symbols or units)')
        return None
    if integer and number != float(value):
        report.add(level, file, row, f'{field_name} must be a whole number: {value!r}',
                   'Remove the decimal part')
    if minimum is not None and (number <= minimum if minimum == 0 else number < minimum):
        hint = 'Use a value greater than 0' if minimum == 0 else f'Use a value at least {minimum}'
        report.add(level, file, row, f'{field_name} out of range: {value!r}', hint)
    if maximum is not None and number > maximum:
        report.add(level, file, row, f'{field_name} out of range: {value!r}',
                   f'Use a value at most {maximum}')
    return number


def parse_date(raw, field_name, file, row, report, *, required=True, level='ERROR'):
    value = (raw or '').strip()
    if not value:
        if required:
            report.add(level, file, row, f'{field_name} is blank', 'Use YYYY-MM-DD')
        return None
    if not DATE_RE.match(value):
        report.add(level, file, row, f'{field_name} is not YYYY-MM-DD: {value!r}',
                   'Format the date as YYYY-MM-DD')
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        report.add(level, file, row, f'{field_name} is not a real date: {value!r}',
                   'Use a valid calendar date in YYYY-MM-DD format')


def check_unit(raw, file, row, report, *, required=True):
    value = (raw or '').strip()
    if not value:
        if required:
            report.add('ERROR', file, row, 'unit is blank', f'Use one of: {", ".join(sorted(UNITS))}')
        return
    if value not in UNITS:
        report.add('ERROR', file, row, f'invalid unit: {value!r}',
                   f'Use one of: {", ".join(sorted(UNITS))}')


def check_headers(name, headers, report):
    expected = SCHEMA[name]
    if headers == expected:
        return True
    if name == 'client_pos' and headers == [col for col in expected if col != 'unit']:
        return True
    missing = [col for col in expected if col not in headers]
    extra = [col for col in headers if col not in expected]
    if missing:
        report.add('ERROR', f'{name}.csv', 1, f'missing required columns: {", ".join(missing)}',
                   f'Copy data/templates/{name}.csv and keep the exact header row')
    if extra:
        report.add('WARNING', f'{name}.csv', 1, f'unexpected columns: {", ".join(extra)}',
                   f'Remove or rename them to match data/templates/{name}.csv')
    if headers != expected and not missing:
        report.add('ERROR', f'{name}.csv', 1, 'column order differs from template',
                   f'Use the exact header order from data/templates/{name}.csv')
    return not missing


def check_duplicates(name, rows, key, report):
    seen = {}
    for row_no, row in rows:
        value = (row.get(key) or '').strip()
        if not value:
            report.add('ERROR', f'{name}.csv', row_no, f'{key} is blank',
                       f'Give every row a unique {key}')
            continue
        if value in seen:
            report.add('ERROR', f'{name}.csv', row_no,
                       f'duplicate {key}: {value!r} (first seen on row {seen[value]})',
                       f'Make {key} unique or merge the rows')
        else:
            seen[value] = row_no
    return set(seen)


def validate(directory):
    directory = Path(directory)
    report = Report()
    tables = {}
    for name, columns in SCHEMA.items():
        path = directory / f'{name}.csv'
        if not path.exists():
            report.add('WARNING', path.name, 0, 'file not found',
                       f'Copy data/templates/{name}.csv to {directory}')
            tables[name] = []
            continue
        headers, raw_rows = read_csv(path)
        rows = [(idx, row) for idx, row in enumerate(raw_rows, start=2)]
        tables[name] = rows
        if not check_headers(name, headers, report):
            continue
        for row_no, row in rows:
            if None in row:
                report.add('ERROR', path.name, row_no, 'more values than header columns',
                           'Remove extra commas or quote fields containing commas')
            if any(v is None for v in row.values()):
                report.add('WARNING', path.name, row_no, 'fewer values than header columns',
                           'Fill all columns or leave trailing blanks with commas')

    codes = {}
    for name, key in PRIMARY_KEYS.items():
        codes[name] = check_duplicates(name, tables[name], key, report)

    finish_codes = codes['finishes']
    vendor_codes = codes['vendors']
    item_codes = set().union(*(codes[t] for t in ITEM_TABLES))

    def check_finish(value, file, row_no, *, required=False):
        value = (value or '').strip()
        if not value:
            if required:
                report.add('ERROR', file, row_no, 'finish_code is blank',
                           f'Use a code from finishes.csv: {", ".join(sorted(finish_codes))}')
            return
        if finish_codes and value not in finish_codes:
            report.add('ERROR', file, row_no, f'unknown finish_code: {value!r}',
                       f'Use a code from finishes.csv: {", ".join(sorted(finish_codes))}')

    def check_item(value, file, row_no):
        value = (value or '').strip()
        if not value:
            report.add('ERROR', file, row_no, 'item_code is blank',
                       'Use a die_no from profiles.csv or item_code from gaskets.csv / thermal_breaks.csv')
        elif item_codes and value not in item_codes:
            report.add('ERROR', file, row_no, f'unknown item_code: {value!r}',
                       'Use a die_no from profiles.csv or item_code from gaskets.csv / thermal_breaks.csv')

    for row_no, row in tables['finishes']:
        file = 'finishes.csv'
        if not (row.get('finish_code') or '').strip():
            report.add('ERROR', file, row_no, 'finish_code is blank', 'Enter a unique finish code')
        ftype = (row.get('type') or '').strip()
        if ftype not in FINISH_TYPES:
            report.add('ERROR', file, row_no, f'invalid type: {ftype!r}',
                       f'Use one of: {", ".join(sorted(FINISH_TYPES))}')
        if not (row.get('ral_or_spec') or '').strip():
            report.add('WARNING', file, row_no, 'ral_or_spec is blank',
                       'Add the RAL number or anodising specification')

    for row_no, row in tables['vendors']:
        file = 'vendors.csv'
        if not (row.get('vendor_code') or '').strip():
            report.add('ERROR', file, row_no, 'vendor_code is blank', 'Enter a unique vendor code')
        if not (row.get('name') or '').strip():
            report.add('ERROR', file, row_no, 'name is blank', 'Enter the vendor name')
        category = (row.get('category') or '').strip()
        if category not in VENDOR_CATEGORIES:
            report.add('ERROR', file, row_no, f'invalid category: {category!r}',
                       f'Use one of: {", ".join(sorted(VENDOR_CATEGORIES))}')
        gstin = (row.get('gstin') or '').strip()
        if gstin and not GSTIN_RE.match(gstin):
            report.add('WARNING', file, row_no, f'malformed GSTIN: {gstin!r}',
                       'Use a 15-character Indian GSTIN, e.g. 27AAAAA0000A1Z5')
        elif not gstin:
            report.add('WARNING', file, row_no, 'gstin is blank', 'Add the 15-character GSTIN')
        email = (row.get('email') or '').strip()
        if email and '@' not in email:
            report.add('WARNING', file, row_no, f'malformed email: {email!r}',
                       'Use name@domain.tld')
        parse_number(row.get('lead_time_days'), 'lead_time_days', file, row_no, report,
                     minimum=0, integer=True, required=False)

    for row_no, row in tables['profiles']:
        file = 'profiles.csv'
        if not (row.get('die_no') or '').strip():
            report.add('ERROR', file, row_no, 'die_no is blank', 'Enter a unique die number')
        parse_number(row.get('weight_kg_per_m'), 'weight_kg_per_m', file, row_no, report, minimum=0)
        parse_number(row.get('std_length_mm'), 'std_length_mm', file, row_no, report, minimum=0)
        allowed = (row.get('allowed_finishes') or '').strip()
        if not allowed:
            report.add('WARNING', file, row_no, 'allowed_finishes is blank',
                       'List pipe-separated finish codes from finishes.csv')
        else:
            for code in [c.strip() for c in allowed.split('|')]:
                if code and finish_codes and code not in finish_codes:
                    report.add('ERROR', file, row_no, f'unknown finish in allowed_finishes: {code!r}',
                               f'Use codes from finishes.csv: {", ".join(sorted(finish_codes))}')
        vendor = (row.get('vendor_default') or '').strip()
        if vendor and vendor_codes and vendor not in vendor_codes:
            report.add('ERROR', file, row_no, f'unknown vendor_default: {vendor!r}',
                       f'Use a vendor_code from vendors.csv: {", ".join(sorted(vendor_codes))}')

    for row_no, row in tables['gaskets']:
        file = 'gaskets.csv'
        if not (row.get('item_code') or '').strip():
            report.add('ERROR', file, row_no, 'item_code is blank', 'Enter a unique item code')
        check_unit(row.get('unit'), file, row_no, report)
        parse_number(row.get('std_length_m'), 'std_length_m', file, row_no, report, minimum=0)

    for row_no, row in tables['thermal_breaks']:
        file = 'thermal_breaks.csv'
        if not (row.get('item_code') or '').strip():
            report.add('ERROR', file, row_no, 'item_code is blank', 'Enter a unique item code')
        parse_number(row.get('width_mm'), 'width_mm', file, row_no, report, minimum=0)
        parse_number(row.get('std_length_mm'), 'std_length_mm', file, row_no, report, minimum=0)

    for row_no, row in tables['vendor_rates']:
        file = 'vendor_rates.csv'
        vendor = (row.get('vendor_code') or '').strip()
        if not vendor:
            report.add('ERROR', file, row_no, 'vendor_code is blank',
                       f'Use a vendor_code from vendors.csv: {", ".join(sorted(vendor_codes))}')
        elif vendor_codes and vendor not in vendor_codes:
            report.add('ERROR', file, row_no, f'unknown vendor_code: {vendor!r}',
                       f'Use a vendor_code from vendors.csv: {", ".join(sorted(vendor_codes))}')
        check_item(row.get('item_code'), file, row_no)
        check_finish(row.get('finish_code'), file, row_no)
        parse_number(row.get('rate_inr'), 'rate_inr', file, row_no, report, minimum=0)
        check_unit(row.get('unit'), file, row_no, report)
        valid_from = parse_date(row.get('valid_from'), 'valid_from', file, row_no, report)
        valid_to = parse_date(row.get('valid_to'), 'valid_to', file, row_no, report, required=False)
        if valid_from and valid_to and valid_to < valid_from:
            report.add('ERROR', file, row_no, 'valid_to is before valid_from',
                       'Set valid_to on or after valid_from')

    for name in ('client_pos', 'vendor_pos'):
        file = f'{name}.csv'
        for row_no, row in tables[name]:
            if not (row.get('po_no') or '').strip():
                report.add('ERROR', file, row_no, 'po_no is blank', 'Enter the PO number')
            parse_date(row.get('date'), 'date', file, row_no, report)
            party_col = 'fabricator' if name == 'client_pos' else 'vendor'
            party = (row.get(party_col) or '').strip()
            if not party:
                report.add('ERROR', file, row_no, f'{party_col} is blank',
                           f'Enter the {party_col} name or vendor_code')
            if name == 'vendor_pos' and party and vendor_codes and party not in vendor_codes:
                report.add('ERROR', file, row_no, f'unknown vendor: {party!r}',
                           f'Use a vendor_code from vendors.csv: {", ".join(sorted(vendor_codes))}')
            check_item(row.get('item_code'), file, row_no)
            check_finish(row.get('finish_code'), file, row_no)
            parse_number(row.get('qty'), 'qty', file, row_no, report, minimum=0, integer=True)
            parse_number(row.get('length_mm'), 'length_mm', file, row_no, report, minimum=0)
            parse_number(row.get('rate_inr'), 'rate_inr', file, row_no, report,
                         minimum=0, required=False)
            parse_number(row.get('gst_pct'), 'gst_pct', file, row_no, report,
                         minimum=0, maximum=100, required=False)
            if name == 'client_pos' and 'unit' in row:
                check_unit(row.get('unit'), file, row_no, report)

    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description='Validate FacadeFlow input CSVs')
    parser.add_argument('directory', nargs='?', default=str(TEMPLATES),
                        help='Directory containing the CSV files (default: data/templates)')
    args = parser.parse_args(argv)
    report = validate(args.directory)
    print(report.render())
    return 1 if report.errors else 0


if __name__ == '__main__':
    sys.exit(main())
