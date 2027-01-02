"""Generate reproducible FAKE demo data for FacadeFlow.

Usage:
    python backend/scripts/generate_fake_data.py --seed 42

Everything written by this script is invented test data: codes start with FK-,
company names end with (Demo), GSTINs contain FKAAA, phone numbers use
90000 00xxx and emails use @example.com. Never mix it with real business data.
"""

import argparse
import csv
import difflib
import json
import random
import shutil
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / 'data' / 'templates'
DEFAULT_OUT = ROOT / 'data' / 'examples_FAKE'

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_inputs import SCHEMA, validate  # noqa: E402

SYSTEMS = [
    'Curtain Wall Unitised (Demo)',
    'Semi-Unitised (Demo)',
    'Sliding Window (Demo)',
]

FINISH_SPECS = [
    ('FK-PC-9005', 'powder', 'RAL 9005', 'matte 25 GU', 'FAKE demo black powder coat'),
    ('FK-PC-7016', 'powder', 'RAL 7016', 'matte 28 GU', 'FAKE demo anthracite powder coat'),
    ('FK-PC-9010', 'powder', 'RAL 9010', 'satin 45 GU', 'FAKE demo white powder coat'),
    ('FK-PC-7035', 'powder', 'RAL 7035', 'matte 30 GU', 'FAKE demo light grey powder coat'),
    ('FK-PC-6005', 'powder', 'RAL 6005', 'satin 55 GU', 'FAKE demo green powder coat'),
    ('FK-PC-8017', 'powder', 'RAL 8017', 'matte 25 GU', 'FAKE demo brown powder coat'),
    ('FK-PC-3005', 'powder', 'RAL 3005', 'gloss 80 GU', 'FAKE demo red powder coat'),
    ('FK-AN-CLR', 'anodised', 'AA20 Natural', 'satin 20 GU', 'FAKE demo clear anodising'),
    ('FK-AN-BLK', 'anodised', 'AA20 Black', 'matte 25 GU', 'FAKE demo black anodising'),
    ('FK-AN-CHM', 'anodised', 'AA15 Champagne', 'satin 30 GU', 'FAKE demo champagne anodising'),
    ('FK-PC-WG-WAL', 'powder', 'Woodgrain Walnut (Demo)', 'matte 20 GU', 'FAKE demo woodgrain sublimation'),
    ('FK-PC-WG-OAK', 'powder', 'Woodgrain Oak (Demo)', 'matte 20 GU', 'FAKE demo woodgrain sublimation'),
]

VENDOR_SPECS = [
    ('FK-V-EXT-1', 'Deccan Extrusions (Demo)', '27FKAAA0000A1Z5', 'extrusion', 'Pune',
     'Demo Contact 1', '90000 00101', 'sales.ext1@example.com', '30 days', 14),
    ('FK-V-EXT-2', 'Sahyadri Aluminium (Demo)', '27FKAAA0001A1Z5', 'extrusion', 'Nashik',
     'Demo Contact 2', '90000 00102', 'sales.ext2@example.com', '45 days', 18),
    ('FK-V-POW-1', 'Chroma Powder Coats (Demo)', '24FKAAA0002A1Z5', 'powder_coating', 'Ahmedabad',
     'Demo Contact 3', '90000 00201', 'orders.pow1@example.com', '30 days', 10),
    ('FK-V-POW-2', 'Glossline Coating (Demo)', '33FKAAA0003A1Z5', 'powder_coating', 'Coimbatore',
     'Demo Contact 4', '90000 00202', 'orders.pow2@example.com', '45 days', 12),
    ('FK-V-GSK-1', 'SealPro Gaskets (Demo)', '24FKAAA0004A1Z5', 'gasket', 'Rajkot',
     'Demo Contact 5', '90000 00301', 'sales.gsk1@example.com', '15 days', 7),
    ('FK-V-GSK-2', 'RubberEdge Systems (Demo)', '33FKAAA0005A1Z5', 'gasket', 'Chennai',
     'Demo Contact 6', '90000 00302', 'sales.gsk2@example.com', '30 days', 9),
    ('FK-V-THB-1', 'ThermaLine Strips (Demo)', '36FKAAA0006A1Z5', 'thermal_break', 'Hyderabad',
     'Demo Contact 7', '90000 00401', 'sales.thb1@example.com', '30 days', 21),
    ('FK-V-THB-2', 'PolyBridge Components (Demo)', '24FKAAA0007A1Z5', 'thermal_break', 'Surat',
     'Demo Contact 8', '90000 00402', 'sales.thb2@example.com', '45 days', 35),
]

FABRICATORS = [
    'Apex Facades (Demo)',
    'BluePeak Glazing (Demo)',
    'Crestline Structures (Demo)',
    'Dune Contracting (Demo)',
    'Everest Envelopes (Demo)',
    'Falcon Fenestration (Demo)',
]

