"""Normal CSV import path for FacadeFlow Phase 1 input tables.

Stage 1 persistence is not wired yet, so this service validates and loads CSVs
into typed in-memory records. When Stage 1 models land, the same
``import_directory`` entry point can persist those records without changing
callers such as ``backend/scripts/load_fake_data.py``.
"""

import csv
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'backend' / 'scripts'))
from validate_inputs import SCHEMA, validate  # noqa: E402


@dataclass
class ImportResult:
    directory: str
    counts: dict[str, int] = field(default_factory=dict)
    records: dict[str, list[dict]] = field(default_factory=dict)
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    @property
    def ok(self):
        return not self.errors

    def render(self):
        lines = [f'Import summary for {self.directory}']
        for name in SCHEMA:
            lines.append(f'  {name}.csv: {self.counts.get(name, 0)} rows')
        lines.append(f'Result: {"OK" if self.ok else "FAILED"} '
                     f'({len(self.errors)} errors, {len(self.warnings)} warnings)')
        return '\n'.join(lines)


def read_table(path):
    with path.open('r', encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def import_directory(directory):
    """Validate and load every Phase 1 CSV through the shared import path."""
    directory = Path(directory)
    report = validate(directory)
    result = ImportResult(directory=str(directory), errors=report.errors,
                          warnings=report.warnings)
    for name in SCHEMA:
        path = directory / f'{name}.csv'
        rows = read_table(path) if path.exists() else []
        result.records[name] = rows
        result.counts[name] = len(rows)
    return result
