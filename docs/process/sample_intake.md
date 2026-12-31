# Sample intake checklist

We need anonymised sample files so the Phase 1 MTO/drawing parser can be tested
against varied real-world formats. **Never commit confidential client data.**

## Anonymisation rules (do before placing any file in `data/samples/`)
- Remove client names, project names, architect/fabricator names and addresses.
- Remove contact names, phone numbers, email IDs and GSTINs.
- Remove prices, rates, amounts, currency symbols and vendor rate cards.
- Replace identifiers with consistent placeholders: `PROJECT-A`, `CLIENT-A`,
  `VENDOR-EXT-1`, `FAKE@EXAMPLE.INVALID`, `0000000000`.
- Keep the technical content intact: profile/die codes, quantities, lengths,
  finishes, system names, gasket/thermal-break items and drawing notes.
- Check PDF metadata and XLSX hidden sheets/comments for leftover names or prices.
- If a scanned page contains a stamp or signature with a real name, crop or blur it.

## File naming
Use `<PROJECT-PLACEHOLDER>_<DOC-TYPE>_v<N>.<ext>`:
- `PROJECT-A_MTO_v1.pdf`
- `PROJECT-A_MTO_v1.xlsx`
- `PROJECT-A_CLIENT_PO_v1.pdf`
- `PROJECT-A_VENDOR_PO_v1.xlsx`
- `PROJECT-A_SHOP_DRAWING_v2.pdf`

Increment `v` for each revision; keep older revisions so revision handling can
be tested. Put MTOs in `data/samples/mto/` and matching POs in `data/samples/po/`.

## Samples to collect (aim for variety)
1. **Clean Excel MTO** — single sheet, tidy columns, consistent codes and units.
2. **Messy Excel MTO** — merged headers, multiple sheets, footnotes, mixed units
   (mm vs m), blank rows, subtotals, abbreviations and inconsistent finish codes.
3. **Scanned PDF MTO** — image-only pages, skew or low contrast, table borders;
   tests OCR quality and confidence scoring.
4. **Drawing-based MTO** — quantities/lengths derived from elevations, schedules
   or callouts on shop drawings rather than a table.
5. **Matching client PO and vendor PO** for at least one sample, so the
   client PO -> BOM -> vendor PO trace can be exercised end to end.

## Intake checklist
- [ ] All client/vendor names, contacts and GSTINs removed or replaced
- [ ] All prices and rate columns removed
- [ ] PDF metadata / XLSX hidden sheets and comments checked
- [ ] File named `<PROJECT-PLACEHOLDER>_<DOC-TYPE>_v<N>.<ext>`
- [ ] Placed in `data/samples/mto/` or `data/samples/po/`
- [ ] Format category noted (clean Excel / messy Excel / scanned PDF / drawing-based)
- [ ] `git status` checked to confirm no real data is staged