PROJECT_LINE_COUNTS = [18, 24, 30, 45, 60, 75, 90, 105, 15, 120]
CUT_LENGTHS = [1500, 2100, 2400, 3000, 3600, 4200, 4800, 6000, 6500]
GASKET_LENGTHS = [1000, 2000, 3000, 6000]
TB_LENGTHS = [1500, 3000, 6000, 6500]
FAKE_NOTE = 'FAKE demo data - not for procurement'

MTO_SPECS = [
    {'name': 'FK-PROJECT-A_MTO_v1', 'dir': 'clean', 'format': 'xlsx', 'layout': 'clean',
     'sheet': 'MTO', 'header_row': 1, 'row_basis': 'sheet_row', 'count': 13, 'problem': None,
     'headers': ['Item', 'Description', 'Qty', 'Length (mm)', 'Colour'],
     'mapping': {'item_code': 'Item', 'description': 'Description', 'qty': 'Qty',
                 'length': 'Length (mm)', 'finish_code': 'Colour'}},
    {'name': 'FK-PROJECT-B_MTO_v1', 'dir': 'clean', 'format': 'xlsx', 'layout': 'clean',
     'sheet': 'MTO', 'header_row': 1, 'row_basis': 'sheet_row', 'count': 13, 'problem': None,
     'headers': ['Die #', 'Section No', 'Nos', 'Length (mm)', 'Colour'],
     'mapping': {'item_code': 'Die #', 'qty': 'Nos', 'length': 'Length (mm)',
                 'finish_code': 'Colour', 'section_no': 'Section No'}},
    {'name': 'FK-PROJECT-C_MTO_v1', 'dir': 'clean', 'format': 'xlsx', 'layout': 'clean',
     'sheet': 'MTO', 'header_row': 1, 'row_basis': 'sheet_row', 'count': 13, 'problem': None,
     'headers': ['Item Code', 'Description', 'Quantity', 'Length (mm)', 'Finish', 'Remarks'],
     'mapping': {'item_code': 'Item Code', 'description': 'Description', 'qty': 'Quantity',
                 'length': 'Length (mm)', 'finish_code': 'Finish', 'remarks': 'Remarks'}},
    {'name': 'FK-PROJECT-D_MTO_v1', 'dir': 'messy', 'format': 'xlsx', 'layout': 'messy',
     'sheet': 'MTO', 'header_row': 5, 'row_basis': 'sheet_row', 'count': 13,
     'problem': 'unknown_item_code', 'mixed_units': True,
     'headers': ['Item', 'Description', 'Qty', 'Length', 'Finish'],
     'mapping': {'item_code': 'Item', 'description': 'Description', 'qty': 'Qty',
                 'length': 'Length', 'finish_code': 'Finish'}},
    {'name': 'FK-PROJECT-E_MTO_v1', 'dir': 'messy', 'format': 'xlsx', 'layout': 'messy',
     'sheet': 'MTO Data', 'header_row': 4, 'row_basis': 'sheet_row', 'count': 13,
     'problem': 'typo_item_code', 'mixed_units': True,
     'headers': ['Item Code', 'Description', 'Qty (Nos)', 'Length', 'Colour'],
     'mapping': {'item_code': 'Item Code', 'description': 'Description', 'qty': 'Qty (Nos)',
                 'length': 'Length', 'finish_code': 'Colour'}},
    {'name': 'FK-PROJECT-F_MTO_v1', 'dir': 'pdf', 'format': 'pdf', 'layout': 'table',
     'header_row': 1, 'row_basis': 'table_row', 'count': 13, 'problem': 'missing_finish',
     'headers': ['Item Code', 'Description', 'Qty', 'Length (mm)', 'Finish'],
     'mapping': {'item_code': 'Item Code', 'description': 'Description', 'qty': 'Qty',
                 'length': 'Length (mm)', 'finish_code': 'Finish'}},
    {'name': 'FK-PROJECT-G_MTO_v1', 'dir': 'pdf', 'format': 'pdf', 'layout': 'table',
     'header_row': 1, 'row_basis': 'table_row', 'count': 13, 'problem': 'ambiguous_unit',
     'headers': ['Item Code', 'Description', 'Qty', 'Length', 'Finish'],
     'mapping': {'item_code': 'Item Code', 'description': 'Description', 'qty': 'Qty',
                 'length': 'Length', 'finish_code': 'Finish'}},
    {'name': 'FK-PROJECT-H_MTO_v1', 'dir': 'scanned', 'format': 'scanned', 'layout': 'raster',
     'header_row': 1, 'row_basis': 'table_row', 'count': 13, 'problem': 'duplicate_line',
     'headers': ['Item', 'Description', 'Qty', 'Length (mm)', 'Finish'],
     'mapping': {'item_code': 'Item', 'description': 'Description', 'qty': 'Qty',
                 'length': 'Length (mm)', 'finish_code': 'Finish'}},
]


