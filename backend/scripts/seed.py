"""Seed the FacadeFlow database.

Usage:
    python backend/scripts/seed.py
    python backend/scripts/seed.py --directory data/examples_FAKE/demo

Bootstraps the four roles and the admin user, auto-creates the object-storage
bucket, and loads the FAKE demo data through the normal import path.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))

from app.services.seed_service import seed  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Seed roles, admin user, bucket and FAKE demo data')
    parser.add_argument('--directory', type=Path, default=ROOT / 'data' / 'examples_FAKE' / 'demo',
                        help='Directory containing generated FAKE CSVs')
    args = parser.parse_args(argv)
    directory = args.directory.resolve()
    if 'examples_FAKE' not in directory.parts:
        parser.error('Refusing to seed data outside data/examples_FAKE')
    result = seed(directory)
    print('Seed complete')
    print(f"  admin email: {result['admin_email']}")
    print(f"  roles: {', '.join(result['roles'])}")
    for table, c in result['counts'].items():
        print(f"  {table}: {c}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
