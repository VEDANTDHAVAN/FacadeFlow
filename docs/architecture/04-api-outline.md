# 04 — API Outline

Base: `/api/v1`. JSON responses. Auth: JWT bearer (access + refresh) in Phase 1; roles enforced server-side.

## Roles

| Role | Scope |
|---|---|
| Admin | Full access, user/role management, master data, overrides. |
| Sales/Estimator | Projects, client POs, MTO upload/review, BOM, documents, read vendor/trace. |
| Purchase | Vendors/rates, vendor POs, allocations, deliveries, read client/trace. |
| Viewer | Read-only access to projects, POs, trace, documents, dashboard. |

## Permission matrix

| Resource / action | Admin | Sales/Estimator | Purchase | Viewer |
|---|---:|---:|---:|---:|
| Auth/login/self | yes | yes | yes | yes |
| Users/roles CRUD | yes | no | no | no |
| Master data read | yes | yes | yes | yes |
| Master data create/update/delete | yes | yes (profiles/finishes/items) | yes (vendors/rates) | no |
| Projects read | yes | yes | yes | yes |
| Projects create/update | yes | yes | no | no |
| Client PO create/update/revise | yes | yes | no | no |
| Vendor PO create/update/revise | yes | no | yes | no |
| PO line allocations create/update | yes | no | yes | no |
| Deliveries create/update | yes | no | yes | no |
| MTO upload | yes | yes | no | no |
| MTO parse/review/correct/accept | yes | yes | no | no |
| Documents upload/revise | yes | yes | yes | no |
| Approvals decide | yes | yes (drawing/client) | yes (vendor/delivery) | no |
| Audit log read | yes | yes | yes | yes (project-scoped) |
| Dashboard read | yes | yes | yes | yes |

## Endpoints

### Auth / users
- `POST /auth/login` — credentials -> tokens.
- `POST /auth/refresh` — refresh token.
- `GET /me` — current user + roles.
- `GET /users`, `POST /users`, `PATCH /users/{id}`, `POST /users/{id}/roles` — Admin.

### Master data
- `GET/POST /systems`
- `GET/POST /profiles`, `GET/PATCH /profiles/{id}`
- `GET/POST /gaskets`, `GET/PATCH /gaskets/{id}`
- `GET/POST /thermal-breaks`, `GET/PATCH /thermal-breaks/{id}`
- `GET/POST /finishes`, `GET/PATCH /finishes/{id}`
- `GET/POST /service-items`, `GET/PATCH /service-items/{id}`
- `GET/POST /vendors`, `GET/PATCH /vendors/{id}`
- `GET/POST /vendor-rates`, `GET/PATCH /vendor-rates/{id}`
- `POST /imports/validate` — upload CSV set, return validation report.
- `POST /imports/master-data` — import validated CSVs (Admin).

### Projects / order chain
- `GET/POST /fabricators`
- `GET/POST /projects`, `GET/PATCH /projects/{id}`
- `GET /projects/{id}/trace` — full trace view (client lines -> allocations -> vendor lines -> deliveries).
- `GET/POST /client-pos`, `GET/PATCH /client-pos/{id}`
- `POST /client-pos/{id}/revisions` — create revision (reason + changed lines).
- `GET/POST /client-pos/{id}/lines`, `PATCH /client-po-lines/{id}`
- `GET/POST /vendor-pos`, `GET/PATCH /vendor-pos/{id}`
- `POST /vendor-pos/{id}/revisions`
- `GET/POST /vendor-pos/{id}/lines`, `PATCH /vendor-po-lines/{id}`
- `GET/POST /allocations` — create allocation; validates T1-T6.
- `DELETE /allocations/{id}` — only while vendor PO draft.
- `GET/POST /deliveries`, `GET/PATCH /deliveries/{id}`
- `GET/POST /deliveries/{id}/lines`

### MTO parser
- `POST /mto/uploads` — multipart upload.
- `GET /mto/uploads`, `GET /mto/uploads/{id}`
- `POST /mto/uploads/{id}/parse` — start parse run.
- `GET /mto/uploads/{id}/runs/{run_id}`
- `GET /mto/runs/{run_id}/lines` — extracted lines + issues + confidence.
- `PATCH /mto/extracted-lines/{id}` — correct fields; stores correction.
- `POST /mto/runs/{run_id}/accept` — accept reviewed lines into BOM draft.
- `GET /mto/metrics` — accuracy report against gold/eval set (Admin/Estimator).

### Documents / approvals
- `GET/POST /documents`, `GET /documents/{id}`
- `POST /documents/{id}/revisions` — upload new revision.
- `GET /document-revisions/{id}/download`
- `POST /document-revisions/{id}/approvals`
- `PATCH /approvals/{id}` — approve/reject.
- `GET /impact-alerts`, `PATCH /impact-alerts/{id}` — acknowledge/resolve.

### Dashboard / audit
- `GET /dashboard/summary` — counts, overdue deliveries, unallocated lines, parse review queue.
- `GET /audit-log` — filter by entity/action/actor/date.

## API conventions

- List endpoints support `limit`, `cursor`, filters, and stable sort.
- Mutations return resource + `audit_id`.
- Validation errors use RFC 7807-style problem JSON with field/code/hint.
- Import/parse endpoints return structured row-level issues (same shape as validator).
- All write endpoints require idempotency key for create/import actions where retries are likely.