def write_csv(path, columns, rows):
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def build_catalogue(rng):
    finish_rows = [
        dict(zip(SCHEMA['finishes'], values)) for values in FINISH_SPECS
    ]
    finish_by_code = {row['finish_code']: row for row in finish_rows}
    finish_codes = list(finish_by_code)

    vendor_rows = [
        dict(zip(SCHEMA['vendors'], values)) for values in VENDOR_SPECS
    ]
    vendors_by_category = defaultdict(list)
    for row in vendor_rows:
        vendors_by_category[row['category']].append(row['vendor_code'])
    vendor_category = {row['vendor_code']: row['category'] for row in vendor_rows}

    role_specs = [
        ('Mullion', 4, 2.5, 6.0),
        ('Transom', 4, 1.8, 4.5),
        ('Pressure Plate', 3, 0.8, 2.2),
        ('Cover Cap', 4, 0.5, 1.2),
        ('Window Frame', 5, 1.0, 3.0),
    ]
    profile_rows = []
    profile_meta = {}
    die_no = 0
    for system in SYSTEMS:
        short = system.replace(' (Demo)', '')
        for role, count, weight_lo, weight_hi in role_specs:
            for _ in range(count):
                die_no += 1
                code = f'FK-DIE-{die_no:03d}'
                width = rng.randint(40, 180)
                depth = rng.randint(30, 160)
                allowed = sorted(rng.sample(finish_codes, rng.randint(1, 4)))
                ext_vendor = rng.choice(vendors_by_category['extrusion'])
                pow_vendor = rng.choice(vendors_by_category['powder_coating'])
                profile_rows.append({
                    'die_no': code,
                    'description': f'{short} {role} {width}x{depth} (Demo)',
                    'system_name': system,
                    'weight_kg_per_m': f'{rng.uniform(weight_lo, weight_hi):.2f}',
                    'std_length_mm': str(rng.choice([6000, 6500])),
                    'area_m2_per_m': f'{width * depth / 1_000_000:.4f}',
                    'allowed_finishes': '|'.join(allowed),
                    'vendor_default': ext_vendor,
                    'notes': FAKE_NOTE,
                })
                profile_meta[code] = {
                    'allowed_finishes': allowed,
                    'vendor_default': ext_vendor,
                    'powder_vendor': pow_vendor,
                }

    gasket_rows = []
    gasket_meta = {}
    gasket_types = ['Glazing', 'Wedge', 'Compression']
    gasket_sizes = ['4 mm', '6 mm', '8 mm', '10 mm', '12 mm']
    for idx in range(1, 26):
        code = f'FK-GSK-{idx:03d}'
        gtype = gasket_types[(idx - 1) % len(gasket_types)]
        gasket_rows.append({
            'item_code': code,
            'description': f'EPDM {gtype} Gasket {rng.choice(gasket_sizes)} (Demo)',
            'system_name': rng.choice(SYSTEMS),
            'material': 'EPDM',
            'unit': 'm',
            'std_length_m': str(rng.choice([50, 100, 150])),
        })
        gasket_meta[code] = rng.choice(vendors_by_category['gasket'])

    thermal_rows = []
    thermal_meta = {}
    for idx, width in enumerate([14, 16, 18, 20, 22, 24, 26, 28, 30, 34], start=1):
        code = f'FK-THB-{idx:03d}'
        thermal_rows.append({
            'item_code': code,
            'description': f'PA66-GF25 Thermal Break {width} mm (Demo)',
            'system_name': rng.choice(SYSTEMS),
            'material': 'PA66-GF25',
            'width_mm': str(width),
            'std_length_mm': str(rng.choice([6000, 6500])),
        })
        thermal_meta[code] = rng.choice(vendors_by_category['thermal_break'])

    rate_rows = []
    rate_lookup = {}
    valid_from, valid_to = '2026-01-01', '2026-12-31'

    def add_rate(vendor, item, finish, rate, unit):
        key = (vendor, item, finish)
        if key in rate_lookup:
            return
        rate_lookup[key] = rate
        rate_rows.append({
            'vendor_code': vendor,
            'item_code': item,
            'finish_code': finish,
            'rate_inr': f'{rate:.2f}',
            'unit': unit,
            'valid_from': valid_from,
            'valid_to': valid_to,
        })

    for row in profile_rows:
        code = row['die_no']
        meta = profile_meta[code]
        for finish in meta['allowed_finishes']:
            ftype = finish_by_code[finish]['type']
            factor = 1.35 if 'WG' in finish else (1.25 if ftype == 'anodised' else 1.0)
            base = rng.uniform(260, 340)
            add_rate(meta['vendor_default'], code, finish, round(base * factor, 2), 'kg')
            if ftype == 'powder':
                coat_factor = 1.2 if 'WG' in finish else 1.0
                add_rate(meta['powder_vendor'], code, finish,
                         round(rng.uniform(45, 85) * coat_factor, 2), 'kg')

    for row in gasket_rows:
        add_rate(gasket_meta[row['item_code']], row['item_code'], '',
                 round(rng.uniform(18, 42), 2), 'm')
    for row in thermal_rows:
        add_rate(thermal_meta[row['item_code']], row['item_code'], '',
                 round(rng.uniform(38, 72), 2), 'm')

    return {
        'finishes': finish_rows,
        'vendors': vendor_rows,
        'profiles': profile_rows,
        'gaskets': gasket_rows,
        'thermal_breaks': thermal_rows,
        'vendor_rates': rate_rows,
        'rate_lookup': rate_lookup,
        'finish_by_code': finish_by_code,
        'vendor_category': vendor_category,
        'profile_meta': profile_meta,
        'gasket_meta': gasket_meta,
        'thermal_meta': thermal_meta,
    }


