# FacadeFlow

Internal order-to-delivery platform for Facade One LLP (India): master data, client PO -> vendor PO traceability, AI MTO/drawing parser, and document control.

## Phase 1 scope

Digital core + MTO automation (see docs/PHASE1.md). Stage 1 (this release): SQLAlchemy 2 models + Alembic migrations, master data CRUD APIs, auth (JWT, four roles), CSV/XLSX import/export, and seed.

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
cd backend
python scripts/seed.py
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

```
cd backend
python -m pytest
```

Target: all green (52 Stage-1 tests plus the pre-existing validator/fake-demo/health tests).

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
| `client_pos.csv` | Client PO header + lines |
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
   or `.../invalid`. Tests: `cd backend && python -m pytest`.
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

Validate the generated CSVs and run the full test suite:

```
python backend/scripts/validate_inputs.py data/examples_FAKE/demo
cd backend && python -m pytest
```

## Makefile targets

| Target | Purpose |
| --- | --- |
| `make demo-data` | Generate FAKE demo CSVs |
| `make seed` | Seed DB: roles, admin user, bucket, demo data |
| `make test` | Run backend test suite |
| `make validate-demo` | Validate the FAKE demo CSVs |

Never commit real client data, prices, GSTINs or contact details.
