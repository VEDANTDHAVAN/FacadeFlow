# 05 — Folder Structure and Screen List

## Backend (target)

```
backend/
  app/
    main.py
    core/                 # config, db, auth, logging, dependencies
    models/               # SQLAlchemy models (master, orders, parser, docs, audit)
    schemas/              # Pydantic request/response schemas
    routers/              # FastAPI routers by resource
    services/
      importer.py         # CSV import path (exists; extend for DB persistence)
      validator.py        # wraps scripts/validate_inputs rules for API use
      traceability.py     # allocation/revision/delivery invariants
      parser/
        extractor.py      # xlsx/pdf/image extraction
        llm.py            # provider-agnostic interface + adapters
        matcher.py        # catalogue/fuzzy matching
        review.py         # accept/correct/BOM handoff
    repositories/         # DB queries (optional thin layer)
    migrations/           # Alembic
  scripts/
    build_templates.py    # exists
    validate_inputs.py    # exists
    generate_fake_data.py # exists
    load_fake_data.py     # exists
  tests/
    test_health.py
    test_validate_inputs.py
    test_fake_demo_data.py
    test_traceability.py  # Stage 2
    test_parser_gold.py   # Stage 3
```

## Frontend (target)

```
frontend/
  src/
    app/                  # router, layout, auth guard
    api/                  # typed API client
    components/           # table/form/dialog primitives
    features/
      master-data/
      projects/
      client-pos/
      vendor-pos/
      trace/
      mto-review/
      documents/
      dashboard/
      admin/
    types/
    lib/
  tests/                  # Vitest/Playwright later
```

## Phase 1 screen list

| Screen | Primary users | Key actions |
|---|---|---|
| Login / session | all | sign in, current role. |
| Dashboard | all | open projects, unallocated vendor lines, pending MTO reviews, overdue/partial deliveries, recent revisions/alerts. |
| Master data: Profiles | Admin, Sales | list/filter/search, create/edit, allowed finishes, default vendor. |
| Master data: Gaskets / Thermal breaks | Admin, Sales/Purchase | CRUD/list. |
| Master data: Finishes | Admin, Sales | CRUD/list. |
| Master data: Vendors | Admin, Purchase | CRUD/list by category. |
| Master data: Vendor rates | Admin, Purchase | CRUD/list, validity window, import CSV. |
| Projects list/detail | all (write limited) | project summary, linked POs/uploads/documents/alerts. |
| Client PO list/detail | Sales, Admin, Viewer | header + lines, line_no, revision history, create revision. |
| Vendor PO list/detail | Purchase, Admin, Viewer | header + lines, parent service line, allocations, delivery status. |
| PO trace view | all | client line -> allocated vendor lines -> deliveries; shortage/overdue highlighting. |
| MTO upload | Sales, Admin | upload file, see parse status. |
| MTO review | Sales, Admin | raw row/page snippet, extracted fields, confidence, issues, accept/correct/reject, bulk accept safe lines. |
| Documents / revisions | Sales/Purchase/Admin | upload, revision list, approval status, impact alerts. |
| Deliveries | Purchase, Admin, Viewer | record delivery/challan, partial quantities by vendor PO line. |
| Admin users/audit | Admin | users/roles, audit log filter. |

## Navigation (Phase 1)

- Dashboard
- Projects
- Master Data (Profiles, Gaskets, Thermal Breaks, Finishes, Vendors, Vendor Rates)
- Client POs
- Vendor POs
- MTOs
- Deliveries
- Documents
- Admin (role-gated)