def build_orders(rng, cat):
    client_rows = []
    client_lines = []
    for project_idx, line_count in enumerate(PROJECT_LINE_COUNTS, start=1):
        project_ref = f'FK-PROJ-{project_idx:02d}'
        po_no = f'FK-CPO-{project_idx:03d}'
        fabricator = FABRICATORS[(project_idx - 1) % len(FABRICATORS)]
        po_date = (date(2026, 2, 1) + timedelta(days=(project_idx - 1) * 12)).isoformat()
        for line_no in range(1, line_count + 1):
            pick = rng.random()
            if pick < 0.70:
                item = rng.choice(cat['profiles'])['die_no']
                meta = cat['profile_meta'][item]
                finish = rng.choice(meta['allowed_finishes'])
                vendor = meta['vendor_default']
                length_mm = rng.choice(CUT_LENGTHS)
                qty = rng.randint(2, 120)
            elif pick < 0.88:
                item = rng.choice(cat['gaskets'])['item_code']
                finish = ''
                vendor = cat['gasket_meta'][item]
                length_mm = rng.choice(GASKET_LENGTHS)
                qty = rng.randint(5, 200)
            else:
                item = rng.choice(cat['thermal_breaks'])['item_code']
                finish = ''
                vendor = cat['thermal_meta'][item]
                length_mm = rng.choice(TB_LENGTHS)
                qty = rng.randint(5, 150)
            base_rate = cat['rate_lookup'][(vendor, item, finish)]
            row = {
                'po_no': po_no,
                'date': po_date,
                'fabricator': fabricator,
                'project_ref': project_ref,
                'item_code': item,
                'finish_code': finish,
                'qty': str(qty),
                'length_mm': str(length_mm),
                'unit': 'm' if item in cat['gasket_meta'] else 'pcs',
                'rate_inr': f'{round(base_rate * rng.uniform(1.15, 1.35), 2):.2f}',
                'gst_pct': '18',
            }
            client_rows.append(row)
            client_lines.append({
                'po_no': po_no,
                'line_no': line_no,
                'project_ref': project_ref,
                'date': po_date,
                'item_code': item,
                'finish_code': finish,
                'qty': qty,
                'length_mm': length_mm,
            })

    revision_target = next(line for line in client_lines
                           if line['po_no'] == 'FK-CPO-006' and line['line_no'] == 3)
    old_qty = revision_target['qty']
    new_qty = old_qty + 10
    revision_target['qty'] = new_qty
    client_rows[client_lines.index(revision_target)]['qty'] = str(new_qty)
    po_revisions = [{
        'revision_ref': 'FK-REV-001',
        'client_po_no': 'FK-CPO-006',
        'project_ref': 'FK-PROJ-06',
        'revision_no': 1,
        'date': '2026-07-15',
        'reason': 'FAKE demo revision - quantity increased after drawing approval',
        'applied_to_client_pos_csv': True,
        'changes': [{
            'client_line_no': 3,
            'field': 'qty',
            'old_value': old_qty,
            'new_value': new_qty,
        }],
    }]

    vendor_line_specs = []
    for line in client_lines:
        item = line['item_code']
        finish = line['finish_code']
        if item in cat['profile_meta']:
            meta = cat['profile_meta'][item]
            ext_vendor = meta['vendor_default']
            vendor_line_specs.append({
                'vendor': ext_vendor,
                'client_ref': line,
                'rate': cat['rate_lookup'][(ext_vendor, item, finish)],
            })
            if cat['finish_by_code'][finish]['type'] == 'powder':
                pow_vendor = meta['powder_vendor']
                vendor_line_specs.append({
                    'vendor': pow_vendor,
                    'client_ref': line,
                    'rate': cat['rate_lookup'][(pow_vendor, item, finish)],
                })
        elif item in cat['gasket_meta']:
            vendor = cat['gasket_meta'][item]
            vendor_line_specs.append({
                'vendor': vendor,
                'client_ref': line,
                'rate': cat['rate_lookup'][(vendor, item, '')],
            })
        else:
            vendor = cat['thermal_meta'][item]
            vendor_line_specs.append({
                'vendor': vendor,
                'client_ref': line,
                'rate': cat['rate_lookup'][(vendor, item, '')],
            })

    grouped = defaultdict(list)
    for spec in vendor_line_specs:
        grouped[(spec['client_ref']['project_ref'], spec['vendor'])].append(spec)

    vendor_rows = []
    traceability = []
    vendor_po_no_by_group = {}
    for seq, key in enumerate(sorted(grouped), start=1):
        project_ref, vendor = key
        po_no = f'FK-VPO-{seq:03d}'
        vendor_po_no_by_group[key] = po_no
        po_date = (date.fromisoformat(grouped[key][0]['client_ref']['date'])
                   + timedelta(days=1)).isoformat()
        for line_no, spec in enumerate(grouped[key], start=1):
            line = spec['client_ref']
            vendor_rows.append({
                'po_no': po_no,
                'date': po_date,
                'vendor': vendor,
                'project_ref': project_ref,
                'item_code': line['item_code'],
                'finish_code': line['finish_code'],
                'qty': str(line['qty']),
                'length_mm': str(line['length_mm']),
                'rate_inr': f'{spec["rate"]:.2f}',
                'gst_pct': '18',
            })
            traceability.append({
                'vendor_po_no': po_no,
                'vendor_line_no': line_no,
                'vendor': vendor,
                'category': cat['vendor_category'][vendor],
                'client_po_no': line['po_no'],
                'client_line_no': line['line_no'],
                'project_ref': project_ref,
                'item_code': line['item_code'],
                'finish_code': line['finish_code'],
                'qty': line['qty'],
                'length_mm': line['length_mm'],
                'rate_inr': spec['rate'],
            })

    partial_deliveries = []
    for idx, project_ref in enumerate(['FK-PROJ-03', 'FK-PROJ-07'], start=1):
        key = (project_ref, sorted(v for (p, v) in grouped if p == project_ref)[0])
        entry = next(t for t in traceability if t['vendor_po_no'] == vendor_po_no_by_group[key])
        delivered = max(1, int(entry['qty'] * 0.6))
        partial_deliveries.append({
            'delivery_ref': f'FK-DN-{idx:03d}',
            'date': '2026-09-10' if idx == 1 else '2026-10-05',
            'status': 'partial',
            'vendor_po_no': entry['vendor_po_no'],
            'vendor_line_no': entry['vendor_line_no'],
            'vendor': entry['vendor'],
            'client_po_no': entry['client_po_no'],
            'client_line_no': entry['client_line_no'],
            'project_ref': project_ref,
            'item_code': entry['item_code'],
            'finish_code': entry['finish_code'],
            'ordered_qty': entry['qty'],
            'delivered_qty': delivered,
            'balance_qty': entry['qty'] - delivered,
            'note': 'FAKE deliberate partial delivery',
        })

    return client_rows, vendor_rows, {
        'fake': True,
        'warning': 'FAKE demo data only. Never mix with real business data.',
        'generated_by': 'backend/scripts/generate_fake_data.py',
        'systems': SYSTEMS,
        'traceability': traceability,
        'partial_deliveries': partial_deliveries,
        'po_revisions': po_revisions,
    }


