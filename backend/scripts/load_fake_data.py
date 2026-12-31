"""Load generated FAKE demo data through the normal FacadeFlow import path.

Usage:
    python backend/scripts/load_fake_data.py
    python backend/scripts/load_fake_data.py --directory data/examples_FAKE/demo
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))
from app.services.importer import import_directory  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description='Load FAKE demo data via the normal import path')
    parser.add_argument('--directory', type=Path, default=ROOT / 'data' / 'examples_FAKE' / 'demo',
                        help='Directory containing generated FAKE CSVs')
    args = parser.parse_args(argv)
    directory = args.directory.resolve()
    if 'examples_FAKE' not in directory.parts:
        parser.error('Refusing to load data outside data/examples_FAKE')

    result = import_directory(directory)
    print(result.render())
    if not result.ok:
        return 1

    manifest = directory / 'traceability.json'
    if manifest.exists():
        data = json.loads(manifest.read_text(encoding='utf-8'))
        print(f'  traceability links: {len(data.get("traceability", []))}')
        print(f'  partial deliveries: {len(data.get("partial_deliveries", []))}')
        print(f'  PO revisions: {len(data.get("po_revisions", []))}')
    print('Stage 1 DB persistence is not wired yet; records loaded into the import service only.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
