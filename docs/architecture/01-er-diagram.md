# 01 — ER Diagram (Phase 1 target)

Source of truth for column names: `data/templates/*.csv` and `data/examples_FAKE/demo/*`.
Approved model decisions reflected here: `line_no` on PO lines, `po_revisions`,
`deliveries`/`delivery_lines`, `po_line_allocations` (many-to-many), coating as
service lines with `parent_line_id`.

## Mermaid ER diagram

```mermaid
erDiagram
    SYSTEMS ||--o{ PROFILES : contains
    SYSTEMS ||--o{ GASKETS : contains
    SYSTEMS ||--o{ THERMAL_BREAKS : contains

    FINISHES ||--o{ PROFILE_ALLOWED_FINISHES : allows
    PROFILES ||--o{ PROFILE_ALLOWED_FINISHES : allows
    PROFILES ||--o{ VENDOR_RATES : priced_as
    GASKETS ||--o{ VENDOR_RATES : priced_as
    THERMAL_BREAKS ||--o{ VENDOR_RATES : priced_as
    SERVICE_ITEMS ||--o{ VENDOR_RATES : priced_as
    FINISHES ||--o{ VENDOR_RATES : for_finish
    VENDORS ||--o{ VENDOR_RATES : quotes

    VENDORS ||--o{ VENDOR_POS : receives
    FABRICATORS ||--o{ PROJECTS : owns
    PROJECTS ||--o{ CLIENT_POS : has
    PROJECTS ||--o{ VENDOR_POS : has
    PROJECTS ||--o{ BOM_LINES : has
    PROJECTS ||--o{ MTO_UPLOADS : has
    PROJECTS ||--o{ DOCUMENTS : has

    CLIENT_POS ||--o{ CLIENT_PO_LINES : contains
    CLIENT_POS ||--o{ PO_REVISIONS : revised_by
    VENDOR_POS ||--o{ VENDOR_PO_LINES : contains
    VENDOR_POS ||--o{ PO_REVISIONS : revised_by
    VENDOR_POS ||--o{ DELIVERIES : fulfilled_by

    CLIENT_PO_LINES ||--o{ BOM_LINES : expands_to
    CLIENT_PO_LINES ||--o{ PO_LINE_ALLOCATIONS : allocated_to
    VENDOR_PO_LINES ||--o{ PO_LINE_ALLOCATIONS : sources_from
    VENDOR_PO_LINES ||--o{ VENDOR_PO_LINES : parent_service_line
    VENDOR_PO_LINES ||--o{ DELIVERY_LINES : delivered_as
    DELIVERIES ||--o{ DELIVERY_LINES : contains

    MTO_UPLOADS ||--o{ MTO_PARSE_RUNS : parsed_by
    MTO_PARSE_RUNS ||--o{ MTO_EXTRACTED_LINES : yields
    MTO_EXTRACTED_LINES ||--o{ MTO_CORRECTIONS : corrected_by
    USERS ||--o{ MTO_CORRECTIONS : makes

    DOCUMENTS ||--o{ DOCUMENT_REVISIONS : has
    DOCUMENT_REVISIONS ||--o{ APPROVALS : reviewed_by
    DOCUMENT_REVISIONS ||--o{ IMPACT_ALERTS : triggers
    USERS ||--o{ APPROVALS : decides
    USERS ||--o{ AUDIT_LOG : acts
    USERS ||--o{ USER_ROLES : assigned
    ROLES ||--o{ USER_ROLES : grants

    SYSTEMS {
        uuid system_id PK
        text system_code UK
        text name
        text notes
    }

    PROFILES {
        uuid profile_id PK
        text die_no UK "template: profiles.die_no"
        text description
        uuid system_id FK
        numeric weight_kg_per_m
        int std_length_mm
        uuid vendor_default_id FK "template: vendor_default"
        text notes
    }

    GASKETS {
        uuid gasket_id PK
        text item_code UK "template: gaskets.item_code"
        text description
        uuid system_id FK
        text material
        text unit
        numeric std_length_m
    }

    THERMAL_BREAKS {
        uuid thermal_break_id PK
        text item_code UK "template: thermal_breaks.item_code"
        text description
        uuid system_id FK
        text material
        numeric width_mm
        int std_length_mm
    }

    FINISHES {
        uuid finish_id PK
        text finish_code UK "template: finishes.finish_code"
        text type "powder|anodised"
        text ral_or_spec
        text gloss
        text notes
    }

    PROFILE_ALLOWED_FINISHES {
        uuid profile_id PK_FK
        uuid finish_id PK_FK
    }

    SERVICE_ITEMS {
        uuid service_item_id PK
        text service_code UK "e.g. FK-SVC-PC"
        text name
        text category "powder_coating|anodising|fabrication"
        text unit "kg|sqm|pcs|m"
        bool is_active
        text notes
    }

    VENDORS {
        uuid vendor_id PK
        text vendor_code UK "template: vendors.vendor_code"
        text name
        text gstin
        text category "extrusion|powder_coating|gasket|thermal_break"
        text city
        text contact_name
        text phone
        text email
        text payment_terms
        int lead_time_days
    }

    VENDOR_RATES {
        uuid vendor_rate_id PK
        uuid vendor_id FK
        text item_kind "profile|gasket|thermal_break|service"
        text item_code "template: vendor_rates.item_code"
        uuid item_ref_id "nullable resolved FK"
        uuid service_item_id FK "nullable"
        uuid finish_id FK "nullable; template finish_code"
        numeric rate_inr
        text unit "kg|m|pcs|roll|sqm"
        date valid_from
        date valid_to
        text source "import|manual"
    }

    FABRICATORS {
        uuid fabricator_id PK
        text name UK
        text gstin
        text city
        text contact_name
        text phone
        text email
    }

    PROJECTS {
        uuid project_id PK
        text project_ref UK "template: project_ref"
        uuid fabricator_id FK
        text name
        text status "active|on_hold|closed"
        date start_date
        text notes
    }

    CLIENT_POS {
        uuid client_po_id PK
        text po_no UK "template: client_pos.po_no"
        date po_date
        uuid fabricator_id FK
        uuid project_id FK
        text status "draft|active|revised|closed|cancelled"
        int current_revision_no
        uuid source_document_id FK
        text notes
    }

    CLIENT_PO_LINES {
        uuid client_po_line_id PK
        uuid client_po_id FK
        int line_no "approved: line_no on PO lines"
        text item_kind "profile|gasket|thermal_break|service"
        text item_code "template: item_code"
        uuid item_ref_id
        uuid finish_id FK "nullable"
        numeric qty
        numeric length_mm
        numeric rate_inr
        numeric gst_pct
        text uom
        text notes
        text status "active|superseded|cancelled"
    }

    BOM_LINES {
        uuid bom_line_id PK
        uuid project_id FK
        uuid source_client_po_line_id FK
        text item_kind
        text item_code
        uuid item_ref_id
        uuid finish_id FK
        numeric qty
        numeric length_mm
        numeric wastage_pct
        numeric derived_qty
        text source "client_po|mto|manual"
        text status
    }

    VENDOR_POS {
        uuid vendor_po_id PK
        text po_no UK "template: vendor_pos.po_no"
        date po_date
        uuid vendor_id FK
        uuid project_id FK
        text status "draft|issued|partially_delivered|delivered|closed|cancelled"
        int current_revision_no
        uuid source_document_id FK
        text notes
    }

    VENDOR_PO_LINES {
        uuid vendor_po_line_id PK
        uuid vendor_po_id FK
        int line_no "approved: line_no on PO lines"
        text item_kind "profile|gasket|thermal_break|service"
        text item_code "template: item_code"
        uuid item_ref_id
        uuid service_item_id FK "nullable"
        uuid finish_id FK "nullable"
        numeric qty
        numeric length_mm
        numeric rate_inr
        numeric gst_pct
        uuid parent_line_id FK "approved: coating service -> parent extrusion line"
        text notes
        text status "open|partially_delivered|delivered|cancelled"
    }

    PO_LINE_ALLOCATIONS {
        uuid allocation_id PK
        uuid vendor_po_line_id FK
        uuid client_po_line_id FK
        numeric allocated_qty "approved: many-to-many allocation"
        numeric allocated_length_mm
        text note
        timestamptz created_at
    }

    PO_REVISIONS {
        uuid po_revision_id PK
        text po_kind "client|vendor"
        uuid client_po_id FK "nullable"
        uuid vendor_po_id FK "nullable"
        int revision_no
        timestamptz revised_at
        uuid revised_by_user_id FK
        text reason
        jsonb before_snapshot
        jsonb after_snapshot
        text status "draft|applied|void"
    }

    DELIVERIES {
        uuid delivery_id PK
        text delivery_ref UK
        uuid vendor_po_id FK
        uuid vendor_id FK
        uuid project_id FK
        date delivery_date
        text status "planned|partial|delivered|cancelled"
        text challan_ref
        text vehicle_ref
        text notes
    }

    DELIVERY_LINES {
        uuid delivery_line_id PK
        uuid delivery_id FK
        uuid vendor_po_line_id FK
        numeric delivered_qty
        numeric delivered_length_mm
        text remarks
    }

    MTO_UPLOADS {
        uuid upload_id PK
        uuid project_id FK
        text file_name
        text storage_key
        text file_type "xlsx|pdf|png|jpg|csv"
        text sha256
        uuid uploaded_by_user_id FK
        timestamptz uploaded_at
        text status "uploaded|parsed|reviewed|accepted|failed"
    }

    MTO_PARSE_RUNS {
        uuid run_id PK
        uuid upload_id FK
        text parser_version
        text model_provider
        text model_name
        text prompt_version
        timestamptz started_at
        timestamptz finished_at
        text status "running|succeeded|failed"
        text raw_response_key
        text error_message
    }

    MTO_EXTRACTED_LINES {
        uuid extracted_line_id PK
        uuid run_id FK
        int source_row
        int page_no
        text raw_text
        jsonb raw_fields_json
        text item_code_raw
        text description_raw
        text qty_raw
        text length_raw
        text finish_raw
        text unit_raw
        text matched_item_kind
        uuid matched_item_id
        numeric match_score
        numeric confidence
        text status "auto_accept|review|reject|accepted|corrected"
        uuid corrected_item_id
        numeric corrected_qty
        numeric corrected_length_mm
        uuid corrected_finish_id
        uuid corrected_by_user_id FK
        timestamptz corrected_at
        text correction_notes
    }

    MTO_CORRECTIONS {
        uuid correction_id PK
        uuid extracted_line_id FK
        uuid corrected_by_user_id FK
        jsonb before_json
        jsonb after_json
        text reason
        timestamptz created_at
    }

    DOCUMENTS {
        uuid document_id PK
        uuid project_id FK
        text doc_type "mto|client_po|vendor_po|drawing|delivery|other"
        text title
        text source_entity_kind
        uuid source_entity_id
        uuid current_revision_id FK
        uuid created_by_user_id FK
        timestamptz created_at
    }

    DOCUMENT_REVISIONS {
        uuid revision_id PK
        uuid document_id FK
        int revision_no
        text storage_key
        text file_name
        text sha256
        uuid uploaded_by_user_id FK
        timestamptz uploaded_at
        text change_note
        bool is_current
    }

    APPROVALS {
        uuid approval_id PK
        uuid document_revision_id FK
        uuid requested_by_user_id FK
        uuid approver_user_id FK
        text status "pending|approved|rejected"
        timestamptz decided_at
        text comment
    }

    IMPACT_ALERTS {
        uuid alert_id PK
        uuid project_id FK
        uuid source_document_revision_id FK
        text affected_entity_kind
        uuid affected_entity_id
        text severity "info|warning|critical"
        text message
        text status "open|acknowledged|resolved"
        timestamptz created_at
    }

    USERS {
        uuid user_id PK
        text email UK
        text name
        text password_hash
        bool is_active
        timestamptz created_at
    }

    ROLES {
        uuid role_id PK
        text code UK "admin|sales_estimator|purchase|viewer"
        text name
    }

    USER_ROLES {
        uuid user_id PK_FK
        uuid role_id PK_FK
    }

    AUDIT_LOG {
        uuid audit_id PK
        uuid actor_user_id FK
        text action
        text entity_kind
        uuid entity_id
        jsonb before_json
        jsonb after_json
        text request_id
        timestamptz created_at
    }
```

