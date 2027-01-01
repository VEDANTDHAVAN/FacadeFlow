# 07 — Risks and Open Questions

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Real MTO formats vary more than fake samples | Parser accuracy drops | Keep gold set growing; deterministic extractors first; mandatory review queue. |
| Scanned PDFs/images have poor OCR | Wrong qty/length/item extraction | Confidence thresholds, raw snippet review, reject on ambiguity. |
| Item codes/descriptions inconsistent across fabricators | Bad catalogue matches | Alias table later; fuzzy suggestions + human correction capture. |
| Over-allocation / partial-delivery edge cases | Incorrect traceability | DB checks + service transactions + invariant tests. |
| Revisions handled informally today | Data drift | Immutable revision records; require reason; impact alerts. |
| GST/tax rules more complex than simple percent | Wrong commercials | Confirm GST model before Stage 2; keep tax fields explicit. |
| Vendor rates change by date/finish/qty breaks | Wrong PO pricing | Rate validity window + explicit rate source on PO line. |
| No clear owner for master data | Duplicate/dirty catalogue | Admin-owned master data; import validation; audit log. |
| Secrets committed accidentally | Security incident | `.env` ignored, secret scanning, no real data in repo. |
| Scope creep into ERP/manufacturing | Delay Phase 1 | Strict Phase 1 boundary: traceability + MTO + docs, not full production planning. |

## Open questions (need answers before/early in Stage 1-2)

1. **Project numbering**: Is `project_ref` assigned by sales, customer, or sequential internal code? Is it unique globally or per fabricator/year?
2. **Client PO identity**: Can the same fabricator reuse PO numbers across projects/years? Do we need `po_no + project_ref` uniqueness instead of global `po_no`?
3. **Revision approval**: Who can approve a client PO revision, and must the old revision remain active for deliveries already in flight?
4. **Line identity**: When a PO is revised, do unchanged lines keep the same `line_no`? Can lines be deleted or only cancelled?
5. **Allocation rule**: Can one client PO line be sourced from multiple vendor POs/vendors (split buy)? Can one vendor PO line serve multiple client PO lines (consolidation)? (Model allows many-to-many; confirm business rule.)
6. **Coating/service flow**: Is powder coating always tied to a parent extrusion line and same project, or can coating POs be independent/batched across projects?
7. **Units**: Are profiles always ordered by kg in vendor POs but by pcs/length in client POs? Which unit is authoritative for allocation (qty pieces, length mm, kg)?
8. **GST/taxes**: Do we need CGST/SGST/IGST split, HSN codes, freight/discount, and tax-inclusive rates, or is a single `gst_pct` enough for Phase 1?
9. **Delivery granularity**: Are deliveries tracked per vendor PO line only, or also by bundle/heat/batch/packing list? Do we need GRN/quality acceptance status?
10. **MTO source of truth**: Which MTO formats are most common in real work (Excel template, PDF table, scanned drawing)? Should parser output feed BOM only, or also draft client PO lines?

## Decisions needed first

- Confirm Q1-Q5 before freezing Stage 1/2 schema.
- Confirm Q6-Q8 before vendor PO/allocation screens.
- Confirm Q10 before Stage 3 parser acceptance criteria.
