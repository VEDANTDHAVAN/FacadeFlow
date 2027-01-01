# 02 — Traceability Rules

These invariants define what "traceable" means in FacadeFlow. Each rule states
the invariant, where it is enforced, and the failure mode.

## Invariants

| # | Invariant | Enforcement | Failure mode / handling |
|---|---|---|---|
| T1 | Every `vendor_po_line` has >= 1 `po_line_allocations` row before vendor PO status moves past `draft` (except cancelled lines). | Service layer transaction on issue/confirm; nightly validator report; DB check deferred via status transition guard. | Block issue action with "unallocated vendor line" error listing `vendor_po_no,line_no`. |
| T2 | `sum(po_line_allocations.allocated_qty)` for a vendor PO line <= `vendor_po_line.qty` (and allocated_length_mm <= line length when length is used). | DB `CHECK` on non-negative values; service-layer aggregate check in same transaction; optional trigger for concurrent safety. | Reject allocation create/update; show remaining allocatable qty. |
| T3 | `sum(po_line_allocations.allocated_qty)` allocated to a client PO line <= `client_po_line.qty` (over-allocation guard). | Service-layer aggregate check; report/validator warning when legacy import exceeds. | Reject over-allocation; allow admin override only with audit reason (Phase 2). |
| T4 | Allocation item identity matches: vendor line and client line must resolve to same `item_kind + item_code (+ finish_code where applicable)`. | Service-layer validation before insert; DB FK to lines + composite check in service. | Reject with "item/finish mismatch" and both line refs. |
| T5 | Allocation project matches: both lines belong to the same `project_id`. | Service-layer check; indexed lookup. | Reject cross-project allocation. |
| T6 | Every vendor PO line maps to a client PO line through allocations (many-to-many allowed: one vendor line may satisfy multiple client lines; one client line may be sourced by multiple vendor lines). | T1 + validator report "orphan vendor lines". | Draft allowed; issue blocked; report lists orphans. |
| T7 | Coating/service vendor PO lines are represented as `item_kind=service` lines with `parent_line_id` pointing to the related extrusion/vendor material line in the same vendor PO (or same project when service is outsourced separately). | Schema FK `vendor_po_lines.parent_line_id`; service-layer rule requiring parent for coating categories. | Reject coating line without parent unless category is standalone service. |
| T8 | Partial deliveries are allowed: `sum(delivery_lines.delivered_qty)` per vendor PO line may be < ordered qty across multiple deliveries; status becomes `partially_delivered` then `delivered`. | Service-layer status transition; DB CHECK `delivered_qty > 0`; aggregate check <= ordered qty. | Reject delivery qty <= 0 or > remaining qty. |
| T9 | Delivery lines may only reference vendor PO lines from the same vendor PO / vendor / project. | DB FKs + service-layer check. | Reject mismatched delivery line. |
| T10 | PO revisions are immutable history: a revision creates a `po_revisions` row with before/after snapshot and increments `current_revision_no`; existing line rows are not overwritten in place except through a revision service. | Service-layer "revision only" write path; DB trigger preventing direct update/delete of applied revision rows; audit log. | Reject direct edit; require "Create revision" action with reason. |
| T11 | Revision impact: when a client PO line changes qty/finish/length after allocations exist, create `impact_alerts` for affected vendor PO lines, deliveries, and documents. | Service-layer post-revision hook; alert rows + dashboard query. | No silent change; alert stays open until acknowledged. |
| T12 | Cancelled lines cannot receive new allocations or deliveries. | Service-layer checks + status enum. | Reject with line status. |
| T13 | Imported CSV rows preserve source order as `line_no`; re-import of same PO number is rejected unless explicitly revisioned. | Importer assigns `line_no`; UK `(po_id,line_no)`; importer duplicate-po guard. | Reject import with "PO exists; create revision instead". |
| T14 | Money/qty fields are non-negative; qty > 0 for active lines; GST percent in allowed range. | DB CHECK constraints + validator. | Reject row. |

## Enforcement layers

- **DB constraints**: PK/UK/FK, NOT NULL, CHECK (`qty > 0`, `allocated_qty >= 0`, `delivered_qty > 0`, `gst_pct between 0 and 100`, valid enums/statuses, revision kind/PO FK exclusivity).
- **Service layer (transactional)**: allocation aggregates, item/project matching, status transitions, revision snapshots, impact alerts, import idempotency.
- **Validator / reports**: orphan vendor lines, over-allocated client lines, missing rates, deliveries exceeding PO, lines missing allocations, stale draft POs. Reuses `backend/scripts/validate_inputs.py` rules for CSV intake and adds DB-level checks in Stage 2.
- **Audit log**: every create/update/status/revision/import action records actor, entity, before/after JSON, request id.

## Traceability queries (must be supported)

- Client PO line -> allocations -> vendor PO lines -> deliveries/delivery lines (forward trace).
- Vendor PO line -> allocations -> client PO lines (backward trace).
- Project -> all client/vendor POs, open allocations, shortages, late deliveries.
- Revision -> impacted vendor POs/deliveries/documents.