def detect_mto_problems(lines, cat):
    profiles = cat['profiles'].values() if isinstance(cat['profiles'], dict) else cat['profiles']
    gaskets = cat['gaskets'].values() if isinstance(cat['gaskets'], dict) else cat['gaskets']
    thermals = (cat['thermal_breaks'].values() if isinstance(cat['thermal_breaks'], dict)
                else cat['thermal_breaks'])
    item_codes = ({row['die_no'] for row in profiles}
                  | {row['item_code'] for row in gaskets}
                  | {row['item_code'] for row in thermals})
    profile_codes = {row['die_no'] for row in profiles}
    seen = {}
    issues = []
    for line in lines:
        row = line['row']
        item = line['item_code']
        if item not in item_codes:
            close = difflib.get_close_matches(item, sorted(item_codes), n=1, cutoff=0.9)
            is_typo = bool(close) and sum(a != b for a, b in zip(item, close[0])) <= 2 \
                and len(item) == len(close[0])
            issues.append({
                'row': row,
                'type': 'typo_item_code' if is_typo else 'unknown_item_code',
                'field': 'item_code',
                'value': item,
                'suggestion': close[0] if is_typo else None,
            })
        elif item in profile_codes and not line['finish_code']:
            issues.append({
                'row': row,
                'type': 'missing_finish',
                'field': 'finish_code',
                'value': '',
                'suggestion': 'Choose a finish_code from finishes.csv',
            })
        if line['length_unit'] == 'unknown' or line['length_mm'] is None:
            issues.append({
                'row': row,
                'type': 'ambiguous_unit',
                'field': 'length',
                'value': line['raw_length'],
                'suggestion': 'State the unit explicitly (mm or m)',
            })
        key = (item, line['finish_code'], line['qty'], line['raw_length'])
        if key in seen:
            issues.append({
                'row': row,
                'type': 'duplicate_line',
                'field': 'line',
                'value': item,
                'suggestion': f'Already present on row {seen[key]}',
            })
        else:
            seen[key] = row
    return issues


