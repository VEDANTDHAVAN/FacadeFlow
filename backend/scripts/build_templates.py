from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / 'data' / 'templates'

HEADER_FILL = PatternFill('solid', fgColor='1F3864')
HEADER_FONT = Font(bold=True, color='FFFFFF')
NOTE_FONT = Font(italic=True, color='595959')

SPECS = {
    'profiles': {
        'columns': ['die_no', 'description', 'system_name', 'weight_kg_per_m',
                    'std_length_mm', 'allowed_finishes', 'vendor_default', 'notes'],
        'instructions': [
            'One row per extrusion die / profile.',
            'die_no: unique die identifier used as item_code in POs and vendor_rates.',
            'weight_kg_per_m: positive number, kg per running metre.',
            'std_length_mm: positive number, standard stock length in mm.',
            'allowed_finishes: pipe-separated finish_code values from finishes.csv, e.g. POW-BLK|ANOD-CLR.',
            'vendor_default: vendor_code from vendors.csv (category = extrusion).',
        ],
        'validations': [
            ('D', 'decimal', 'greaterThan', '0', 'weight_kg_per_m must be > 0'),
            ('E', 'decimal', 'greaterThan', '0', 'std_length_mm must be > 0'),
        ],
    },
    'gaskets': {
        'columns': ['item_code', 'description', 'system_name', 'material', 'unit', 'std_length_m'],
        'instructions': [
            'One row per gasket / seal item.',
            'item_code: unique code used in vendor_rates and POs.',
            'unit: one of m, pcs, roll, kg, sqm.',
            'std_length_m: positive number, standard length in metres.',
        ],
        'validations': [
            ('E', 'list', '"m,pcs,roll,kg,sqm"', None, 'Choose a unit from the list'),
            ('F', 'decimal', 'greaterThan', '0', 'std_length_m must be > 0'),
        ],
    },
    'thermal_breaks': {
        'columns': ['item_code', 'description', 'system_name', 'material', 'width_mm', 'std_length_mm'],
        'instructions': [
            'One row per thermal break / polyamide strip item.',
            'item_code: unique code used in vendor_rates and POs.',
            'width_mm and std_length_mm: positive numbers.',
        ],
        'validations': [
            ('E', 'decimal', 'greaterThan', '0', 'width_mm must be > 0'),
            ('F', 'decimal', 'greaterThan', '0', 'std_length_mm must be > 0'),
        ],
    },
    'finishes': {
        'columns': ['finish_code', 'type', 'ral_or_spec', 'gloss', 'notes'],
        'instructions': [
            'One row per finish available for ordering.',
            'finish_code: unique code, e.g. POW-BLK, ANOD-CLR.',
            'type: powder or anodised.',
            'ral_or_spec: RAL number or anodising specification.',
            'gloss: e.g. matte, satin, gloss (optional).',
        ],
        'validations': [
            ('B', 'list', '"powder,anodised"', None, 'Choose powder or anodised'),
        ],
    },
    'vendors': {
        'columns': ['vendor_code', 'name', 'gstin', 'category', 'city', 'contact_name',
                    'phone', 'email', 'payment_terms', 'lead_time_days'],
        'instructions': [
            'One row per vendor.',
            'vendor_code: unique code referenced by vendor_rates, profiles and vendor_pos.',
            'gstin: 15-character Indian GSTIN (optional for now, warn if blank).',
            'category: extrusion, powder_coating, gasket or thermal_break.',
            'lead_time_days: non-negative integer.',
        ],
        'validations': [
            ('D', 'list', '"extrusion,powder_coating,gasket,thermal_break"', None,
             'Choose a vendor category'),
            ('J', 'whole', 'greaterThanOrEqual', '0', 'lead_time_days must be >= 0'),
        ],
    },
    'vendor_rates': {
        'columns': ['vendor_code', 'item_code', 'finish_code', 'rate_inr', 'unit',
                    'valid_from', 'valid_to'],
        'instructions': [
            'One row per vendor + item + finish rate.',
            'vendor_code must exist in vendors.csv; item_code must exist in profiles.csv, gaskets.csv or thermal_breaks.csv.',
            'finish_code must exist in finishes.csv (blank allowed for non-finished items).',
            'rate_inr: positive number; unit: m, pcs, roll, kg, sqm.',
            'valid_from and valid_to: ISO dates YYYY-MM-DD; valid_to may be blank for open-ended rates.',
        ],
        'validations': [
            ('D', 'decimal', 'greaterThan', '0', 'rate_inr must be > 0'),
            ('E', 'list', '"m,pcs,roll,kg,sqm"', None, 'Choose a unit from the list'),
        ],
    },
    'client_pos': {
        'columns': ['po_no', 'date', 'fabricator', 'project_ref', 'item_code',
                    'finish_code', 'qty', 'length_mm', 'unit', 'rate_inr', 'gst_pct'],
        'instructions': [
            'One row per PO line; repeat po_no for each line of the same PO.',
            'date: ISO date YYYY-MM-DD.',
            'item_code must exist in profiles.csv, gaskets.csv or thermal_breaks.csv.',
            'finish_code must exist in finishes.csv (blank allowed for non-finished items).',
            'qty: positive number; length_mm: positive number; unit: e.g. pcs, kg or m; rate_inr >= 0; gst_pct between 0 and 100.',
        ],
        'validations': [
            ('G', 'whole', 'greaterThan', '0', 'qty must be > 0'),
            ('H', 'decimal', 'greaterThan', '0', 'length_mm must be > 0'),
            ('J', 'decimal', 'greaterThanOrEqual', '0', 'rate_inr must be >= 0'),
            ('K', 'decimal', 'between', '0', '100', 'gst_pct must be between 0 and 100'),
        ],
    },
    'vendor_pos': {
        'columns': ['po_no', 'date', 'vendor', 'project_ref', 'item_code',
                    'finish_code', 'qty', 'length_mm', 'rate_inr', 'gst_pct'],
        'instructions': [
            'One row per PO line; repeat po_no for each line of the same PO.',
            'date: ISO date YYYY-MM-DD.',
            'vendor must be a vendor_code from vendors.csv.',
            'item_code must exist in profiles.csv, gaskets.csv or thermal_breaks.csv.',
            'finish_code must exist in finishes.csv (blank allowed for non-finished items).',
            'qty: positive integer; length_mm: positive number; rate_inr >= 0; gst_pct between 0 and 100.',
        ],
        'validations': [
            ('G', 'whole', 'greaterThan', '0', 'qty must be > 0'),
            ('H', 'decimal', 'greaterThan', '0', 'length_mm must be > 0'),
            ('I', 'decimal', 'greaterThanOrEqual', '0', 'rate_inr must be >= 0'),
            ('J', 'decimal', 'between', '0', '100', 'gst_pct must be between 0 and 100'),
        ],
    },
}


