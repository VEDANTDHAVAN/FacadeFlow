# 02 — Traceability Rules

These invariants define what "traceable" means in FacadeFlow. Each rule states
the invariant, where it is enforced, and the failure mode.

## Invariants

| # | Invariant | Enforcement | Failure mode / handling |
|---|---|---|---|
| T1 | Every material `vendor_po_line` has >= 1 `po_line_allocations` row before issue (except cancelled lines). Service lines have no allocation rows; their `parent_line_id` and service-coverage checks satisfy allocation through the parent. | Service layer transaction on issue/approval; nightly validator report. | Block issue with the unallocated material line or invalid service parent/coverage. |
| T2 | `sum(po_line_allocations.allocated_qty)` for a vendor PO line <= `vendor_po_line.qty` (and allocated_length_mm <= line length when length is used). | DB `CHECK` on non-negative values; service-layer aggregate check in same transaction; optional trigger for concurrent safety. | Reject allocation create/update; show remaining allocatable qty. |
| T3 | `sum(po_line_allocations.allocated_qty)` allocated to a client PO line <= `client_po_line.qty` (over-allocation guard). | Service-layer aggregate check; report/validator warning when legacy import exceeds. | Reject over-allocation; allow admin override only with audit reason (Phase 2). |
| T4 | Material allocation item identity matches: vendor line and client line must resolve to the same `item_kind + item_code`. Finished lines must also match finish. A bare profile line (`finish_id IS NULL`) may allocate to a coated client profile; its child coating service line must match the client finish. | Service-layer validation before insert/issue; DB FKs to lines + composite checks in service. | Reject with item/finish mismatch, non-bare/missing parent, or client-finish mismatch and both line refs. |
| T5 | Allocation project matches: both lines belong to the same `project_id`. | Service-layer check; indexed lookup. | Reject cross-project allocation. |
| T6 | Every vendor PO line maps to a client PO line through allocations (many-to-many allowed: one vendor line may satisfy multiple client lines; one client line may be sourced by multiple vendor lines). | T1 + validator report "orphan vendor lines". | Draft allowed; issue blocked; report lists orphans. |
| T7 | Service vendor PO lines have no `po_line_allocations`; each points via `parent_line_id` to a bare material line in the same project. The parent may be on another vendor PO. The client finish attached to the parent allocation must match the service finish. | Schema FK `vendor_po_lines.parent_line_id`; service-layer project, parent-kind, bare-finish, and client-finish checks. | Reject service line without a valid same-project bare material parent or with a mismatched service finish. |
| T8 | Partial deliveries are allowed: `sum(delivery_lines.delivered_qty)` per vendor PO line may be < ordered qty across multiple deliveries; status becomes `partially_delivered` then `delivered`. | Service-layer status transition; DB CHECK `delivered_qty > 0`; aggregate check <= ordered qty. | Reject delivery qty <= 0 or > remaining qty. |
| T9 | Delivery lines may only reference vendor PO lines from the same vendor PO / vendor / project. | DB FKs + service-layer check. | Reject mismatched delivery line. |
| T10 | PO revisions are immutable history: a revision creates a `po_revisions` row with before/after snapshot and increments `current_revision_no`; existing line rows are not overwritten in place except through a revision service. | Service-layer "revision only" write path; DB trigger preventing direct update/delete of applied revision rows; audit log. | Reject direct edit; require "Create revision" action with reason. |
| T11 | Revision impact: when a client PO line changes qty/finish/length after allocations exist, create `impact_alerts` for affected vendor PO lines, deliveries, and documents. | Service-layer post-revision hook; alert rows + dashboard query. | No silent change; alert stays open until acknowledged. |
| T12 | Cancelled lines cannot receive new allocations or deliveries. | Service-layer checks + status enum. | Reject with line status. |
| T13 | Imported CSV rows preserve source order as `line_no`; re-import of same PO number is rejected unless explicitly revisioned. | Importer assigns `line_no`; UK `(po_id,line_no)`; importer duplicate-po guard. | Reject import with "PO exists; create revision instead". |
| T14 | Money/qty fields are non-negative; qty > 0 for active lines; GST percent in allowed range. | DB CHECK constraints + validator. | Reject row. |
| T15 | Total service quantity attached to a parent, converted to the parent unit, is <= parent quantity x (1 + applicable BOM wastage percentage). Multiple service lines may share one parent. | Service layer checks on service-line create/update and issue, summing all service lines for the parent. | Reject service quantity that exceeds parent coverage or cannot be converted to the parent unit. |
| T16 | A service line cannot be issued unless its parent is already issued or is being issued in the same approval action. Cancelling/revising a parent creates impact alerts for its service lines. | Vendor PO issue/cancel/revision transaction and impact-alert service. | Block issue until parent is issued; create alerts when parent changes. |
| T17 | A bare material line allocated to a client line with a coated finish but without service coverage is reported as a warning. | Trace and allocation-preview report. | Return a warning; do not block material PO issue. |

## Enforcement layers

- **DB constraints**: PK/UK/FK, NOT NULL, CHECK (`qty > 0`, `allocated_qty >= 0`, `delivered_qty > 0`, `gst_pct between 0 and 100`, valid enums/statuses, revision kind/PO FK exclusivity).
- **Service layer (transactional)**: material allocation aggregates, service coverage and parent checks, item/project matching, status transitions, revision snapshots, impact alerts, import idempotency.
- **Validator / reports**: orphan vendor lines, over-allocated client lines, missing rates, deliveries exceeding PO, lines missing allocations, stale draft POs. Reuses `backend/scripts/validate_inputs.py` rules for CSV intake and adds DB-level checks in Stage 2.
- **Audit log**: every create/update/status/revision/import action records actor, entity, before/after JSON, request id.

## Traceability queries (must be supported)

- Client PO line -> allocations -> vendor PO lines -> deliveries/delivery lines (forward trace).
- Vendor PO line -> allocations -> client PO lines (backward trace).
- Project -> all client/vendor POs, open allocations, shortages, late deliveries.
- Revision -> impacted vendor POs/deliveries/documents.