def build_mto_lines(rng, spec, cat):
    profile_rows = cat['profiles']
    gasket_rows = cat['gaskets']
    thermal_rows = cat['thermal_breaks']
    lines = []
    used_keys = set()
    for _ in range(spec['count']):
        while True:
            pick = rng.random()
            if pick < 0.75:
                profile = rng.choice(profile_rows)
                item = profile['die_no']
                description = profile['description']
                finish = rng.choice(cat['profile_meta'][item]['allowed_finishes'])
                length_mm = rng.choice(CUT_LENGTHS)
            elif pick < 0.90:
                gasket = rng.choice(gasket_rows)
                item = gasket['item_code']
                description = gasket['description']
                finish = ''
                length_mm = rng.choice(GASKET_LENGTHS)
            else:
                thermal = rng.choice(thermal_rows)
                item = thermal['item_code']
                description = thermal['description']
                finish = ''
                length_mm = rng.choice(TB_LENGTHS)
            qty = rng.randint(2, 90)
            key = (item, finish, qty, length_mm)
            if key not in used_keys:
                used_keys.add(key)
                break
        if spec.get('mixed_units') and rng.random() < 0.35:
            raw_length = f'{length_mm / 1000:.1f} m'
            length_unit = 'm'
        else:
            raw_length = str(length_mm)
            length_unit = 'mm'
        lines.append({
            'item_code': item,
            'description': description,
            'qty': qty,
            'length_mm': length_mm,
            'raw_length': raw_length,
            'length_unit': length_unit,
            'finish_code': finish,
            'status': 'ok',
            'problem': None,
        })

    problem = spec['problem']
    if problem == 'unknown_item_code':
        line = next(l for l in lines if l['item_code'] in cat['profile_meta'])
        line['item_code'] = 'FK-DIE-999'
        line['description'] = 'FAKE unknown item (Demo)'
        line['status'] = 'needs_review'
        line['problem'] = problem
    elif problem == 'typo_item_code':
        line = next(l for l in lines if l['item_code'] in cat['profile_meta'])
        line['item_code'] = 'FK-DIE-0O1'
        line['description'] = 'FAKE typo in die code (Demo)'
        line['status'] = 'needs_review'
        line['problem'] = problem
    elif problem == 'missing_finish':
        line = next(l for l in lines if l['item_code'] in cat['profile_meta'])
        line['finish_code'] = ''
        line['status'] = 'needs_review'
        line['problem'] = problem
    elif problem == 'ambiguous_unit':
        line = next(l for l in lines if l['item_code'] in cat['profile_meta'])
        line['length_mm'] = None
        line['raw_length'] = f'{rng.choice(CUT_LENGTHS) / 1000:.1f}'
        line['length_unit'] = 'unknown'
        line['status'] = 'needs_review'
        line['problem'] = problem
    elif problem == 'duplicate_line':
        source = lines[3]
        lines[8] = dict(source)
        lines[8]['status'] = 'needs_review'
        lines[8]['problem'] = problem

    return lines


def line_to_raw(line, spec):
    mapping = spec['mapping']
    raw = {}
    for field, header in mapping.items():
        if field == 'item_code':
            raw[header] = line['item_code']
        elif field == 'description':
            raw[header] = line['description']
        elif field == 'qty':
            raw[header] = str(line['qty'])
        elif field == 'length':
            raw[header] = line['raw_length']
        elif field == 'finish_code':
            raw[header] = line['finish_code']
        elif field == 'section_no':
            raw[header] = f'S-{line["row"]:02d}'
        elif field == 'remarks':
            raw[header] = FAKE_NOTE
    return raw


def fixed_workbook():
    from openpyxl import Workbook
    wb = Workbook()
    wb.properties.created = datetime(2026, 1, 1)
    wb.properties.modified = datetime(2026, 1, 1)
    return wb


def write_clean_xlsx(path, spec, lines):
    wb = fixed_workbook()
    ws = wb.active
    ws.title = spec['sheet']
    ws.append(spec['headers'])
    for line in lines:
        line['row'] = ws.max_row + 1
        raw = line_to_raw(line, spec)
        ws.append([raw.get(header, '') for header in spec['headers']])
    ws.freeze_panes = 'A2'
    wb.save(path)


