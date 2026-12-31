# FAKE example data — testing only

Every row in the CSVs in this directory is **FAKE** (prefix `FAKE-`), invented
solely to exercise `backend/scripts/validate_inputs.py` and its tests. Do not
use these files for quoting, purchasing or seeding the database.

- `valid/` — a complete, internally consistent FAKE dataset that should pass
  validation with zero errors.
- `invalid/` — FAKE datasets with deliberate defects for negative tests.
- `missing_columns/` — FAKE dataset with missing headers for negative tests.
- `demo/` — generated realistic FAKE demo dataset (catalogue, vendors, rates,
  client/vendor POs, `traceability.json` with 2 partial deliveries and 1 PO
  revision). Regenerate with `python backend/scripts/generate_fake_data.py --seed 42`
  or `make demo-data`; load through `python backend/scripts/load_fake_data.py`.
- `mto/` — generated FAKE MTO samples (clean/messy XLSX, table PDFs, scanned
  PDF/PNG) with matching `*_expected.json` gold files and ~5% planted problems.
- `real/` — git-ignored directory for real files; never commit anything here.

All generated demo codes start with `FK-`, company names end with `(Demo)`,
GSTINs contain `FKAAA`, phone numbers use `90000 00xxx` and emails use
`@example.com`. **Never mix these files with real business data.**
