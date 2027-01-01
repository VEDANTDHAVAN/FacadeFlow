import { useState, useEffect } from 'react'
import { api, apiForm, apiDownload } from '../api/client'
import { clearToken } from '../api/auth'
import { navigate } from '../App'
import { TableConfig } from '../types'

const TABLES: TableConfig[] = [
  {
    key: 'systems',
    label: 'Systems',
    endpoint: '/systems',
    idField: 'system_id',
    columns: [
      { key: 'system_code', label: 'System Code' },
      { key: 'name', label: 'Name' },
      { key: 'notes', label: 'Notes' },
    ],
    createFields: [
      { name: 'system_code', label: 'System Code', type: 'text', required: true },
      { name: 'name', label: 'Name', type: 'text', required: true },
      { name: 'notes', label: 'Notes', type: 'textarea' },
    ],
  },
  {
    key: 'finishes',
    label: 'Finishes',
    endpoint: '/finishes',
    idField: 'finish_id',
    columns: [
      { key: 'finish_code', label: 'Finish Code' },
      { key: 'type', label: 'Type' },
      { key: 'ral_or_spec', label: 'RAL / Spec' },
      { key: 'gloss', label: 'Gloss' },
      { key: 'notes', label: 'Notes' },
    ],
    createFields: [
      { name: 'finish_code', label: 'Finish Code', type: 'text', required: true },
      {
        name: 'type',
        label: 'Type',
        type: 'select',
        options: ['powder', 'anodised'],
        required: true,
      },
      { name: 'ral_or_spec', label: 'RAL / Spec', type: 'text' },
      { name: 'gloss', label: 'Gloss', type: 'text' },
      { name: 'notes', label: 'Notes', type: 'textarea' },
    ],
  },
  {
    key: 'service_items',
    label: 'Service Items',
    endpoint: '/service-items',
    idField: 'service_item_id',
    columns: [
      { key: 'service_code', label: 'Service Code' },
      { key: 'name', label: 'Name' },
      { key: 'category', label: 'Category' },
      { key: 'unit', label: 'Unit' },
      { key: 'is_active', label: 'Active' },
      { key: 'notes', label: 'Notes' },
    ],
    createFields: [
      { name: 'service_code', label: 'Service Code', type: 'text', required: true },
      { name: 'name', label: 'Name', type: 'text', required: true },
      {
        name: 'category',
        label: 'Category',
        type: 'select',
        options: ['powder_coating', 'anodising', 'fabrication'],
        required: true,
      },
      { name: 'unit', label: 'Unit', type: 'select', options: ['kg', 'm', 'pcs', 'roll', 'sqm'], required: true },
      { name: 'is_active', label: 'Active', type: 'boolean' },
      { name: 'notes', label: 'Notes', type: 'textarea' },
    ],
  },
  {
    key: 'vendors',
    label: 'Vendors',
    endpoint: '/vendors',
    idField: 'vendor_id',
    columns: [
      { key: 'vendor_code', label: 'Vendor Code' },
      { key: 'name', label: 'Name' },
      { key: 'category', label: 'Category' },
      { key: 'city', label: 'City' },
      { key: 'contact_name', label: 'Contact' },
      { key: 'email', label: 'Email' },
    ],
    createFields: [
      { name: 'vendor_code', label: 'Vendor Code', type: 'text', required: true },
      { name: 'name', label: 'Name', type: 'text', required: true },
      {
        name: 'category',
        label: 'Category',
        type: 'select',
        options: ['extrusion', 'powder_coating', 'gasket', 'thermal_break'],
        required: true,
      },
      { name: 'gstin', label: 'GSTIN', type: 'text' },
      { name: 'city', label: 'City', type: 'text' },
      { name: 'contact_name', label: 'Contact Name', type: 'text' },
      { name: 'phone', label: 'Phone', type: 'text' },
      { name: 'email', label: 'Email', type: 'text' },
      { name: 'payment_terms', label: 'Payment Terms', type: 'text' },
      { name: 'lead_time_days', label: 'Lead Time (days)', type: 'number' },
    ],
  },
  {
    key: 'profiles',
    label: 'Profiles',
    endpoint: '/profiles',
    idField: 'profile_id',
    columns: [
      { key: 'die_no', label: 'Die No' },
      { key: 'description', label: 'Description' },
      { key: 'system_code', label: 'System' },
      { key: 'weight_kg_per_m', label: 'Weight kg/m' },
      { key: 'std_length_mm', label: 'Std Length mm' },
      { key: 'allowed_finish_codes', label: 'Allowed Finishes' },
      { key: 'vendor_default_code', label: 'Default Vendor' },
    ],
    createFields: [
      { name: 'die_no', label: 'Die No', type: 'text', required: true },
      { name: 'description', label: 'Description', type: 'textarea' },
      { name: 'system_code', label: 'System Code', type: 'text', required: true },
      { name: 'weight_kg_per_m', label: 'Weight kg/m', type: 'number', required: true },
      { name: 'std_length_mm', label: 'Std Length (mm)', type: 'number', required: true },
      {
        name: 'allowed_finish_codes',
        label: 'Allowed Finishes',
        type: 'multiselect',
        options: [],
      },
      { name: 'vendor_default_code', label: 'Default Vendor Code', type: 'text' },
      { name: 'notes', label: 'Notes', type: 'textarea' },
    ],
  },
  {
    key: 'gaskets',
    label: 'Gaskets',
    endpoint: '/gaskets',
    idField: 'gasket_id',
    columns: [
      { key: 'item_code', label: 'Item Code' },
      { key: 'description', label: 'Description' },
      { key: 'system_code', label: 'System' },
      { key: 'material', label: 'Material' },
      { key: 'unit', label: 'Unit' },
      { key: 'std_length_m', label: 'Std Length (m)' },
    ],
    createFields: [
      { name: 'item_code', label: 'Item Code', type: 'text', required: true },
      { name: 'description', label: 'Description', type: 'textarea' },
      { name: 'system_code', label: 'System Code', type: 'text', required: true },
      { name: 'material', label: 'Material', type: 'text' },
      { name: 'unit', label: 'Unit', type: 'select', options: ['kg', 'm', 'pcs', 'roll', 'sqm'], required: true },
      { name: 'std_length_m', label: 'Std Length (m)', type: 'number', required: true },
    ],
  },
  {
    key: 'thermal_breaks',
    label: 'Thermal Breaks',
    endpoint: '/thermal-breaks',
    idField: 'thermal_break_id',
    columns: [
      { key: 'item_code', label: 'Item Code' },
      { key: 'description', label: 'Description' },
      { key: 'system_code', label: 'System' },
      { key: 'material', label: 'Material' },
      { key: 'width_mm', label: 'Width (mm)' },
      { key: 'std_length_mm', label: 'Std Length (mm)' },
    ],
    createFields: [
      { name: 'item_code', label: 'Item Code', type: 'text', required: true },
      { name: 'description', label: 'Description', type: 'textarea' },
      { name: 'system_code', label: 'System Code', type: 'text', required: true },
      { name: 'material', label: 'Material', type: 'text' },
      { name: 'width_mm', label: 'Width (mm)', type: 'number', required: true },
      { name: 'std_length_mm', label: 'Std Length (mm)', type: 'number', required: true },
    ],
  },
  {
    key: 'vendor_rates',
    label: 'Vendor Rates',
    endpoint: '/vendor-rates',
    idField: 'vendor_rate_id',
    columns: [
      { key: 'vendor_code', label: 'Vendor' },
      { key: 'item_code', label: 'Item Code' },
      { key: 'finish_code', label: 'Finish' },
      { key: 'rate_inr', label: 'Rate (INR)' },
      { key: 'unit', label: 'Unit' },
      { key: 'valid_from', label: 'Valid From' },
      { key: 'valid_to', label: 'Valid To' },
    ],
    createFields: [
      { name: 'vendor_code', label: 'Vendor Code', type: 'text', required: true },
      { name: 'item_code', label: 'Item Code', type: 'text', required: true },
      { name: 'finish_code', label: 'Finish Code', type: 'text' },
      { name: 'rate_inr', label: 'Rate (INR)', type: 'number', required: true },
      { name: 'unit', label: 'Unit', type: 'select', options: ['kg', 'm', 'pcs', 'roll', 'sqm'], required: true },
      { name: 'valid_from', label: 'Valid From', type: 'date', required: true },
      { name: 'valid_to', label: 'Valid To', type: 'date' },
    ],
  },
  {
    key: 'fabricators',
    label: 'Fabricators',
    endpoint: '/fabricators',
    idField: 'fabricator_id',
    columns: [
      { key: 'name', label: 'Name' },
      { key: 'gstin', label: 'GSTIN' },
      { key: 'city', label: 'City' },
      { key: 'contact_name', label: 'Contact' },
      { key: 'phone', label: 'Phone' },
      { key: 'email', label: 'Email' },
    ],
    createFields: [
      { name: 'name', label: 'Name', type: 'text', required: true },
      { name: 'gstin', label: 'GSTIN', type: 'text' },
      { name: 'city', label: 'City', type: 'text' },
      { name: 'contact_name', label: 'Contact Name', type: 'text' },
      { name: 'phone', label: 'Phone', type: 'text' },
      { name: 'email', label: 'Email', type: 'text' },
    ],
  },
  {
    key: 'projects',
    label: 'Projects',
    endpoint: '/projects',
    idField: 'project_id',
    columns: [
      { key: 'project_ref', label: 'Project Ref' },
      { key: 'name', label: 'Name' },
      { key: 'fabricator_name', label: 'Fabricator' },
      { key: 'status', label: 'Status' },
      { key: 'start_date', label: 'Start Date' },
      { key: 'notes', label: 'Notes' },
    ],
    createFields: [
      { name: 'project_ref', label: 'Project Ref (optional)', type: 'text' },
      { name: 'name', label: 'Name', type: 'text', required: true },
      { name: 'fabricator_name', label: 'Fabricator Name', type: 'text', required: true },
      { name: 'status', label: 'Status', type: 'select', options: ['active', 'on_hold', 'closed'], required: true },
      { name: 'start_date', label: 'Start Date', type: 'date' },
      { name: 'notes', label: 'Notes', type: 'textarea' },
    ],
  },
]

