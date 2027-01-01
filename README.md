# FacadeFlow

Internal order-to-delivery platform for Facade One LLP (India): master data, client PO -> vendor PO traceability, AI MTO/drawing parser, and document control.

## Phase 1 scope

Digital core + MTO automation (see `docs/PHASE1.md`). Stage 1 provides SQLAlchemy 2 models, Alembic migrations, master-data CRUD, JWT auth and four roles. Stage 2 adds projects and client/vendor PO workflows, BOM, transactional allocation, revisions/impact alerts, deliveries and PO traceability.

## Quick start

You can run the stack either with Docker (Postgres + MinIO + API + Web) or, if you don't have Docker Desktop running, entirely on SQLite with no database server at all.

### Option A — Docker (full stack)

```
cp .env.example .env
docker compose up --build
```

- API: http://localhost:8000 (docs at /docs)
- Web: http://localhost:5173

Then seed the database:

```
docker compose exec api python scripts/seed.py
```

### Option B — SQLite (no Docker, no Postgres/MinIO needed)

Good for trying things out locally. Object-storage bucket creation is skipped with a warning (MinIO is only needed by the parser in Stage 3).

```
cd backend
# 1. Create schema
FF_DATABASE_URL=sqlite:///./ff.db python -m alembic upgrade head
# 2. Seed roles, admin user, and FAKE demo data through the normal import path
FF_DATABASE_URL=sqlite:///./ff.db python scripts/seed.py
# 3. Run the API
FF_DATABASE_URL=sqlite:///./ff.db DATABASE_URL=sqlite:///./ff.db uvicorn app.main:app --reload
```

API: http://localhost:8000 (docs at /docs)

Default admin account (created by the seed): `admin@example.com` / `admin123` (role: admin).

The web frontend proxies `/api` to `http://localhost:8000`:

```
cd frontend
npm install
npm run dev   # http://localhost:5173
```

### Verify it works

```
# health
curl http://localhost:8000/health

# login (returns a JWT)
curl -X POST http://localhost:8000/api/v1/auth/login-json \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@example.com","password":"admin123"}'

# authenticated master-data list (use the access_token from login)
curl http://localhost:8000/api/v1/systems \
  -H 'Authorization: Bearer <access_token>'
```

## Tests

Tests use PostgreSQL by default. Copy `.env.example` to `.env`, set the
PostgreSQL credentials, then start the Compose database before running pytest
from the repository root:

```
docker compose up -d db
python -m pytest backend/tests
```

The test fixture derives a host-accessible test database URL from `DATABASE_URL`
and creates a separate database ending in `_test`. To override it, set
`FF_TEST_DATABASE_URL`. SQLite remains available as an optional fast mode, for
example in PowerShell:

```
$env:FF_TEST_DATABASE_URL = 'sqlite:///:memory:'
python -m pytest backend/tests
Remove-Item Env:FF_TEST_DATABASE_URL
```

PostgreSQL is the compatibility/acceptance backend; SQLite does not replace
the PostgreSQL run.

## Prepare your data

All Phase 1 input files use the exact column headers in `data/templates/`
(CSV plus an `.xlsx` copy with dropdown validation and an `Instructions` sheet):

| File | Purpose |
| --- | --- |
| `profiles.csv` | Extrusion dies (`die_no` is the item code) |
| `gaskets.csv` | Gasket items |
| `thermal_breaks.csv` | Thermal break items |
| `finishes.csv` | Finish codes (`powder` / `anodised`) |
| `vendors.csv` | Vendors and categories |
| `vendor_rates.csv` | Vendor + item + finish rates |
| `client_pos.csv` | Client PO header + lines (`unit` is optional on older files; use it for new imports) |
| `vendor_pos.csv` | Vendor PO header + lines |

1. Copy the blank templates from `data/templates/` into `data/seed/` and fill
   them with your real catalogue, finishes and vendor data. `data/seed/` is
   git-ignored (only `.gitkeep` and `README.md` are tracked).
