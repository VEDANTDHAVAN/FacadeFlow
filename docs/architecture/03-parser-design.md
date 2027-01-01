# 03 — Parser Design

## Pipeline

```mermaid
flowchart LR
    A[Upload MTO\nxlsx/pdf/png/jpg/csv] --> B[Store file + sha256\nmto_uploads]
    B --> C[Extract text/tables\nopenpyxl/csv/pdfplumber/vision OCR]
    C --> D[Normalize rows\nheader aliases + unit parsing]
    D --> E[LLM structured extraction\nprovider-agnostic JSON schema]
    E --> F[Catalogue match\nexact code + fuzzy + finish/system rules]
    F --> G[Confidence + issue scoring]
    G --> H{Decision}
    H -->|>= 0.95 and no issues| I[auto_accept]
    H -->|0.70-0.95 or minor issues| J[review queue]
    H -->|< 0.70 or hard issue| K[reject/manual]
    I --> L[Accepted lines -> BOM draft]
    J --> M[Human review/correction UI]
    K --> M
    M --> N[Corrections stored\nmto_corrections + audit_log]
    N --> O[Learning dataset / eval set\nno auto model mutation]
    L --> P[Project BOM / PO planning]
```

## Stages

1. **Ingest**: accept file, compute SHA-256, store in S3/MinIO, create `mto_uploads` row (`uploaded`).
2. **Extraction**: deterministic extractors first.
   - XLSX/CSV: openpyxl/pandas row extraction, preserve sheet/row/cell coordinates.
   - PDF: pdfplumber table extraction; fallback to page image + vision/OCR when table confidence low.
   - Image/scanned PDF: rasterise/render page image, OCR/vision extraction.
3. **Normalization**: map header aliases (`Die #`, `Section No`, `Nos`, `Colour`, etc.) to canonical fields; parse units (`6000`, `6.0 m`, `6m` -> mm where unambiguous); keep raw values.
4. **LLM structured output**: LLM receives extracted text/table chunks + canonical schema and returns JSON only. LLM is not the source of numeric truth; deterministic parser wins for exact table cells.
5. **Catalogue match**: exact `item_code`/`die_no`; fuzzy suggestion (rapidfuzz/difflib) for typos; validate finish against profile `allowed_finishes`; detect unknown item, missing finish, duplicate line, ambiguous unit.
6. **Review**: UI shows raw source snippet/page + extracted fields + suggested match + confidence + issues. Human accepts/corrects.
7. **BOM handoff**: accepted/corrected lines become BOM draft lines; never auto-create vendor POs.

## Extracted-line JSON schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "MtoExtractionResult",
  "type": "object",
  "required": ["upload_id", "parser_version", "lines"],
  "properties": {
    "upload_id": {"type": "string", "format": "uuid"},
    "parser_version": {"type": "string"},
    "source_file": {"type": "string"},
    "lines": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["source_row", "raw_fields", "confidence", "status"],
        "properties": {
          "source_row": {"type": "integer", "minimum": 1},
          "page_no": {"type": ["integer", "null"], "minimum": 1},
          "raw_text": {"type": ["string", "null"]},
          "raw_fields": {"type": "object", "additionalProperties": {"type": ["string", "number", "null"]}},
          "item_code_raw": {"type": ["string", "null"]},
          "description_raw": {"type": ["string", "null"]},
          "qty_raw": {"type": ["string", "number", "null"]},
          "length_raw": {"type": ["string", "number", "null"]},
          "finish_raw": {"type": ["string", "null"]},
          "unit_raw": {"type": ["string", "null"]},
          "item_code": {"type": ["string", "null"]},
          "item_kind": {"type": ["string", "null"], "enum": ["profile", "gasket", "thermal_break", "service", null]},
          "matched_item_id": {"type": ["string", "null"]},
          "match_score": {"type": "number", "minimum": 0, "maximum": 1},
          "finish_code": {"type": ["string", "null"]},
          "qty": {"type": ["number", "null"]},
          "length_mm": {"type": ["number", "null"]},
          "uom": {"type": ["string", "null"]},
          "confidence": {"type": "number", "minimum": 0, "maximum": 1},
          "issues": {
            "type": "array",
            "items": {
              "type": "object",
              "required": ["type", "severity", "message"],
              "properties": {
                "type": {"type": "string", "enum": ["unknown_item_code", "typo_item_code", "missing_finish", "ambiguous_unit", "duplicate_line", "missing_qty", "missing_length", "invalid_finish", "low_confidence", "unreadable_row"]},
                "severity": {"type": "string", "enum": ["warning", "error"]},
                "message": {"type": "string"},
                "suggestion": {"type": ["string", "null"]}
              }
            }
          },
          "status": {"type": "string", "enum": ["auto_accept", "review", "reject"]}
        }
      }
    }
  }
}
```

## Confidence thresholds

| Score / condition | Status | Action |
|---|---|---|
| >= 0.95, no error issues, exact item+finish match, unambiguous unit | `auto_accept` | Pre-accepted in review screen; user can still inspect. |
| 0.70-0.94, or warning issues (typo suggestion, duplicate, low OCR confidence) | `review` | Mandatory human review. |
| < 0.70, or any hard error (`unknown_item_code`, `ambiguous_unit`, missing required qty/length, unreadable row) | `reject` | Cannot flow to BOM until corrected. |

Hard errors override score. A line with confidence 0.99 but ambiguous unit is `reject`.

## Provider-agnostic LLM interface

```python
class LlmExtractor(Protocol):
    def extract(self, *, prompt: str, schema: dict, chunks: list[dict], images: list[bytes] | None = None) -> dict:
        """Return JSON matching schema; raise typed ExtractionError on failure."""
```

Adapters: `OpenAIExtractor`, `AnthropicExtractor`, `AzureOpenAIExtractor`, `LocalVlmExtractor` (future). Selection via env (`LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, endpoint). The service stores provider/model/prompt version on `mto_parse_runs`. No provider SDK types leak outside adapter modules.

## Corrections and learning

- `mto_extracted_lines` keeps original raw/extracted values and corrected values (`corrected_*`, `corrected_by_user_id`, `corrected_at`).
- Every save creates an append-only `mto_corrections` row with before/after JSON and reason.
- Corrections feed an evaluation dataset (gold + human-corrected production samples). They are **not** used for automatic prompt/model mutation in Phase 1.
- Review UI requires a reason when changing item code, qty, length, or finish.

## Accuracy metrics (measured against `data/examples_FAKE/mto/expected/*.json`)

| Metric | Definition | Target (Phase 1 exit) |
|---|---|---|
| Line detection recall | matched gold lines / gold lines | >= 0.98 on clean XLSX, >= 0.90 on messy/PDF/scanned |
| Field exact match | exact item_code/qty/length_mm/finish_code matches / gold lines | >= 0.95 clean, >= 0.85 messy, >= 0.75 scanned |
| Item code accuracy | correct item_code / lines with item_code | >= 0.98 clean, >= 0.90 overall |
| Numeric accuracy | qty and length_mm exact after unit normalization | >= 0.99 clean, >= 0.90 overall |
| Issue detection precision/recall | planted problems detected vs gold `problems` | >= 0.95 precision, >= 0.90 recall |
| Review burden | % lines requiring human review | tracked; goal < 20% on clean templates |
| Correction rate | corrected accepted lines / accepted lines | tracked per file type/vendor template |

Evaluation harness: load expected JSON, run parser, compare by `row`/natural key, emit per-file and aggregate report.