def write_messy_xlsx(path, spec, lines):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = fixed_workbook()
    ws = wb.active
    ws.title = spec['sheet']
    last_col = get_column_letter(len(spec['headers']))

    if spec['sheet'] == 'MTO':
        ws.merge_cells(f'A1:{last_col}1')
        ws['A1'] = f'FAKE MTO - {spec["name"]} (Demo)'
        ws['A1'].font = Font(bold=True, size=14)
        ws.merge_cells(f'A2:{last_col}2')
        ws['A2'] = 'FAKE example only. No real client data or prices.'
        ws['A3'] = ''
        ws['A4'] = 'Drawing Ref: FK-DWG-D-01 (Demo)'
        header_row = 5
    else:
        cover = wb.create_sheet('Cover', 0)
        cover.merge_cells('A1:D1')
        cover['A1'] = f'FAKE MTO - {spec["name"]} (Demo)'
        cover['A1'].font = Font(bold=True, size=14)
        cover['A2'] = 'FAKE example only. See sheet "MTO Data" for the take-off.'
        ws.merge_cells(f'A1:{last_col}1')
        ws['A1'] = f'FAKE MTO - {spec["name"]} (Demo)'
        ws['A1'].font = Font(bold=True, size=14)
        ws.merge_cells(f'A2:{last_col}2')
        ws['A2'] = 'FAKE example only. Mixed units (mm / m) on purpose.'
        ws['A3'] = ''
        header_row = 4

    for col, header in enumerate(spec['headers'], start=1):
        cell = ws.cell(row=header_row, column=col, value=header)
        cell.fill = PatternFill('solid', fgColor='D9E1F2')
        cell.font = Font(bold=True)
        cell.alignment = Alignment(vertical='center')

    row = header_row + 1
    for idx, line in enumerate(lines, start=1):
        if idx > 1 and idx % 4 == 1:
            ws.cell(row=row, column=1, value='')
            row += 1
        if idx == 7:
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=len(spec['headers']))
            ws.cell(row=row, column=1, value='NOTE: verify cut lengths before ordering (FAKE note)')
            row += 1
        line['row'] = row
        raw = line_to_raw(line, spec)
        for col, header in enumerate(spec['headers'], start=1):
            ws.cell(row=row, column=col, value=raw.get(header, ''))
        row += 1

    ws.cell(row=row + 1, column=1, value=f'End of FAKE MTO - {len(lines)} lines')
    for col in range(1, len(spec['headers']) + 1):
        ws.column_dimensions[get_column_letter(col)].width = 28
    wb.save(path)


def write_table_pdf(path, spec, lines):
    from reportlab import rl_config
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

    rl_config.invariant = 1
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(path), pagesize=A4, title=f'FAKE MTO {spec["name"]}',
                            author='FacadeFlow FAKE demo generator')
    story = [
        Paragraph(f'FAKE Material Take-Off - {spec["name"]} (Demo)', styles['Title']),
        Paragraph('Generated example only. No real client data or prices.', styles['Normal']),
        Spacer(1, 12),
    ]
    data = [spec['headers']]
    for line in lines:
        raw = line_to_raw(line, spec)
        data.append([raw.get(header, '') for header in spec['headers']])
    table = Table(data, repeatRows=1, hAlign='LEFT')
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1F3864')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.4, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F2F5FA')]),
    ]))
    story.append(table)
    doc.build(story)
    for idx, line in enumerate(lines, start=2):
        line['row'] = idx


def load_font(size):
    from PIL import ImageFont
    for candidate in [
        'C:/Windows/Fonts/arial.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
        '/Library/Fonts/Arial.ttf',
    ]:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def write_scanned_mto(pdf_path, png_path, spec, lines, rng):
    from PIL import Image, ImageDraw, ImageFilter

    width, height = 1240, 1754
    img = Image.new('RGB', (width, height), 'white')
    draw = ImageDraw.Draw(img)
    title_font = load_font(26)
    body_font = load_font(17)
    header_font = load_font(18)

    draw.text((70, 60), f'FAKE MTO - {spec["name"]} (Demo)', fill='black', font=title_font)
    draw.text((70, 105), 'Scanned-style FAKE example. No real client data or prices.',
              fill='#333333', font=body_font)

    col_widths = [190, 420, 100, 170, 190]
    x0, y0 = 70, 180
    row_height = 56
    total_width = sum(col_widths)
    headers = spec['headers']

    draw.rectangle([x0, y0, x0 + total_width, y0 + row_height], fill='#E8EDF5', outline='#444444')
    x = x0
    for header, cw in zip(headers, col_widths):
        draw.text((x + 8, y0 + 16), header, fill='black', font=header_font)
        x += cw

    for idx, line in enumerate(lines, start=1):
        line['row'] = idx + 1
        y = y0 + idx * row_height
        raw = line_to_raw(line, spec)
        values = [str(raw.get(header, ''))[:34] for header in headers]
        draw.rectangle([x0, y, x0 + total_width, y + row_height], outline='#666666')
        x = x0
        for value, cw in zip(values, col_widths):
            draw.text((x + 8, y + 18), value, fill='#111111', font=body_font)
            x += cw
        draw.line([(x0, y), (x0 + total_width, y)], fill='#666666')

    x = x0
    for cw in col_widths:
        draw.line([(x, y0), (x, y0 + (len(lines) + 1) * row_height)], fill='#666666')
        x += cw
    draw.line([(x0 + total_width, y0), (x0 + total_width, y0 + (len(lines) + 1) * row_height)],
              fill='#666666')

    noise_pixels = int(width * height * 0.004)
    for _ in range(noise_pixels):
        px = rng.randrange(width)
        py = rng.randrange(height)
        shade = rng.randint(120, 235)
        img.putpixel((px, py), (shade, shade, shade))
    img = img.filter(ImageFilter.GaussianBlur(0.3))
    img.save(png_path)
    img.save(pdf_path, 'PDF', resolution=150.0)