2. Validate before importing:
   ```
   python backend/scripts/validate_inputs.py data/seed
   ```
   To see the report format on obviously FAKE test data (zero real business
   data), run `python backend/scripts/validate_inputs.py data/examples_FAKE/valid`
   or `.../invalid`. Run the PostgreSQL suite with
   `python -m pytest backend/tests` from the repository root.
3. Place anonymised MTOs in `data/samples/mto/` and matching client/vendor POs
   in `data/samples/po/`, following `docs/process/sample_intake.md`.
4. Fill in `docs/process/current_process.md` with the current enquiry ->
   delivery workflow.
5. To regenerate the `.xlsx` templates after changing headers or rules:
   `python backend/scripts/build_templates.py`.

## FAKE demo data (testing only)

Generate reproducible FAKE demo data (seed `42`) and load it through the normal
import path (`backend/app/services/importer.py`; Stage 1 persists master data
and the demo order chain into the database):

```
make demo-data
# or, to also load into the DB:
make seed
# or:
python backend/scripts/generate_fake_data.py --seed 42
python backend/scripts/seed.py
```

This writes `data/examples_FAKE/demo/` (catalogue, 8 vendors, rates, 10 client
POs, vendor POs, `traceability.json` with 2 partial deliveries and 1 PO
revision) and `data/examples_FAKE/mto/` (8 MTO samples with `*_expected.json`
gold files and ~5% planted problems). All codes start with `FK-`, names end
with `(Demo)`, GSTINs contain `FKAAA`, phones use `90000 00xxx` and emails use
`@example.com`. **Never mix FAKE demo data with real business data.**

## Stage 2 manual walkthrough

1. Start the full stack and seed the FAKE catalogue with
   `docker compose exec api python scripts/seed.py`. Sign in as
   `admin@example.com` / `admin123` for a local demo.
2. Open **Orders & trace**. Create a project with its fabricator; the service
   assigns an `FO-YY-NNN` reference. Create a client PO with a profile item,
   finish, quantity, length, unit and GST, or import a CSV/XLSX from
   `data/templates/client_pos.xlsx`. Run the import in dry-run mode first and
   correct any row-numbered errors before committing.
3. Open the client PO, generate the BOM and inspect the computed profile
   weight. Confirm the PO; the service rejects out-of-order status changes.
4. In **Allocations**, preview vendor selection and consolidated quantities,
   then create the draft vendor POs. Only issued vendor POs count in the
   client PO unallocated report. Purchase submits and approves each vendor PO;
   material lines must be allocated before issue.
5. To add a coating service, create a coating service item in Master Data.
   Allocate its bare profile parent first, then add a service line to a vendor
   PO with that parent line ID, matching project and client finish. Parent
   service quantity is checked against profile weight/length conversion and
   BOM wastage. A service PO cannot issue before its parent.
6. In **Deliveries**, select an issued vendor PO and record a delivery
   reference, date, line quantity and LR/vehicle number. Enter subsequent
   partial deliveries separately. Return to **Trace** to inspect the client
   line → BOM → material vendor line → coating line → delivery chain, or export
   it to Excel.
7. Sales can create and approve client PO revisions through
   `POST /api/v1/client-pos/{id}/revisions` and
   `POST /api/v1/po-revisions/{revision_id}/approve`; Purchase uses the
   equivalent `/vendor-pos/{id}/revisions` and revision approval route.
   Approved client revisions retain before/after snapshots and create open
   impact alerts for affected allocations, vendor lines and deliveries.

Current Stage 2 limits: coating area remains blank because catalogue profiles
do not store section perimeter/surface-area data; unit conversion is supported
for profile kg/m, length and piece/kg/metre quantities only; SQLite does not
provide PostgreSQL-equivalent row locking for concurrent allocation writes.

Validate the generated CSVs and run the full PostgreSQL test suite:

```
python backend/scripts/validate_inputs.py data/examples_FAKE/demo
python -m pytest backend/tests
```

## Makefile targets

| Target | Purpose |
| --- | --- |
| `make demo-data` | Generate FAKE demo CSVs |
| `make seed` | Seed DB: roles, admin user, bucket, demo data |
| `make test` | Run backend test suite |
| `make validate-demo` | Validate the FAKE demo CSVs |

Never commit real client data, prices, GSTINs or contact details.