def build_workbook(name, spec):
    wb = Workbook()
    ws = wb.active
    ws.title = name
    ws.append(spec['columns'])
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(vertical='center')
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = f'A1:{get_column_letter(len(spec["columns"]))}1'
    for idx, col in enumerate(spec['columns'], start=1):
        ws.column_dimensions[get_column_letter(idx)].width = max(len(col) + 4, 14)

    for col, dv_type, operator, formula1, formula2, prompt in [
        (*v, None) if len(v) == 5 else v for v in spec['validations']
    ]:
        kwargs = {'type': dv_type, 'formula1': formula1, 'allow_blank': True}
        if dv_type != 'list':
            kwargs['operator'] = operator
        if formula2 is not None:
            kwargs['formula2'] = formula2
        dv = DataValidation(**kwargs)
        dv.error = prompt
        dv.errorTitle = 'Invalid value'
        dv.prompt = prompt
        dv.promptTitle = 'Column rule'
        dv.showErrorMessage = True
        dv.showInputMessage = True
        ws.add_data_validation(dv)
        dv.add(f'{col}2:{col}1000')

    instructions = wb.create_sheet('Instructions')
    instructions.append([f'{name} — blank template'])
    instructions['A1'].font = Font(bold=True, size=14)
    instructions.append([])
    instructions.append(['Instructions'])
    instructions['A3'].font = Font(bold=True)
    for line in spec['instructions']:
        instructions.append([line])
    instructions.append([])
    instructions.append(['Columns (exact names, must match CSV header):'])
    instructions[f'A{instructions.max_row}'].font = Font(bold=True)
    for col in spec['columns']:
        instructions.append([col])
    instructions.append([])
    instructions.append(['Do not enter real client or vendor data in this workbook.'])
    instructions[f'A{instructions.max_row}'].font = NOTE_FONT
    instructions.column_dimensions['A'].width = 110
    return wb


def main():
    TEMPLATES.mkdir(parents=True, exist_ok=True)
    for name, spec in SPECS.items():
        csv_path = TEMPLATES / f'{name}.csv'
        if not csv_path.exists():
            csv_path.write_text(','.join(spec['columns']) + '\n', encoding='utf-8')
        build_workbook(name, spec).save(TEMPLATES / f'{name}.xlsx')
    print(f'Wrote {len(SPECS)} CSV and XLSX templates to {TEMPLATES}')


if __name__ == '__main__':
    main()