def generate_mtos(out_dir, rng, cat):
    mto_root = out_dir / 'mto'
    expected_root = mto_root / 'expected'
    for sub in ('clean', 'messy', 'pdf', 'scanned', 'expected'):
        (mto_root / sub).mkdir(parents=True, exist_ok=True)

    total_lines = 0
    total_problems = 0
    for spec in MTO_SPECS:
        lines = build_mto_lines(rng, spec, cat)
        ext = 'xlsx' if spec['format'] == 'xlsx' else 'pdf'
        target = mto_root / spec['dir'] / f'{spec["name"]}.{ext}'
        if spec['format'] == 'xlsx':
            if spec['layout'] == 'clean':
                write_clean_xlsx(target, spec, lines)
            else:
                write_messy_xlsx(target, spec, lines)
        elif spec['format'] == 'pdf':
            write_table_pdf(target, spec, lines)
        else:
            write_scanned_mto(target, target.with_suffix('.png'), spec, lines, rng)

        for line in lines:
            line['raw'] = line_to_raw(line, spec)
        detected = detect_mto_problems(lines, cat)
        planted = [p for p in detected if p['type'] == spec['problem']]
        assert len(detected) == (1 if spec['problem'] else 0), (spec['name'], detected)
        assert len(planted) == (1 if spec['problem'] else 0), (spec['name'], planted)

        gold = {
            'fake': True,
            'source_file': f'{spec["dir"]}/{target.name}',
            'companion_file': f'{spec["dir"]}/{target.with_suffix(".png").name}'
            if spec['format'] == 'scanned' else None,
            'format': spec['format'],
            'layout': spec['layout'],
            'sheet': spec.get('sheet'),
            'header_row': spec['header_row'],
            'row_basis': spec['row_basis'],
            'columns': spec['mapping'],
            'lines': lines,
            'problems': detected,
            'total_lines': len(lines),
            'problem_count': len(detected),
        }
        (expected_root / f'{spec["name"]}_expected.json').write_text(
            json.dumps(gold, indent=2) + '\n', encoding='utf-8'
        )
        total_lines += len(lines)
        total_problems += len(detected)
    return total_lines, total_problems


def main(argv=None):
    parser = argparse.ArgumentParser(description='Generate reproducible FAKE demo data')
    parser.add_argument('--seed', type=int, default=42, help='RNG seed (default: 42)')
    parser.add_argument('--out', type=Path, default=DEFAULT_OUT,
                        help='Output root (default: data/examples_FAKE)')
    args = parser.parse_args(argv)
    rng = random.Random(args.seed)
    out = args.out.resolve()

    demo = out / 'demo'
    mto = out / 'mto'
    for target in (demo, mto):
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True)

    cat = build_catalogue(rng)
    client_rows, vendor_rows, manifest = build_orders(rng, cat)
    tables = {
        'profiles': cat['profiles'],
        'gaskets': cat['gaskets'],
        'thermal_breaks': cat['thermal_breaks'],
        'finishes': cat['finishes'],
        'vendors': cat['vendors'],
        'vendor_rates': cat['vendor_rates'],
        'client_pos': client_rows,
        'vendor_pos': vendor_rows,
    }
    for name, rows in tables.items():
        write_csv(demo / f'{name}.csv', SCHEMA[name], rows)

    manifest['seed'] = args.seed
    manifest['counts'] = {name: len(rows) for name, rows in tables.items()}
    (demo / 'traceability.json').write_text(
        json.dumps(manifest, indent=2) + '\n', encoding='utf-8'
    )

    mto_lines, mto_problems = generate_mtos(out, rng, cat)
    manifest['mto'] = {
        'files': len(MTO_SPECS),
        'lines': mto_lines,
        'planted_problems': mto_problems,
        'problem_pct': round(100 * mto_problems / mto_lines, 2),
    }
    (demo / 'traceability.json').write_text(
        json.dumps(manifest, indent=2) + '\n', encoding='utf-8'
    )

    report = validate(demo)
    if report.errors or report.warnings:
        print(report.render())
        raise SystemExit(1)
    print(f'Generated FAKE demo data in {demo} (seed={args.seed})')
    for name, rows in tables.items():
        print(f'  {name}.csv: {len(rows)} rows')
    print(f'  mto/: {len(MTO_SPECS)} files, {mto_lines} lines, '
          f'{mto_problems} planted problems ({manifest["mto"]["problem_pct"]}%)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