## Keys, unique constraints, indexes

| Table | Unique / PK | Main indexes | Notes |
|---|---|---|---|
| systems | `system_id` PK, `system_code` UK | `name` | Master lookup. |
| profiles | `profile_id` PK, `die_no` UK | `(system_id)`, `(vendor_default_id)` | `die_no` is template item code. |
| gaskets | `gasket_id` PK, `item_code` UK | `(system_id)` | |
| thermal_breaks | `thermal_break_id` PK, `item_code` UK | `(system_id)` | |
| finishes | `finish_id` PK, `finish_code` UK | `(type)` | |
| profile_allowed_finishes | `(profile_id, finish_id)` PK | `(finish_id)` | Normalises template `allowed_finishes` pipe list. |
| service_items | `service_item_id` PK, `service_code` UK | `(category, is_active)` | Coating/fabrication services. |
| vendors | `vendor_id` PK, `vendor_code` UK | `(category)`, `(gstin)` non-unique | |
| vendor_rates | `vendor_rate_id` PK, `UK(vendor_id,item_kind,item_code,coalesce(finish_id,nil),valid_from)` | `(vendor_id,item_code)`, `(item_code,finish_id)`, `(valid_from,valid_to)` | Rate validity window; service rows use `item_kind=service`. |
| fabricators | `fabricator_id` PK, `name` UK | | |
| projects | `project_id` PK, `project_ref` UK | `(fabricator_id)`, `(status)` | |
| client_pos | `client_po_id` PK, `po_no` UK | `(project_id)`, `(fabricator_id,po_date desc)` | |
| client_po_lines | `client_po_line_id` PK, `UK(client_po_id,line_no)` | `(client_po_id)`, `(item_code)`, `(finish_id)` | `line_no` stable within PO revision history. |
| bom_lines | `bom_line_id` PK | `(project_id)`, `(source_client_po_line_id)` | Derived/expanded demand. |
| vendor_pos | `vendor_po_id` PK, `po_no` UK | `(project_id)`, `(vendor_id,po_date desc)`, `(status)` | |
| vendor_po_lines | `vendor_po_line_id` PK, `UK(vendor_po_id,line_no)` | `(vendor_po_id)`, `(parent_line_id)`, `(item_code)` | `parent_line_id` links coating service to extrusion line. |
| po_line_allocations | `allocation_id` PK, `UK(vendor_po_line_id,client_po_line_id)` | `(client_po_line_id)`, `(vendor_po_line_id)` | Many-to-many allocation. |
| po_revisions | `po_revision_id` PK, `UK(po_kind,client_po_id,vendor_po_id,revision_no)` | `(client_po_id,revision_no desc)`, `(vendor_po_id,revision_no desc)` | Exactly one PO FK set by `po_kind` check. |
| deliveries | `delivery_id` PK, `delivery_ref` UK | `(vendor_po_id,delivery_date)`, `(project_id)` | |
| delivery_lines | `delivery_line_id` PK | `(delivery_id)`, `(vendor_po_line_id)` | Partial/multiple deliveries. |
| mto_uploads | `upload_id` PK | `(project_id,uploaded_at desc)`, `(sha256)` | Dedup hint only. |
| mto_parse_runs | `run_id` PK | `(upload_id,started_at desc)` | Immutable run record. |
| mto_extracted_lines | `extracted_line_id` PK | `(run_id,status)`, `(matched_item_id)`, `(confidence)` | Raw + corrected values kept. |
| mto_corrections | `correction_id` PK | `(extracted_line_id,created_at)` | Append-only correction events. |
| documents | `document_id` PK | `(project_id,doc_type)`, `(source_entity_kind,source_entity_id)` | |
| document_revisions | `revision_id` PK, `UK(document_id,revision_no)` | `(document_id,is_current)` partial | |
| approvals | `approval_id` PK | `(document_revision_id,status)` | |
| impact_alerts | `alert_id` PK | `(project_id,status,created_at desc)` | |
| users | `user_id` PK, `email` UK | `(is_active)` | |
| roles | `role_id` PK, `code` UK | | Seeded roles. |
| user_roles | `(user_id,role_id)` PK | `(role_id)` | |
| audit_log | `audit_id` PK | `(entity_kind,entity_id,created_at desc)`, `(actor_user_id,created_at desc)`, `(request_id)` | Append-only. |

## Template-to-schema mapping

| Template CSV | Target table(s) | Mapping notes |
|---|---|---|
| `profiles.csv` | `profiles`, `profile_allowed_finishes` | `die_no` -> UK; `allowed_finishes` pipe list normalised. |
| `gaskets.csv` | `gaskets` | `item_code` -> UK. |
| `thermal_breaks.csv` | `thermal_breaks` | `item_code` -> UK. |
| `finishes.csv` | `finishes` | `finish_code` -> UK. |
| `vendors.csv` | `vendors` | `vendor_code` -> UK. |
| `vendor_rates.csv` | `vendor_rates` | resolves vendor/item/finish codes to IDs; keeps original codes for import audit. |
| `client_pos.csv` | `fabricators`, `projects`, `client_pos`, `client_po_lines` | header fields grouped by `po_no`; importer assigns `line_no` by source row order. |
| `vendor_pos.csv` | `vendors` (ref), `projects`, `vendor_pos`, `vendor_po_lines` | header fields grouped by `po_no`; importer assigns `line_no`. |
