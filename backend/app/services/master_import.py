import csv
import io
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.master import (
    Fabricator, Finish, Gasket, Profile, Project, ServiceItem, System,
    ThermalBreak, Vendor, VendorRate,
)
from app.models.platform import AuditLog

MASTER_TABLES = [
    'systems', 'finishes', 'service_items', 'vendors', 'profiles',
    'gaskets', 'thermal_breaks', 'vendor_rates', 'fabricators', 'projects',
]


@dataclass
class RowError:
    row: int
    field: str
    message: str


@dataclass
class ImportReport:
    table: str
    dry_run: bool
    total_rows: int = 0
    created: int = 0
    updated: int = 0
    errors: list[RowError] = field(default_factory=list)

    @property
    def ok(self):
        return not self.errors

    def to_dict(self):
        return {
            'table': self.table,
            'dry_run': self.dry_run,
            'total_rows': self.total_rows,
            'created': self.created,
            'updated': self.updated,
            'error_count': len(self.errors),
            'errors': [e.__dict__ for e in self.errors],
        }


def _read_csv_bytes(content: bytes) -> list[dict]:
    text = content.decode('utf-8-sig')
    return list(csv.DictReader(io.StringIO(text)))


def _read_xlsx_bytes(content: bytes) -> list[dict]:
    wb = load_workbook(io.BytesIO(content), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    headers = [str(h).strip() if h is not None else '' for h in rows[0]]
    result = []
    for row in rows[1:]:
        if all(v is None or str(v).strip() == '' for v in row):
            continue
        result.append({h: ('' if v is None else str(v).strip()) for h, v in zip(headers, row)})
    return result


def read_upload(filename: str, content: bytes) -> list[dict]:
    name = filename.lower()
    if name.endswith('.csv'):
        return _read_csv_bytes(content)
    if name.endswith('.xlsx'):
        return _read_xlsx_bytes(content)
    raise ValueError('Unsupported file type; use .csv or .xlsx')


def _req(row, field, rownum, errors):
    val = (row.get(field) or '').strip()
    if not val:
        errors.append(RowError(rownum, field, 'required'))
    return val


def _decimal(row, field, rownum, errors, required=True):
    raw = (row.get(field) or '').strip()
    if not raw:
        if required:
            errors.append(RowError(rownum, field, 'required'))
        return None
    try:
        return Decimal(raw)
    except InvalidOperation:
        errors.append(RowError(rownum, field, f'invalid number: {raw}'))
        return None


def _int(row, field, rownum, errors, required=True):
    raw = (row.get(field) or '').strip()
    if not raw:
        if required:
            errors.append(RowError(rownum, field, 'required'))
        return None
    try:
        return int(float(raw))
    except ValueError:
        errors.append(RowError(rownum, field, f'invalid integer: {raw}'))
        return None


def _date(row, field, rownum, errors, required=False):
    raw = (row.get(field) or '').strip()
    if not raw:
        if required:
            errors.append(RowError(rownum, field, 'required'))
        return None
    try:
        return datetime.strptime(raw, '%Y-%m-%d').date()
    except ValueError:
        errors.append(RowError(rownum, field, f'invalid date (YYYY-MM-DD): {raw}'))
        return None


def _json_safe(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


def _audit(db: Session, entity_type: str, entity_id: str, action: str, actor_id, before, after):
    db.add(AuditLog(entity_type=entity_type, entity_id=str(entity_id), action=action,
                    actor_user_id=actor_id, before_json=_json_safe(before), after_json=_json_safe(after)))


def _get_system(db, code, cache):
    if code in cache:
        return cache[code]
    obj = db.scalar(select(System).where(System.system_code == code, System.is_deleted == False))  # noqa: E712
    cache[code] = obj
    return obj


def _get_vendor(db, code, cache):
    if code in cache:
        return cache[code]
    obj = db.scalar(select(Vendor).where(Vendor.vendor_code == code, Vendor.is_deleted == False))  # noqa: E712
    cache[code] = obj
    return obj


def _get_finish(db, code, cache):
    if code in cache:
        return cache[code]
    obj = db.scalar(select(Finish).where(Finish.finish_code == code, Finish.is_deleted == False))  # noqa: E712
    cache[code] = obj
    return obj


def _get_fabricator(db, name, cache):
    if name in cache:
        return cache[name]
    obj = db.scalar(select(Fabricator).where(Fabricator.name == name, Fabricator.is_deleted == False))  # noqa: E712
    cache[name] = obj
    return obj


def import_table(db: Session, table: str, rows: list[dict], *, dry_run: bool = False, actor_id=None) -> ImportReport:
    if table not in MASTER_TABLES:
        raise ValueError(f'Unsupported table: {table}')
    report = ImportReport(table=table, dry_run=dry_run, total_rows=len(rows))
    caches = {'system': {}, 'vendor': {}, 'finish': {}, 'fabricator': {}}
    seen_keys = set()

    for idx, row in enumerate(rows, start=2):
        try:
            if table == 'systems':
                code = _req(row, 'system_code', idx, report.errors)
                name = _req(row, 'name', idx, report.errors)
                if not code or not name or code in seen_keys:
                    if code in seen_keys:
                        report.errors.append(RowError(idx, 'system_code', 'duplicate in file'))
                    continue
                seen_keys.add(code)
                existing = db.scalar(select(System).where(System.system_code == code))
                if existing:
                    before = {'name': existing.name}
                    existing.name = name
                    existing.notes = (row.get('notes') or '').strip() or None
                    existing.is_deleted = False
                    existing.deleted_at = None
                    _audit(db, 'systems', existing.system_id, 'import_update', actor_id, before, {'name': name})
                    report.updated += 1
                else:
                    obj = System(system_code=code, name=name, notes=(row.get('notes') or '').strip() or None)
                    db.add(obj)
                    db.flush()
                    _audit(db, 'systems', obj.system_id, 'import_create', actor_id, None, {'system_code': code})
                    report.created += 1

            elif table == 'finishes':
                code = _req(row, 'finish_code', idx, report.errors)
                ftype = _req(row, 'type', idx, report.errors)
                if ftype and ftype not in ('powder', 'anodised'):
                    report.errors.append(RowError(idx, 'type', "must be 'powder' or 'anodised'"))
                if not code or not ftype or code in seen_keys:
                    if code in seen_keys:
                        report.errors.append(RowError(idx, 'finish_code', 'duplicate in file'))
                    continue
                seen_keys.add(code)
                existing = db.scalar(select(Finish).where(Finish.finish_code == code))
                payload = dict(type=ftype, ral_or_spec=(row.get('ral_or_spec') or '').strip() or None,
                               gloss=(row.get('gloss') or '').strip() or None,
                               notes=(row.get('notes') or '').strip() or None)
                if existing:
                    for k, v in payload.items():
                        setattr(existing, k, v)
                    existing.is_deleted = False
                    existing.deleted_at = None
                    _audit(db, 'finishes', existing.finish_id, 'import_update', actor_id, None, {'finish_code': code})
                    report.updated += 1
                else:
                    obj = Finish(finish_code=code, **payload)
                    db.add(obj)
                    db.flush()
                    _audit(db, 'finishes', obj.finish_id, 'import_create', actor_id, None, {'finish_code': code})
                    report.created += 1

            elif table == 'service_items':
                code = _req(row, 'service_code', idx, report.errors)
                name = _req(row, 'name', idx, report.errors)
                category = _req(row, 'category', idx, report.errors)
                unit = _req(row, 'unit', idx, report.errors)
                if unit and unit not in ('kg', 'm', 'pcs', 'roll', 'sqm'):
                    report.errors.append(RowError(idx, 'unit', 'invalid unit'))
                if not code or not name or not category or not unit or code in seen_keys:
                    if code in seen_keys:
                        report.errors.append(RowError(idx, 'service_code', 'duplicate in file'))
                    continue
                seen_keys.add(code)
                existing = db.scalar(select(ServiceItem).where(ServiceItem.service_code == code))
                payload = dict(name=name, category=category, unit=unit,
                               is_active=(row.get('is_active') or 'true').strip().lower() not in ('false', '0', 'no'),
                               notes=(row.get('notes') or '').strip() or None)
                if existing:
                    for k, v in payload.items():
                        setattr(existing, k, v)
                    existing.is_deleted = False
                    existing.deleted_at = None
                    report.updated += 1
                else:
                    db.add(ServiceItem(service_code=code, **payload))
                    report.created += 1

            elif table == 'vendors':
                code = _req(row, 'vendor_code', idx, report.errors)
                name = _req(row, 'name', idx, report.errors)
                category = _req(row, 'category', idx, report.errors)
                if category and category not in ('extrusion', 'powder_coating', 'gasket', 'thermal_break'):
                    report.errors.append(RowError(idx, 'category', 'invalid category'))
                lead = _int(row, 'lead_time_days', idx, report.errors, required=False)
                if not code or not name or not category or code in seen_keys:
                    if code in seen_keys:
                        report.errors.append(RowError(idx, 'vendor_code', 'duplicate in file'))
                    continue
                seen_keys.add(code)
                existing = db.scalar(select(Vendor).where(Vendor.vendor_code == code))
                payload = dict(name=name, gstin=(row.get('gstin') or '').strip() or None, category=category,
                               city=(row.get('city') or '').strip() or None,
                               contact_name=(row.get('contact_name') or '').strip() or None,
                               phone=(row.get('phone') or '').strip() or None,
                               email=(row.get('email') or '').strip() or None,
                               payment_terms=(row.get('payment_terms') or '').strip() or None,
                               lead_time_days=lead)
                if existing:
                    for k, v in payload.items():
                        setattr(existing, k, v)
                    existing.is_deleted = False
                    existing.deleted_at = None
                    report.updated += 1
                else:
                    db.add(Vendor(vendor_code=code, **payload))
                    report.created += 1

            elif table == 'profiles':
                die_no = _req(row, 'die_no', idx, report.errors)
                system_code = (row.get('system_name') or row.get('system_code') or '').strip()
                if not system_code:
                    report.errors.append(RowError(idx, 'system_name', 'required'))
                weight = _decimal(row, 'weight_kg_per_m', idx, report.errors)
                std_len = _int(row, 'std_length_mm', idx, report.errors)
                area_m2 = _decimal(row, 'area_m2_per_m', idx, report.errors, required=False)
                if not die_no or not system_code or weight is None or std_len is None:
                    continue
                if die_no in seen_keys:
                    report.errors.append(RowError(idx, 'die_no', 'duplicate in file'))
                    continue
                seen_keys.add(die_no)
                system = _get_system(db, system_code, caches['system'])
                if not system:
                    report.errors.append(RowError(idx, 'system_name', f'unknown system: {system_code}'))
                    continue
                vendor_default = None
                vcode = (row.get('vendor_default') or '').strip()
                if vcode:
                    vendor_default = _get_vendor(db, vcode, caches['vendor'])
                    if not vendor_default:
                        report.errors.append(RowError(idx, 'vendor_default', f'unknown vendor: {vcode}'))
                        continue
                finish_codes = [c.strip() for c in (row.get('allowed_finishes') or '').split('|') if c.strip()]
                finishes = []
                bad_finish = False
                for fc in finish_codes:
                    fin = _get_finish(db, fc, caches['finish'])
                    if not fin:
                        report.errors.append(RowError(idx, 'allowed_finishes', f'unknown finish: {fc}'))
                        bad_finish = True
                        break
                    finishes.append(fin)
                if bad_finish:
                    continue
                existing = db.scalar(select(Profile).where(Profile.die_no == die_no))
                payload = dict(description=(row.get('description') or '').strip() or None,
                               system_id=system.system_id, weight_kg_per_m=weight, std_length_mm=std_len,
                               area_m2_per_m=area_m2,
                               vendor_default_id=vendor_default.vendor_id if vendor_default else None,
                               notes=(row.get('notes') or '').strip() or None)
                if existing:
                    for k, v in payload.items():
                        setattr(existing, k, v)
                    existing.allowed_finishes = finishes
                    existing.is_deleted = False
                    existing.deleted_at = None
                    report.updated += 1
                else:
                    obj = Profile(die_no=die_no, **payload)
                    obj.allowed_finishes = finishes
                    db.add(obj)
                    report.created += 1

            elif table == 'gaskets':
                code = _req(row, 'item_code', idx, report.errors)
                system_code = (row.get('system_name') or row.get('system_code') or '').strip()
                if not system_code:
                    report.errors.append(RowError(idx, 'system_name', 'required'))
                unit = _req(row, 'unit', idx, report.errors)
                std_len = _decimal(row, 'std_length_m', idx, report.errors)
                if not code or not system_code or not unit or std_len is None:
                    continue
                if code in seen_keys:
                    report.errors.append(RowError(idx, 'item_code', 'duplicate in file'))
                    continue
                seen_keys.add(code)
                system = _get_system(db, system_code, caches['system'])
                if not system:
                    report.errors.append(RowError(idx, 'system_name', f'unknown system: {system_code}'))
                    continue
                existing = db.scalar(select(Gasket).where(Gasket.item_code == code))
                payload = dict(description=(row.get('description') or '').strip() or None,
                               system_id=system.system_id, material=(row.get('material') or '').strip() or None,
                               unit=unit, std_length_m=std_len)
                if existing:
                    for k, v in payload.items():
                        setattr(existing, k, v)
                    existing.is_deleted = False
                    existing.deleted_at = None
                    report.updated += 1
                else:
                    db.add(Gasket(item_code=code, **payload))
                    report.created += 1

            elif table == 'thermal_breaks':
                code = _req(row, 'item_code', idx, report.errors)
                system_code = _req(row, 'system_name', idx, report.errors)
                width = _decimal(row, 'width_mm', idx, report.errors)
                std_len = _int(row, 'std_length_mm', idx, report.errors)
                if not code or not system_code or width is None or std_len is None:
                    continue
                if code in seen_keys:
                    report.errors.append(RowError(idx, 'item_code', 'duplicate in file'))
                    continue
                seen_keys.add(code)
                system = _get_system(db, system_code, caches['system'])
                if not system:
                    report.errors.append(RowError(idx, 'system_name', f'unknown system: {system_code}'))
                    continue
                existing = db.scalar(select(ThermalBreak).where(ThermalBreak.item_code == code))
                payload = dict(description=(row.get('description') or '').strip() or None,
                               system_id=system.system_id, material=(row.get('material') or '').strip() or None,
                               width_mm=width, std_length_mm=std_len)
                if existing:
                    for k, v in payload.items():
                        setattr(existing, k, v)
                    existing.is_deleted = False
                    existing.deleted_at = None
                    report.updated += 1
                else:
                    db.add(ThermalBreak(item_code=code, **payload))
                    report.created += 1

            elif table == 'vendor_rates':
                vcode = _req(row, 'vendor_code', idx, report.errors)
                icode = _req(row, 'item_code', idx, report.errors)
                rate = _decimal(row, 'rate_inr', idx, report.errors)
                unit = _req(row, 'unit', idx, report.errors)
                valid_from = _date(row, 'valid_from', idx, report.errors, required=True)
                valid_to = _date(row, 'valid_to', idx, report.errors, required=False)
                if not vcode or not icode or rate is None or not unit or valid_from is None:
                    continue
                vendor = _get_vendor(db, vcode, caches['vendor'])
                if not vendor:
                    report.errors.append(RowError(idx, 'vendor_code', f'unknown vendor: {vcode}'))
                    continue
                finish_code = (row.get('finish_code') or '').strip()
                finish = None
                if finish_code:
                    finish = _get_finish(db, finish_code, caches['finish'])
                    if not finish:
                        report.errors.append(RowError(idx, 'finish_code', f'unknown finish: {finish_code}'))
                        continue
                # resolve item kind
                item_kind = None
                item_ref_id = None
                profile = db.scalar(select(Profile).where(Profile.die_no == icode))
                gasket = None if profile else db.scalar(select(Gasket).where(Gasket.item_code == icode))
                thermal = None if (profile or gasket) else db.scalar(select(ThermalBreak).where(ThermalBreak.item_code == icode))
                service = None if (profile or gasket or thermal) else db.scalar(select(ServiceItem).where(ServiceItem.service_code == icode))
                if profile:
                    item_kind, item_ref_id = 'profile', profile.profile_id
                elif gasket:
                    item_kind, item_ref_id = 'gasket', gasket.gasket_id
                elif thermal:
                    item_kind, item_ref_id = 'thermal_break', thermal.thermal_break_id
                elif service:
                    item_kind, item_ref_id = 'service', service.service_item_id
                else:
                    report.errors.append(RowError(idx, 'item_code', f'unknown item: {icode}'))
                    continue
                dedupe = (vcode, icode, finish_code, str(valid_from))
                if dedupe in seen_keys:
                    report.errors.append(RowError(idx, 'item_code', 'duplicate rate row in file'))
                    continue
                seen_keys.add(dedupe)
                existing = db.scalar(select(VendorRate).where(
                    VendorRate.vendor_id == vendor.vendor_id,
                    VendorRate.item_code == icode,
                    VendorRate.finish_id == (finish.finish_id if finish else None),
                    VendorRate.valid_from == valid_from,
                ))
                payload = dict(item_kind=item_kind, item_ref_id=item_ref_id,
                               service_item_id=item_ref_id if item_kind == 'service' else None,
                               finish_id=finish.finish_id if finish else None,
                               rate_inr=rate, unit=unit, valid_from=valid_from, valid_to=valid_to,
                               is_deleted=False, deleted_at=None)
                if existing:
                    for k, v in payload.items():
                        setattr(existing, k, v)
                    report.updated += 1
                else:
                    db.add(VendorRate(vendor_id=vendor.vendor_id, item_code=icode, **payload))
                    report.created += 1

            elif table == 'fabricators':
                name = _req(row, 'name', idx, report.errors)
                if not name or name in seen_keys:
                    if name in seen_keys:
                        report.errors.append(RowError(idx, 'name', 'duplicate in file'))
                    continue
                seen_keys.add(name)
                existing = db.scalar(select(Fabricator).where(Fabricator.name == name))
                payload = dict(gstin=(row.get('gstin') or '').strip() or None,
                               city=(row.get('city') or '').strip() or None,
                               contact_name=(row.get('contact_name') or '').strip() or None,
                               phone=(row.get('phone') or '').strip() or None,
                               email=(row.get('email') or '').strip() or None)
                if existing:
                    for k, v in payload.items():
                        setattr(existing, k, v)
                    existing.is_deleted = False
                    existing.deleted_at = None
                    report.updated += 1
                else:
                    db.add(Fabricator(name=name, **payload))
                    report.created += 1

            elif table == 'projects':
                ref = _req(row, 'project_ref', idx, report.errors)
                name = _req(row, 'name', idx, report.errors)
                if not ref or not name or ref in seen_keys:
                    if ref in seen_keys:
                        report.errors.append(RowError(idx, 'project_ref', 'duplicate in file'))
                    continue
                seen_keys.add(ref)
                fab_name = (row.get('fabricator_name') or '').strip()
                fabricator = None
                if fab_name:
                    fabricator = _get_fabricator(db, fab_name, caches['fabricator'])
                    if not fabricator:
                        report.errors.append(RowError(idx, 'fabricator_name', f'unknown fabricator: {fab_name}'))
                        continue
                existing = db.scalar(select(Project).where(Project.project_ref == ref))
                payload = dict(name=name, fabricator_id=fabricator.fabricator_id if fabricator else None,
                               status=(row.get('status') or 'active').strip() or 'active',
                               start_date=_date(row, 'start_date', idx, report.errors, required=False),
                               notes=(row.get('notes') or '').strip() or None)
                if existing:
                    for k, v in payload.items():
                        setattr(existing, k, v)
                    existing.is_deleted = False
                    existing.deleted_at = None
                    report.updated += 1
                else:
                    db.add(Project(project_ref=ref, **payload))
                    report.created += 1

        except Exception as exc:
            report.errors.append(RowError(idx, '_row', f'unexpected error: {exc}'))

    if report.errors or dry_run:
        db.rollback()
        # recompute counts not meaningful after rollback; keep detected counts as preview
    else:
        db.commit()
    return report
