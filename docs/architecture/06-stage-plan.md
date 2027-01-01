# 06 — Stage Plan (Phase 1)

Rough effort assumes 1 developer familiar with FastAPI + React + Postgres; includes tests and review buffer. Calendar time depends on feedback turnaround.

## Stage 0 — Architecture and plan (this deliverable)
**Effort:** 2-3 days (done as docs).

**Tasks**
- ER diagram, traceability rules, parser design, API outline, folder/screen plan, risks.

**Acceptance criteria**
- Docs exist in `docs/architecture/`.
- Approved data-model decisions reflected (line_no, revisions, deliveries, allocations, coating parent_line_id).
- Open questions listed for business confirmation.

**Tests**
- Doc review only; no app code.

## Stage 1 — Schema + master data CRUD
**Effort:** 5-7 days.

**Tasks**
- SQLAlchemy models + Alembic migrations for master data and core reference tables.
- CRUD APIs for systems/profiles/gaskets/thermal_breaks/finishes/service_items/vendors/vendor_rates.
- CSV import endpoint/service using existing validator/importer path.
- Seed/load fake demo data into DB (`make demo-data` loads through importer).
- Basic React screens for master-data list/create/edit.

**Acceptance criteria**
- Migration creates schema on empty Postgres.
- All template CSVs import with zero errors.
- Duplicate codes/rates rejected with row-level errors.
- Profile allowed finishes and vendor default enforced.

**Tests**
- Pytest: migration smoke, CRUD happy path, unique/FK/enum failures, importer loads demo data.
- Validator tests remain green.
- UI smoke: create/edit profile and vendor rate.

## Stage 2 — Order chain + trace view
**Effort:** 7-9 days.

**Tasks**
- Models/APIs for fabricators/projects/client_pos/lines/vendor_pos/lines/allocations/revisions/deliveries.
- Allocation service enforcing T1-T6, T12.
- Revision service enforcing T10-T11.
- Delivery service enforcing T8-T9.
- Trace endpoint and UI trace view.
- Import client/vendor PO CSVs with line_no assignment.

**Acceptance criteria**
- Can create project, client PO lines, vendor PO lines, allocations, deliveries end-to-end.
- Over-allocation and cross-project/item mismatch blocked.
- Partial delivery updates status correctly.
- Revision creates immutable record and impact alert.
- Trace view shows forward/backward links.

**Tests**
- Pytest: allocation invariants, partial deliveries, revision snapshots, orphan-line report, trace query.
- API tests for 400/409 cases.
- UI smoke: trace view renders demo project.

## Stage 3 — AI MTO parser + review UI
**Effort:** 8-12 days.

**Tasks**
- Upload/storage service (MinIO/S3).
- Deterministic extractors for XLSX/CSV/PDF; scanned PDF/image path.
- LLM adapter interface + one real provider + mock provider for tests.
- Catalogue matcher, confidence scoring, issue detection.
- Review UI with correction flow and accept-to-BOM.
- Evaluation harness against `data/examples_FAKE/mto/expected`.

**Acceptance criteria**
- All 8 fake MTO samples parse and produce structured lines.
- Planted problems surfaced as issues (unknown item, typo, missing finish, ambiguous unit, duplicate).
- Human corrections stored as before/after events.
- Accepted lines create BOM draft rows.
- Metrics report generated.

**Tests**
- Gold-file parser tests (field match + issue detection).
- Unit tests: unit normalization, fuzzy match, thresholding.
- Integration test: upload -> parse -> correct -> accept.
- No provider secrets in tests; mock adapter default.

## Stage 4 — Document control, revisions, audit log
**Effort:** 4-6 days.

**Tasks**
- Documents/revisions/approvals/impact alerts models and APIs.
- File download with access control.
- Audit log middleware/service for all mutations.
- UI for document revisions and approval actions.

**Acceptance criteria**
- Every document revision is immutable and versioned.
- Approval decisions recorded with actor/time/comment.
- PO/MTO/document mutations produce audit rows.
- Impact alerts visible on project dashboard.

**Tests**
- Pytest: revision immutability, approval transitions, audit coverage for key endpoints.
- Permission tests by role.

## Stage 5 — Dashboard, roles, tests, deployment
**Effort:** 5-7 days.

**Tasks**
- JWT auth, role guards, password bootstrap/admin seed.
- Dashboard aggregates (overdue deliveries, unallocated lines, review queue, alerts).
- Hardening: pagination, indexes, error handling, logging, backups.
- Docker Compose prod-like config, env docs, CI.

**Acceptance criteria**
- Role matrix enforced on API and UI navigation.
- Dashboard shows actionable Phase 1 metrics.
- CI runs lint/type/test.
- Fresh clone + compose up + migrate + demo-data works from README.

**Tests**
- API permission matrix tests.
- End-to-end smoke: login -> import demo -> trace -> parse MTO -> approve document.
- Load sanity: demo dataset import and trace query within acceptable local limits.

## Total rough effort

| Stage | Days |
|---|---:|
| Stage 0 | 2-3 |
| Stage 1 | 5-7 |
| Stage 2 | 7-9 |
| Stage 3 | 8-12 |
| Stage 4 | 4-6 |
| Stage 5 | 5-7 |
| **Total** | **31-44 days** |