function tableForKey(key: string) {
  return TABLES.find((t) => t.key === key)
}

function Dialog({
  children,
  open: isOpen,
  onClose,
  title,
}: {
  children: React.ReactNode
  open: boolean
  onClose: () => void
  title: string
}) {
  if (!isOpen) return null
  return (
    <div className="dialog-overlay" onClick={onClose}>
      <div className="dialog" onClick={(e) => e.stopPropagation()}>
        <h3>{title}</h3>
        {children}
      </div>
    </div>
  )
}

export default function MasterData() {
  const [tableKey, setTableKey] = useState<string>('systems')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [pageSize] = useState(20)
  const [items, setItems] = useState<any[]>([])
  const [total, setTotal] = useState(0)
  const [error, setError] = useState('')
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState(false)
  const [item, setItem] = useState<any>(null)
  const [form, setForm] = useState<any>({})
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  const [importOpen, setImportOpen] = useState(false)
  const [importFile, setImportFile] = useState<File | null>(null)
  const [dryRun, setDryRun] = useState(false)
  const [importReport, setImportReport] = useState<any>(null)
  const [importLoading, setImportLoading] = useState(false)
  const [importError, setImportError] = useState('')

  const table = tableForKey(tableKey)

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tableKey, search, page, pageSize])

  async function load() {
    if (!table) return
    setError('')
    try {
      const data = await api<any>(
        `${table.endpoint}?q=${encodeURIComponent(search)}&page=${page}&page_size=${pageSize}`,
      )
      setItems(data.items)
      setTotal(data.total)
    } catch (err: any) {
      setError(err.message || 'Load failed')
    }
  }

  function openCreate() {
    setEditing(false)
    setItem(null)
    setForm({})
    setFormError('')
    setOpen(true)
  }

  async function openEdit(id: string) {
    setEditing(true)
    setFormError('')
    setOpen(true)
    const row = items.find((r) => String(r[table!.idField]) === id)
    if (row) {
      setItem(row)
      setForm({ ...row })
    }
  }

  function fieldValue(f: any): any {
    const v = form[f.name]
    if (f.type === 'boolean') return !!v
    if (v === null || v === undefined) return ''
    return v
  }

  function setField(f: any, raw: any) {
    let next = raw
    if (f.type === 'number') {
      next = raw === '' ? null : Number(raw)
    } else if (f.type === 'boolean') {
      next = raw
    } else if (f.type === 'date') {
      next = raw === '' ? null : raw
    } else if (f.type === 'multiselect') {
      next = raw
    } else {
      next = raw === '' ? null : raw
    }
    setForm({ ...form, [f.name]: next })
  }

  function cleanPayload() {
    const out: any = {}
    for (const f of table!.createFields) {
      let v = form[f.name]
      if (v === undefined || v === null) {
        if (f.type === 'boolean') v = false
        else if (f.required) v = ''
        else continue
      }
      if (typeof v === 'string' && v.trim() === '' && !f.required) continue
      out[f.name] = v
    }
    return out
  }

  async function save() {
    setFormError('')
    setSaving(true)
    try {
      const payload = cleanPayload()
      if (editing && item) {
        await api(`${table!.endpoint}/${item[table!.idField]}`, {
          method: 'PUT',
          body: JSON.stringify(payload),
        })
      } else {
        await api(table!.endpoint, { method: 'POST', body: JSON.stringify(payload) })
      }
      setOpen(false)
      load()
    } catch (err: any) {
      setFormError(err.message || 'Save failed')
    } finally {
      setSaving(false)
    }
  }

  async function remove(id: string) {
    if (!window.confirm('Delete this record?')) return
    try {
      await api(`${table!.endpoint}/${id}`, { method: 'DELETE' })
      load()
    } catch (err: any) {
      setError(err.message || 'Delete failed')
    }
  }

  function handleImportChange(e: React.ChangeEvent<HTMLInputElement>) {
    setImportFile(e.target.files?.[0] ?? null)
    setImportReport(null)
    setImportError('')
  }

  async function runImport() {
    if (!importFile) return
    setImportLoading(true)
    setImportError('')
    setImportReport(null)
    const formData = new FormData()
    formData.append('file', importFile)
    try {
      const report = await apiForm<any>(
        `/imports/${tableKey}?dry_run=${dryRun}`,
        formData,
      )
      setImportReport(report)
      if (!dryRun) load()
    } catch (err: any) {
      setImportError(err.message || 'Import failed')
    } finally {
      setImportLoading(false)
    }
  }

  function exportTable() {
    if (!table) return
    apiDownload(`${table.endpoint}/export`, `${table.key}.csv`).catch((err: any) =>
      setError(err.message || 'Export failed'),
    )
  }

  function formatValue(v: any): string {
    if (v === null || v === undefined) return ''
    if (Array.isArray(v)) return v.join(', ')
    return String(v)
  }

  function renderField(f: any) {
    const value = fieldValue(f)
    switch (f.type) {
      case 'textarea':
        return (
          <textarea
            value={value}
            onChange={(e) => setField(f, e.target.value)}
            rows={2}
          />
        )
      case 'select':
        return (
          <select
            value={value}
            onChange={(e) => setField(f, e.target.value)}
          >
            <option value="">None</option>
            {f.options?.map((o: string) => (
              <option key={o} value={o}>
                {o}
              </option>
            ))}
          </select>
        )
      case 'boolean':
        return (
          <input
            type="checkbox"
            checked={!!value}
            onChange={(e) => setField(f, e.target.checked)}
          />
        )
      case 'date':
        return (
          <input
            type="date"
            value={value}
            onChange={(e) => setField(f, e.target.value)}
          />
        )
      case 'number':
        return (
          <input
            type="number"
            value={value === null ? '' : value}
            onChange={(e) => setField(f, e.target.value)}
          />
        )
      case 'multiselect':
        return (
          <select
            multiple
            value={Array.isArray(value) ? value : []}
            onChange={(e: any) => {
              const vals = Array.from(e.target.selectedOptions, (o: HTMLOptionElement) => o.value)
              setField(f, vals)
            }}
          >
            {f.options?.map((o: string) => (
              <option key={o} value={o}>{o}</option>
            ))}
          </select>
        )
      default:
        return (
          <input
            type="text"
            value={value}
            onChange={(e) => setField(f, e.target.value)}
          />
        )
    }
  }

  return (
    <div className="main">
      <div className="topbar">
        <div>
          <h1>Master Data</h1>
        </div>
        <div className="user-chip">
          Authenticated
          <button
            className="btn btn-secondary btn-sm"
            onClick={() => navigate('/orders')}
            style={{ marginLeft: 8 }}
          >
            Orders &amp; trace
          </button>
          <button
            className="btn btn-secondary btn-sm"
            onClick={() => {
              clearToken()
              navigate('/login')
            }}
            style={{ marginLeft: 8 }}
          >
            Sign out
          </button>
        </div>
      </div>

      <div className="card">
        <div style={{ display: 'flex', gap: 10, alignItems: 'center', marginBottom: 12 }}>
          <label style={{ fontWeight: 600, fontSize: 13, color: '#475569' }}>
            Table:
          </label>
          <select
            value={tableKey}
            onChange={(e) => {
              setTableKey(e.target.value)
              setPage(1)
            }}
            style={{ padding: '6px 8px', borderRadius: 6, border: '1px solid #cbd5e1' }}
          >
            {TABLES.map((t) => (
              <option key={t.key} value={t.key}>
                {t.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="toolbar">
        <div className="search">
          <input
            placeholder="Search..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value)
              setPage(1)
            }}
          />
        </div>
        <button className="btn btn-secondary" onClick={openCreate}>
          + Add
        </button>
        <button className="btn btn-secondary" onClick={() => setImportOpen(true)}>
          Import
        </button>
        <button className="btn btn-secondary" onClick={exportTable}>
          Export CSV
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              {table!.columns.map((c) => (
                <th key={c.key}>{c.label}</th>
              ))}
              <th style={{ width: 120 }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={table!.columns.length + 1} className="empty">
                  No records found.
                </td>
              </tr>
            ) : (
              items.map((row) => (
                <tr key={row[table!.idField]}>
                  {table!.columns.map((c) => (
                    <td key={c.key}>{formatValue(row[c.key])}</td>
                  ))}
                  <td>
                    <button
                      className="btn btn-secondary btn-sm"
                      onClick={() => openEdit(row[table!.idField])}
                    >
                      Edit
                    </button>
                    <button
                      className="btn btn-danger btn-sm"
                      onClick={() => remove(row[table!.idField])}
                      style={{ marginLeft: 4 }}
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="pagination">
        <span>Showing {items.length} of {total}</span>
        <div>
          <button
            className="btn btn-secondary btn-sm"
            disabled={page === 1}
            onClick={() => setPage(page - 1)}
          >
            Prev
          </button>
          <button
            className="btn btn-secondary btn-sm"
            disabled={page * pageSize >= total}
            onClick={() => setPage(page + 1)}
          >
            Next
          </button>
        </div>
      </div>

      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        title={editing ? 'Edit Record' : 'Add Record'}
      >
        <form onSubmit={(e) => { e.preventDefault(); save() }}>
          {table!.createFields.map((f) => (
            <div key={f.name} className="field">
              <label>
                {f.label}
                {f.required && ' <span style="color:#dc2626">*</span>'}
              </label>
              {renderField(f)}
            </div>
          ))}
          {formError && <div className="alert alert-error">{formError}</div>}
          <div className="actions">
            <button type="button" className="btn btn-secondary" onClick={() => setOpen(false)}>
              Cancel
            </button>
            <button className="btn btn-primary" type="submit" disabled={saving}>
              {saving ? 'Saving...' : editing ? 'Update' : 'Create'}
            </button>
          </div>
        </form>
      </Dialog>

      <Dialog open={importOpen} onClose={() => setImportOpen(false)} title="Import CSV / XLSX">
        <div className="import-card card" style={{ padding: 16 }}>
          <div className="field">
            <label>File</label>
            <input type="file" accept=".csv,.xlsx" onChange={handleImportChange} />
          </div>
          <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13, cursor: 'pointer' }}>
            <input type="checkbox" checked={dryRun} onChange={(e) => setDryRun(e.target.checked)} />
            Dry run (preview only, no changes)
          </label>
          {importError && <div className="alert alert-error">{importError}</div>}
          {importReport && (
            <div className="card" style={{ marginTop: 12 }}>
              <h3>Import Report</h3>
              <p>
                {importReport.total_rows} rows &bull; {importReport.created} created &bull;{' '}
                {importReport.updated} updated &bull; {importReport.error_count} errors
              </p>
              {importReport.errors && importReport.errors.length > 0 && (
                <div>
                  <strong>Errors:</strong>
                  <ul style={{ marginTop: 6, paddingLeft: 20, fontSize: 12 }}>
                    {importReport.errors.map((e: any, i: number) => (
                      <li key={i}>
                        Row {e.row}: {e.field} &mdash; {e.message}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
          <div className="actions" style={{ marginTop: 12 }}>
            <button
              className="btn btn-secondary"
              onClick={() => setImportOpen(false)}
              disabled={importLoading}
            >
              Cancel
            </button>
            <button
              className="btn btn-primary"
              onClick={runImport}
              disabled={importLoading || !importFile}
            >
              {importLoading ? 'Importing...' : dryRun ? 'Preview' : 'Import'}
            </button>
          </div>
        </div>
      </Dialog>
    </div>
  )
}
