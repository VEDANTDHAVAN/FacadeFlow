# FacadeFlow

Internal order-to-delivery platform for Facade One LLP (India): master data, client PO -> vendor PO traceability, AI MTO/drawing parser, and document control.

## Phase 1 scope
Digital core + MTO automation (see docs/PHASE1.md).

## Quick start
```
cp .env.example .env
docker compose up --build
```
- API docs: http://localhost:8000/docs
- Web: http://localhost:5173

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
import path (`backend/app/services/importer.py`; Stage 1 DB persistence is not
wired yet):

```
make demo-data
# or:
python backend/scripts/generate_fake_data.py --seed 42
python backend/scripts/load_fake_data.py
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

Never commit real client data, prices, GSTINs or contact details.
