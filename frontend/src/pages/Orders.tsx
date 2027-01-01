import { useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import {
  ColumnDef,
  flexRender,
  getCoreRowModel,
  useReactTable,
} from '@tanstack/react-table'
import { api, apiDownload, apiForm } from '../api/client'
import { clearToken } from '../api/auth'
import { navigate } from '../App'

type Row = Record<string, any>
type Project = {
  project_id: string
  project_ref: string
  name: string
  fabricator_name?: string
  status: string
}
type Trace = {
  client_po: Row
  lines: Row[]
  fulfilment_pct: number
  warnings: Row[]
}

function DataTable({ data, columns }: { data: Row[]; columns: ColumnDef<Row, any>[] }) {
  const table = useReactTable({ data, columns, getCoreRowModel: getCoreRowModel() })
  return (
    <div className="table-wrap">
      <table>
        <thead>
          {table.getHeaderGroups().map((group) => (
            <tr key={group.id}>
              {group.headers.map((header) => (
                <th key={header.id}>
                  {header.isPlaceholder ? null : flexRender(header.column.columnDef.header, header.getContext())}
                </th>
              ))}
            </tr>
          ))}
        </thead>
        <tbody>
          {table.getRowModel().rows.length === 0 ? (
            <tr><td colSpan={columns.length} className="empty">No records found.</td></tr>
          ) : table.getRowModel().rows.map((row) => (
            <tr key={row.id}>
              {row.getVisibleCells().map((cell) => (
                <td key={cell.id}>{flexRender(cell.column.columnDef.cell, cell.getContext())}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

const fieldStyle = { display: 'flex', flexDirection: 'column' as const, gap: 4 }

export default function Orders() {
  const [tab, setTab] = useState('Projects')
  const [projects, setProjects] = useState<Project[]>([])
  const [clientPos, setClientPos] = useState<Row[]>([])
  const [vendorPos, setVendorPos] = useState<Row[]>([])
  const [roles, setRoles] = useState<string[]>([])
  const [projectId, setProjectId] = useState('')
  const [clientPoId, setClientPoId] = useState('')
  const [vendorPoId, setVendorPoId] = useState('')
  const [clientDetail, setClientDetail] = useState<Row | null>(null)
  const [vendorDetail, setVendorDetail] = useState<Row | null>(null)
  const [bom, setBom] = useState<Row[]>([])
  const [trace, setTrace] = useState<Trace | null>(null)
  const [projectDetail, setProjectDetail] = useState<Row | null>(null)
  const [clientRevisions, setClientRevisions] = useState<Row[]>([])
  const [vendorRevisions, setVendorRevisions] = useState<Row[]>([])
  const [deliveries, setDeliveries] = useState<Row[]>([])
  const [impactAlerts, setImpactAlerts] = useState<Row[]>([])
  const [reverseTrace, setReverseTrace] = useState<Row | null>(null)
  const [preview, setPreview] = useState<Row | null>(null)
  const [importFile, setImportFile] = useState<File | null>(null)
  const [importDryRun, setImportDryRun] = useState(true)
  const [importReport, setImportReport] = useState<Row | null>(null)
  const [projectForm, setProjectForm] = useState({ name: '', fabricator_name: '' })
  const [clientForm, setClientForm] = useState({
    po_no: '', item_kind: 'profile', item_code: '', finish_code: '', qty: '',
    length_mm: '', unit: 'pcs', rate: '', gst_pct: '18',
  })
  const [vendorForm, setVendorForm] = useState({
    vendor_code: '', item_kind: 'profile', item_code: '', finish_code: '',
    qty: '', length_mm: '', unit: 'kg', rate: '', gst_pct: '18',
    line_type: 'material', parent_line_id: '',
  })
  const [deliveryForm, setDeliveryForm] = useState({
    delivery_ref: '', delivery_date: new Date().toISOString().slice(0, 10),
    vendor_po_line_id: '', delivered_qty: '', lr_vehicle_no: '',
  })
  const [clientRevisionQty, setClientRevisionQty] = useState('')
  const [clientRevisionReason, setClientRevisionReason] = useState('')
  const [vendorRevisionRate, setVendorRevisionRate] = useState('')
  const [vendorRevisionReason, setVendorRevisionReason] = useState('')
  const [manualBom, setManualBom] = useState({ item_code: '', finish_code: '', qty: '', length_mm: '' })
  const [suggestion, setSuggestion] = useState<Row | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const canSales = roles.includes('admin') || roles.includes('sales_estimator')
  const canPurchase = roles.includes('admin') || roles.includes('purchase')

  async function loadLists() {
    const [projectPage, clientRows, vendorRows, currentUser] = await Promise.all([
      api<Row>('/projects?page_size=200'),
      api<Row[]>('/client-pos'),
      api<Row[]>('/vendor-pos'),
      api<Row>('/auth/me'),
    ])
    setProjects(projectPage.items)
    setClientPos(clientRows)
    setVendorPos(vendorRows)
    setRoles(currentUser.roles || [])
    if (!projectId && projectPage.items.length) setProjectId(projectPage.items[0].project_id)
  }

  useEffect(() => {
    loadLists().catch((err: Error) => setError(err.message))
    // Load once when the order screens open.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (!clientPoId) {
      setClientDetail(null)
      setTrace(null)
      setBom([])
      setClientRevisions([])
      return
    }
    Promise.all([
      api<Row>(`/client-pos/${clientPoId}`),
      api<Row[]>(`/client-pos/${clientPoId}/bom`),
      api<Trace>(`/client-pos/${clientPoId}/trace`),
      api<Row[]>(`/client-pos/${clientPoId}/revisions`),
    ]).then(([detail, bomLines, traceData, revisions]) => {
      setClientDetail(detail)
      setBom(bomLines)
      setTrace(traceData)
      setClientRevisions(revisions)
      setClientRevisionQty(String(detail.lines?.[0]?.qty ?? ''))
    }).catch((err: Error) => setError(err.message))
  }, [clientPoId])

  useEffect(() => {
    if (!vendorPoId) {
      setVendorDetail(null)
      setVendorRevisions([])
      return
    }
    Promise.all([
      api<Row>(`/vendor-pos/${vendorPoId}`),
      api<Row[]>(`/vendor-pos/${vendorPoId}/revisions`),
    ]).then(([detail, revisions]) => {
      setVendorDetail(detail)
      setVendorRevisions(revisions)
      setVendorRevisionRate(String(detail.lines?.[0]?.rate ?? ''))
    })
      .catch((err: Error) => setError(err.message))
  }, [vendorPoId])

  useEffect(() => {
    if (!projectId) {
      setProjectDetail(null)
      setImpactAlerts([])
      return
    }
    Promise.all([
      api<Row>(`/projects/${projectId}/detail`),
      api<Row[]>(`/impact-alerts?project_id=${encodeURIComponent(projectId)}`),
    ]).then(([detail, alerts]) => {
      setProjectDetail(detail)
      setImpactAlerts(alerts)
    }).catch((err: Error) => setError(err.message))
  }, [projectId])

  useEffect(() => {
    if (tab !== 'Deliveries') return
    const query = projectId ? `?project_id=${encodeURIComponent(projectId)}` : ''
    api<Row[]>(`/deliveries${query}`)
      .then(setDeliveries)
      .catch((err: Error) => setError(err.message))
  }, [tab, projectId])

  useEffect(() => {
    if (!vendorForm.item_code || vendorForm.line_type === 'service') {
      setSuggestion(null)
      return
    }
    const query = new URLSearchParams({
      item_kind: vendorForm.item_kind,
      item_code: vendorForm.item_code,
      unit: vendorForm.unit,
    })
    if (vendorForm.finish_code) query.set('finish_code', vendorForm.finish_code)
    api<Row>(`/vendor-rates/suggest?${query.toString()}`)
      .then((data) => setSuggestion(data.suggested))
      .catch(() => setSuggestion(null))
  }, [vendorForm.item_code, vendorForm.item_kind, vendorForm.finish_code, vendorForm.unit, vendorForm.line_type])

  async function run(action: () => Promise<void>) {
    setError('')
    setNotice('')
    try {
      await action()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Request failed')
    }
  }

  const projectColumns = useMemo<ColumnDef<Row, any>[]>(() => [
    { accessorKey: 'project_ref', header: 'Project' },
    { accessorKey: 'name', header: 'Name' },
    { accessorKey: 'fabricator_name', header: 'Fabricator' },
    { accessorKey: 'status', header: 'Status' },
    {
      id: 'open',
      header: 'Actions',
      cell: ({ row }) => <button className="btn btn-secondary btn-sm" onClick={() => {
        setProjectId(row.original.project_id)
        setTab('Trace')
      }}>Open trace</button>,
    },
  ], [])

  const clientColumns = useMemo<ColumnDef<Row, any>[]>(() => [
    { accessorKey: 'po_no', header: 'Client PO' },
    { accessorKey: 'project_ref', header: 'Project' },
    { accessorKey: 'status', header: 'Status' },
    { accessorKey: 'current_revision_no', header: 'Revision' },
    {
      id: 'open',
      header: 'Actions',
      cell: ({ row }) => <button className="btn btn-secondary btn-sm" onClick={() => {
        setClientPoId(row.original.client_po_id)
        setTab('Client POs')
      }}>Open</button>,
    },
  ], [])

  const vendorColumns = useMemo<ColumnDef<Row, any>[]>(() => [
    { accessorKey: 'po_no', header: 'Vendor PO' },
    { accessorKey: 'vendor_name', header: 'Vendor' },
    { accessorKey: 'project_ref', header: 'Project' },
    { accessorKey: 'status', header: 'Status' },
    {
      id: 'open',
      header: 'Actions',
      cell: ({ row }) => <button className="btn btn-secondary btn-sm" onClick={() => {
        setVendorPoId(row.original.vendor_po_id)
        setTab('Vendor POs')
      }}>Open</button>,
    },
  ], [])

  async function createProject(event: FormEvent) {
    event.preventDefault()
    const created = await api<Row>('/projects', {
      method: 'POST',
      body: JSON.stringify({ ...projectForm, status: 'active' }),
    })
    setProjectForm({ name: '', fabricator_name: '' })
    setProjectId(created.project_id)
    setNotice(`Created project ${created.project_ref}`)
    await loadLists()
  }

  async function createClientPo(event: FormEvent) {
    event.preventDefault()
    const created = await api<Row>('/client-pos', {
      method: 'POST',
      body: JSON.stringify({
        po_no: clientForm.po_no,
        project_id: projectId,
        lines: [{
          item_kind: clientForm.item_kind,
          item_code: clientForm.item_code,
          finish_code: clientForm.finish_code || null,
          qty: Number(clientForm.qty),
          length_mm: clientForm.length_mm ? Number(clientForm.length_mm) : null,
          unit: clientForm.unit,
          rate: clientForm.rate ? Number(clientForm.rate) : null,
          gst_pct: Number(clientForm.gst_pct),
        }],
      }),
    })
    setClientPoId(created.client_po_id)
    setClientForm({ ...clientForm, po_no: '', item_code: '', finish_code: '', qty: '', length_mm: '', rate: '' })
    setNotice(`Created client PO ${created.po_no}`)
    await loadLists()
  }

  async function importClientPo() {
    if (!importFile) return
    const body = new FormData()
    body.append('file', importFile)
    const report = await apiForm<Row>(`/client-pos/import?dry_run=${importDryRun}`, body)
    setImportReport(report)
    if (!importDryRun && report.created) {
      setNotice(`Imported ${report.created} client PO(s)`)
      await loadLists()
    }
  }

  async function generateBom() {
    if (!clientPoId) return
    const lines = await api<Row[]>(`/client-pos/${clientPoId}/bom`, { method: 'POST' })
    setBom(lines)
    setNotice(`BOM contains ${lines.length} line(s)`)
  }

  async function createManualBom(event: FormEvent) {
    event.preventDefault()
    const line = await api<Row>(`/projects/${projectId}/bom`, {
      method: 'POST',
      body: JSON.stringify({
        item_code: manualBom.item_code,
        finish_code: manualBom.finish_code || null,
        qty: Number(manualBom.qty),
        length_mm: manualBom.length_mm ? Number(manualBom.length_mm) : null,
        wastage_pct: 0,
      }),
    })
    setBom((current) => [...current, line])
    setManualBom({ item_code: '', finish_code: '', qty: '', length_mm: '' })
  }

  async function requestClientRevision(event: FormEvent) {
    event.preventDefault()
    if (!clientDetail) return
    const lines = clientDetail.lines.map((line: Row, index: number) => ({
      line_no: line.line_no || index + 1,
      item_kind: line.item_kind,
      item_code: line.item_code,
      finish_code: line.finish_code || null,
      qty: index === 0 ? Number(clientRevisionQty) : Number(line.qty),
      length_mm: line.length_mm,
      unit: line.unit,
      rate: line.rate,
      gst_pct: Number(line.gst_pct),
      state_code: line.state_code,
      notes: line.notes,
      status: line.status === 'cancelled' ? 'cancelled' : 'active',
    }))
    const revision = await api<Row>(`/client-pos/${clientPoId}/revisions`, {
      method: 'POST',
      body: JSON.stringify({ reason: clientRevisionReason, lines }),
    })
    setClientRevisions((current) => [revision, ...current])
    setClientRevisionReason('')
    setNotice(`Client PO revision ${revision.revision_no} is awaiting Sales approval`)
  }

  async function requestVendorRevision(event: FormEvent) {
    event.preventDefault()
    if (!vendorDetail) return
    const lines = vendorDetail.lines.map((line: Row, index: number) => ({
      line_no: line.line_no || index + 1,
      line_type: line.line_type,
      item_kind: line.item_kind,
      item_code: line.item_code,
      finish_code: line.finish_code || null,
      qty: Number(line.qty),
      length_mm: line.length_mm,
      unit: line.unit,
      rate: index === 0 ? Number(vendorRevisionRate) : line.rate,
      gst_pct: Number(line.gst_pct),
      state_code: line.state_code,
      parent_line_id: line.parent_line_id,
      notes: line.notes,
      status: line.status,
    }))
    const revision = await api<Row>(`/vendor-pos/${vendorPoId}/revisions`, {
      method: 'POST',
      body: JSON.stringify({ reason: vendorRevisionReason, lines }),
    })
    setVendorRevisions((current) => [revision, ...current])
    setVendorRevisionReason('')
    setNotice(`Vendor PO revision ${revision.revision_no} is awaiting Purchase approval`)
  }

  async function decideRevision(revisionId: string, kind: 'client' | 'vendor', approved: boolean) {
    await api(`/po-revisions/${revisionId}/${approved ? 'approve' : 'reject'}`, { method: 'POST' })
    if (kind === 'client') {
      setClientRevisions(await api<Row[]>(`/client-pos/${clientPoId}/revisions`))
      setClientDetail(await api<Row>(`/client-pos/${clientPoId}`))
      setTrace(await api<Trace>(`/client-pos/${clientPoId}/trace`))
      setBom(await api<Row[]>(`/client-pos/${clientPoId}/bom`))
    } else {
      setVendorRevisions(await api<Row[]>(`/vendor-pos/${vendorPoId}/revisions`))
      setVendorDetail(await api<Row>(`/vendor-pos/${vendorPoId}`))
    }
    setImpactAlerts(await api<Row[]>(`/impact-alerts?project_id=${encodeURIComponent(projectId)}`))
  }

  async function transitionClient(status: string) {
    if (!clientPoId) return
    const result = await api<Row>(`/client-pos/${clientPoId}/transition`, {
      method: 'POST',
      body: JSON.stringify({ status }),
    })
    setClientDetail(result)
    await loadLists()
  }

  async function previewAllocation(apply: boolean) {
    if (!clientPoId) return
    const result = await api<Row>(`/allocations/auto?apply=${apply}`, {
      method: 'POST',
      body: JSON.stringify({ client_po_id: clientPoId }),
    })
    setPreview(result)
    if (apply) {
      setNotice(`Created ${result.vendor_pos?.length || 0} draft vendor PO(s) and allocations`)
      await loadLists()
    }
  }

  async function createVendorPo(event: FormEvent) {
    event.preventDefault()
    const created = await api<Row>('/vendor-pos', {
      method: 'POST',
      body: JSON.stringify({
        project_id: projectId,
        vendor_code: vendorForm.vendor_code,
        lines: [{
          line_type: vendorForm.line_type,
          item_kind: vendorForm.line_type === 'service' ? 'service' : vendorForm.item_kind,
          item_code: vendorForm.item_code,
          finish_code: vendorForm.finish_code || null,
          qty: Number(vendorForm.qty),
          length_mm: vendorForm.length_mm ? Number(vendorForm.length_mm) : null,
          unit: vendorForm.unit,
          rate: vendorForm.rate ? Number(vendorForm.rate) : (suggestion?.rate ?? null),
          gst_pct: Number(vendorForm.gst_pct),
          parent_line_id: vendorForm.parent_line_id || null,
        }],
      }),
    })
    setVendorPoId(created.vendor_po_id)
    setNotice(`Created draft vendor PO ${created.po_no}`)
    setVendorPos((current) => [...current, created])
  }

  async function createDelivery(event: FormEvent) {
    event.preventDefault()
    if (!vendorPoId) throw new Error('Select a vendor PO first')
    const result = await api<Row>('/deliveries', {
      method: 'POST',
      body: JSON.stringify({
        delivery_ref: deliveryForm.delivery_ref,
        vendor_po_id: vendorPoId,
        delivery_date: deliveryForm.delivery_date,
        lr_vehicle_no: deliveryForm.lr_vehicle_no || null,
        lines: [{
          vendor_po_line_id: deliveryForm.vendor_po_line_id,
          delivered_qty: Number(deliveryForm.delivered_qty),
        }],
      }),
    })
    setNotice(`Recorded ${result.status} delivery ${result.delivery_ref}`)
    await loadLists()
    if (vendorPoId) setVendorDetail(await api<Row>(`/vendor-pos/${vendorPoId}`))
    if (clientPoId) setTrace(await api<Trace>(`/client-pos/${clientPoId}/trace`))
    const query = projectId ? `?project_id=${encodeURIComponent(projectId)}` : ''
    setDeliveries(await api<Row[]>(`/deliveries${query}`))
  }

  const selectedProject = projects.find((project) => project.project_id === projectId)
  const navItems = ['Projects', 'Client POs', 'Vendor POs', 'Allocations', 'Deliveries', 'Trace']

  return (
    <div className="main">
      <div className="topbar">
        <h1>Order chain &amp; traceability</h1>
        <div className="user-chip">
          <button className="btn btn-secondary btn-sm" onClick={() => navigate('/master')}>Master data</button>
          <button className="btn btn-secondary btn-sm" onClick={() => {
            clearToken()
            navigate('/login')
          }} style={{ marginLeft: 8 }}>Sign out</button>
        </div>
      </div>
      <div className="orders-nav">
        {navItems.map((item) => (
          <button key={item} className={`btn ${tab === item ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setTab(item)}>
            {item}
          </button>
        ))}
      </div>
      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}
      <div className="toolbar">
        <label className="field">
          Active project
          <select value={projectId} onChange={(event) => setProjectId(event.target.value)}>
            <option value="">Select project</option>
            {projects.map((project) => <option key={project.project_id} value={project.project_id}>
              {project.project_ref} — {project.name}
            </option>)}
          </select>
        </label>
        <label className="field">
          Client PO
          <select value={clientPoId} onChange={(event) => setClientPoId(event.target.value)}>
            <option value="">Select client PO</option>
            {clientPos.filter((po) => !projectId || po.project_id === projectId).map((po) => (
              <option key={po.client_po_id} value={po.client_po_id}>{po.po_no} ({po.status})</option>
            ))}
          </select>
        </label>
        <label className="field">
          Vendor PO
          <select value={vendorPoId} onChange={(event) => setVendorPoId(event.target.value)}>
            <option value="">Select vendor PO</option>
            {vendorPos.filter((po) => !projectId || po.project_id === projectId).map((po) => (
              <option key={po.vendor_po_id} value={po.vendor_po_id}>{po.po_no} ({po.status})</option>
            ))}
          </select>
        </label>
      </div>

      {tab === 'Projects' && <>
        <section className="card">
          <h3>Projects {selectedProject ? `— ${selectedProject.project_ref}` : ''}</h3>
          <DataTable data={projects} columns={projectColumns} />
          {projectDetail && <p>{projectDetail.fabricator_name || 'No fabricator'} · {projectDetail.status} · {projectDetail.client_pos.length} client PO(s) · {projectDetail.vendor_pos.length} vendor PO(s)</p>}
          {projectDetail && <DataTable data={projectDetail.client_pos} columns={[
            { accessorKey: 'po_no', header: 'Client PO' },
            { accessorKey: 'status', header: 'Status' },
            { accessorKey: 'current_revision_no', header: 'Revision' },
          ]} />}
        </section>
        {canSales && <form className="card" onSubmit={(event) => run(() => createProject(event))}>
          <h3>Create project</h3>
          <label style={fieldStyle}>Project name<input required value={projectForm.name} onChange={(e) => setProjectForm({ ...projectForm, name: e.target.value })} /></label>
          <label style={fieldStyle}>Fabricator name<input required value={projectForm.fabricator_name} onChange={(e) => setProjectForm({ ...projectForm, fabricator_name: e.target.value })} /></label>
          <p className="field-hint">The project reference is generated as FO-YY-NNN.</p>
          <button className="btn btn-primary" type="submit">Create project</button>
        </form>}
      </>}

      {tab === 'Client POs' && <>
        <section className="card">
          <h3>Client purchase orders</h3>
          <DataTable data={clientPos} columns={clientColumns} />
        </section>
        {canSales && <form className="card" onSubmit={(event) => run(() => createClientPo(event))}>
          <h3>Create client PO for {selectedProject?.project_ref || 'select a project'}</h3>
          <label style={fieldStyle}>Client PO no<input required value={clientForm.po_no} onChange={(e) => setClientForm({ ...clientForm, po_no: e.target.value })} /></label>
          <label style={fieldStyle}>Item kind<select value={clientForm.item_kind} onChange={(e) => setClientForm({ ...clientForm, item_kind: e.target.value })}>
            <option value="profile">Profile</option><option value="gasket">Gasket</option><option value="thermal_break">Thermal break</option>
          </select></label>
          <label style={fieldStyle}>Item code<input required value={clientForm.item_code} onChange={(e) => setClientForm({ ...clientForm, item_code: e.target.value })} /></label>
          <label style={fieldStyle}>Finish code<input value={clientForm.finish_code} onChange={(e) => setClientForm({ ...clientForm, finish_code: e.target.value })} /></label>
          <label style={fieldStyle}>Quantity<input required type="number" min="0.0001" step="any" value={clientForm.qty} onChange={(e) => setClientForm({ ...clientForm, qty: e.target.value })} /></label>
          <label style={fieldStyle}>Length (mm)<input type="number" min="0.0001" step="any" value={clientForm.length_mm} onChange={(e) => setClientForm({ ...clientForm, length_mm: e.target.value })} /></label>
          <label style={fieldStyle}>Unit<input required value={clientForm.unit} onChange={(e) => setClientForm({ ...clientForm, unit: e.target.value })} /></label>
          <label style={fieldStyle}>Rate<input type="number" min="0" step="any" value={clientForm.rate} onChange={(e) => setClientForm({ ...clientForm, rate: e.target.value })} /></label>
          <label style={fieldStyle}>GST %<input type="number" min="0" max="100" value={clientForm.gst_pct} onChange={(e) => setClientForm({ ...clientForm, gst_pct: e.target.value })} /></label>
          <button className="btn btn-primary" type="submit" disabled={!projectId}>Create draft PO</button>
        </form>}
        <section className="card">
          <h3>Client PO detail {clientDetail?.po_no || ''}</h3>
          {clientDetail ? <>
            <p>Status <span className="badge">{clientDetail.status}</span> · Rev {clientDetail.current_revision_no}</p>
            <DataTable data={clientDetail.lines || []} columns={[
              { accessorKey: 'line_no', header: 'Line' },
              { accessorKey: 'item_code', header: 'Item' },
              { accessorKey: 'finish_code', header: 'Finish' },
              { accessorKey: 'qty', header: 'Ordered' },
              { accessorKey: 'unit', header: 'Unit' },
              { accessorKey: 'status', header: 'Status' },
            ]} />
            {canSales && <div className="actions">
              <button className="btn btn-secondary" onClick={() => run(generateBom)}>Generate BOM</button>
              {clientDetail.status === 'draft' && <button className="btn btn-primary" onClick={() => run(() => transitionClient('confirmed'))}>Confirm</button>}
              {clientDetail.status === 'confirmed' && <button className="btn btn-primary" onClick={() => run(() => transitionClient('in_progress'))}>Start</button>}
              {clientDetail.status === 'in_progress' && <button className="btn btn-secondary" onClick={() => run(() => transitionClient('completed'))}>Complete</button>}
              {['draft', 'confirmed', 'in_progress'].includes(clientDetail.status) && <button className="btn btn-secondary" onClick={() => run(() => transitionClient('cancelled'))}>Cancel</button>}
            </div>}
            <h4>BOM</h4>
            <DataTable data={bom} columns={[
              { accessorKey: 'item_code', header: 'Item' },
              { accessorKey: 'finish_code', header: 'Finish' },
              { accessorKey: 'qty', header: 'Qty' },
              { accessorKey: 'weight_kg', header: 'Weight (kg)' },
              { accessorKey: 'coating_area_sqm', header: 'Coating area (m²)' },
            ]} />
            {canSales && <form className="inline-form" onSubmit={(event) => run(() => createManualBom(event))}>
              <h4>Add BOM line</h4>
              <label style={fieldStyle}>Item code<input required value={manualBom.item_code} onChange={(e) => setManualBom({ ...manualBom, item_code: e.target.value })} /></label>
              <label style={fieldStyle}>Finish<input value={manualBom.finish_code} onChange={(e) => setManualBom({ ...manualBom, finish_code: e.target.value })} /></label>
              <label style={fieldStyle}>Quantity<input required type="number" min="0.0001" step="any" value={manualBom.qty} onChange={(e) => setManualBom({ ...manualBom, qty: e.target.value })} /></label>
              <label style={fieldStyle}>Length (mm)<input type="number" min="0.0001" step="any" value={manualBom.length_mm} onChange={(e) => setManualBom({ ...manualBom, length_mm: e.target.value })} /></label>
              <button className="btn btn-secondary" type="submit" disabled={!projectId}>Add line</button>
            </form>}
            {canSales && <form className="inline-form" onSubmit={(event) => run(() => requestClientRevision(event))}>
              <h4>Request client PO revision</h4>
              <label style={fieldStyle}>Revision reason<input required value={clientRevisionReason} onChange={(e) => setClientRevisionReason(e.target.value)} /></label>
              <label style={fieldStyle}>First line quantity<input required type="number" min="0.0001" step="any" value={clientRevisionQty} onChange={(e) => setClientRevisionQty(e.target.value)} /></label>
              <button className="btn btn-secondary" type="submit">Submit revision</button>
            </form>}
            <h4>Revision history</h4>
            <DataTable data={clientRevisions} columns={[
              { accessorKey: 'revision_no', header: 'Revision' },
              { accessorKey: 'reason', header: 'Reason' },
              { accessorKey: 'approval_status', header: 'Approval' },
              {
                id: 'decision', header: 'Action',
                cell: ({ row }) => canSales && row.original.approval_status === 'pending' ?
                  <div className="actions">
                    <button className="btn btn-primary btn-sm" onClick={() => run(() => decideRevision(row.original.po_revision_id, 'client', true))}>Approve</button>
                    <button className="btn btn-secondary btn-sm" onClick={() => run(() => decideRevision(row.original.po_revision_id, 'client', false))}>Reject</button>
                  </div> : null,
              },
            ]} />
          </> : <p>Select a client PO to inspect its lines and BOM.</p>}
        </section>
        {canSales && <section className="card">
          <h3>Import client POs (CSV/XLSX)</h3>
          <div className="toolbar">
            <input type="file" accept=".csv,.xlsx" onChange={(e) => setImportFile(e.target.files?.[0] || null)} />
            <label><input type="checkbox" checked={importDryRun} onChange={(e) => setImportDryRun(e.target.checked)} /> Dry run</label>
            <button className="btn btn-primary" disabled={!importFile} onClick={() => run(importClientPo)}>Preview / import</button>
          </div>
          {importReport && <p>{importReport.rows_seen} rows · {importReport.po_count} PO(s) · {importReport.created} created · {importReport.errors?.length || 0} errors</p>}
          {importReport?.errors?.map((item: Row, index: number) => <p key={index} className="alert alert-error">Row {item.row}: {item.field} — {item.message}</p>)}
        </section>}
      </>}

      {tab === 'Vendor POs' && <>
        <section className="card"><h3>Vendor purchase orders</h3><DataTable data={vendorPos} columns={vendorColumns} /></section>
        {canPurchase && <form className="card" onSubmit={(event) => run(() => createVendorPo(event))}>
          <h3>Create vendor PO for {selectedProject?.project_ref || 'select a project'}</h3>
          <label style={fieldStyle}>Vendor code<input required value={vendorForm.vendor_code} onChange={(e) => setVendorForm({ ...vendorForm, vendor_code: e.target.value })} /></label>
          <label style={fieldStyle}>Line type<select value={vendorForm.line_type} onChange={(e) => setVendorForm({ ...vendorForm, line_type: e.target.value })}>
            <option value="material">Material</option><option value="service">Coating service</option>
          </select></label>
          <label style={fieldStyle}>Item kind<select value={vendorForm.line_type === 'service' ? 'service' : vendorForm.item_kind} disabled={vendorForm.line_type === 'service'} onChange={(e) => setVendorForm({ ...vendorForm, item_kind: e.target.value })}>
            <option value="profile">Profile</option><option value="gasket">Gasket</option><option value="thermal_break">Thermal break</option><option value="service">Service</option>
          </select></label>
          <label style={fieldStyle}>Item/service code<input required value={vendorForm.item_code} onChange={(e) => setVendorForm({ ...vendorForm, item_code: e.target.value })} /></label>
          <label style={fieldStyle}>Finish<input value={vendorForm.finish_code} onChange={(e) => setVendorForm({ ...vendorForm, finish_code: e.target.value })} /></label>
          {vendorForm.line_type === 'service' && <label style={fieldStyle}>Parent material line ID<input required value={vendorForm.parent_line_id} onChange={(e) => setVendorForm({ ...vendorForm, parent_line_id: e.target.value })} /></label>}
          <label style={fieldStyle}>Quantity<input required type="number" min="0.0001" step="any" value={vendorForm.qty} onChange={(e) => setVendorForm({ ...vendorForm, qty: e.target.value })} /></label>
          <label style={fieldStyle}>Length (mm)<input type="number" min="0.0001" step="any" value={vendorForm.length_mm} onChange={(e) => setVendorForm({ ...vendorForm, length_mm: e.target.value })} /></label>
          <label style={fieldStyle}>Unit<input required value={vendorForm.unit} onChange={(e) => setVendorForm({ ...vendorForm, unit: e.target.value })} /></label>
          <label style={fieldStyle}>Rate override<input type="number" min="0" step="any" value={vendorForm.rate} onChange={(e) => setVendorForm({ ...vendorForm, rate: e.target.value })} /></label>
          <label style={fieldStyle}>GST %<input type="number" min="0" max="100" value={vendorForm.gst_pct} onChange={(e) => setVendorForm({ ...vendorForm, gst_pct: e.target.value })} /></label>
          {suggestion && !vendorForm.rate && <p className="field-hint">Suggested {suggestion.vendor_code} · {suggestion.rate}/{suggestion.unit} · {suggestion.lead_time_days ?? '—'} day lead time</p>}
          <button className="btn btn-primary" type="submit" disabled={!projectId}>Create draft vendor PO</button>
        </form>}
        <section className="card">
          <h3>Vendor PO detail {vendorDetail?.po_no || ''}</h3>
          {vendorDetail ? <>
            <p>{vendorDetail.vendor_name} · <span className="badge">{vendorDetail.status}</span></p>
            <DataTable data={vendorDetail.lines || []} columns={[
              { accessorKey: 'line_no', header: 'Line' },
              { accessorKey: 'line_type', header: 'Type' },
              { accessorKey: 'item_code', header: 'Item' },
              { accessorKey: 'finish_code', header: 'Finish' },
              { accessorKey: 'qty', header: 'Qty' },
              { accessorKey: 'rate', header: 'Rate' },
              { accessorKey: 'gst_pct', header: 'GST %' },
              { id: 'gst', header: 'CGST / SGST / IGST', cell: ({ row }) => {
                const gst = row.original.gst_breakdown || {}
                return `${gst.cgst_pct ?? 0} / ${gst.sgst_pct ?? 0} / ${gst.igst_pct ?? 0}`
              } },
            ]} />
            {canPurchase && <div className="actions">
              {vendorDetail.status === 'draft' && <button className="btn btn-secondary" onClick={() => run(async () => {
                await api(`/vendor-pos/${vendorPoId}/submit`, { method: 'POST' })
                await loadLists()
                setVendorDetail(await api<Row>(`/vendor-pos/${vendorPoId}`))
              })}>Submit for approval</button>}
              {vendorDetail.status === 'pending_approval' && <button className="btn btn-primary" onClick={() => run(async () => {
                await api(`/vendor-pos/${vendorPoId}/approve`, { method: 'POST' })
                await loadLists()
                setVendorDetail(await api<Row>(`/vendor-pos/${vendorPoId}`))
              })}>Approve / issue</button>}
              {!['delivered', 'cancelled'].includes(vendorDetail.status) && <button className="btn btn-secondary" onClick={() => run(async () => {
                await api(`/vendor-pos/${vendorPoId}/cancel`, { method: 'POST' })
                await loadLists()
                setVendorDetail(await api<Row>(`/vendor-pos/${vendorPoId}`))
              })}>Cancel</button>}
            </div>}
            {canPurchase && <form className="inline-form" onSubmit={(event) => run(() => requestVendorRevision(event))}>
              <h4>Request vendor PO revision</h4>
              <label style={fieldStyle}>Revision reason<input required value={vendorRevisionReason} onChange={(e) => setVendorRevisionReason(e.target.value)} /></label>
              <label style={fieldStyle}>First line rate<input required type="number" min="0" step="any" value={vendorRevisionRate} onChange={(e) => setVendorRevisionRate(e.target.value)} /></label>
              <button className="btn btn-secondary" type="submit">Submit revision</button>
            </form>}
            <h4>Revision history</h4>
            <DataTable data={vendorRevisions} columns={[
              { accessorKey: 'revision_no', header: 'Revision' },
              { accessorKey: 'reason', header: 'Reason' },
              { accessorKey: 'approval_status', header: 'Approval' },
              {
                id: 'decision', header: 'Action',
                cell: ({ row }) => canPurchase && row.original.approval_status === 'pending' ?
                  <div className="actions">
                    <button className="btn btn-primary btn-sm" onClick={() => run(() => decideRevision(row.original.po_revision_id, 'vendor', true))}>Approve</button>
                    <button className="btn btn-secondary btn-sm" onClick={() => run(() => decideRevision(row.original.po_revision_id, 'vendor', false))}>Reject</button>
                  </div> : null,
              },
            ]} />
          </> : <p>Select a vendor PO to view details and approvals.</p>}
        </section>
      </>}

      {tab === 'Allocations' && <section className="card">
        <h3>Auto-allocation preview</h3>
        <p>Preview selects the lowest valid vendor rate (lead time breaks ties) and consolidates matching item/finish/unit lines. Draft reservations do not count as allocated until their vendor PO is issued.</p>
        <div className="actions">
          <button className="btn btn-secondary" disabled={!clientPoId || !canPurchase} onClick={() => run(() => previewAllocation(false))}>Preview</button>
          <button className="btn btn-primary" disabled={!clientPoId || !canPurchase || !preview || preview.applied} onClick={() => run(() => previewAllocation(true))}>Create draft POs &amp; allocations</button>
        </div>
        {preview?.groups?.length ? <DataTable data={preview.groups} columns={[
          { accessorKey: 'vendor_code', header: 'Vendor' },
          { accessorKey: 'item_code', header: 'Item' },
          { accessorKey: 'finish_code', header: 'Finish' },
          { accessorKey: 'qty', header: 'Combined qty' },
          { accessorKey: 'rate', header: 'Rate' },
          { id: 'lines', header: 'Client lines', cell: ({ row }) => row.original.source_lines.map((line: Row) => line.line_no).join(', ') },
        ]} /> : <p>{preview ? 'No auto-allocatable lines.' : 'Select a client PO and preview suggestions.'}</p>}
        {preview?.warnings?.map((warning: Row, index: number) => <p key={index} className="alert alert-error">Line {warning.line_no}: {warning.message}</p>)}
        {clientPoId && <p>Unallocated quantity report (issued POs only): {trace?.lines?.filter((line) => Number(line.unallocated_qty) > 0).length || 0} client line(s) have a shortage.</p>}
      </section>}

      {tab === 'Deliveries' && <section className="card">
        <h3>Record delivery</h3>
        {!canPurchase && <p>Purchase role is required to record deliveries.</p>}
        {vendorDetail && <form className="card" onSubmit={(event) => run(() => createDelivery(event))}>
          <label style={fieldStyle}>Delivery / challan reference<input required value={deliveryForm.delivery_ref} onChange={(e) => setDeliveryForm({ ...deliveryForm, delivery_ref: e.target.value })} /></label>
          <label style={fieldStyle}>Delivery date<input required type="date" value={deliveryForm.delivery_date} onChange={(e) => setDeliveryForm({ ...deliveryForm, delivery_date: e.target.value })} /></label>
          <label style={fieldStyle}>Vendor PO line<select required value={deliveryForm.vendor_po_line_id} onChange={(e) => setDeliveryForm({ ...deliveryForm, vendor_po_line_id: e.target.value })}>
            <option value="">Select line</option>
            {(vendorDetail.lines || []).filter((line: Row) => line.status !== 'cancelled').map((line: Row) => <option key={line.vendor_po_line_id} value={line.vendor_po_line_id}>
              #{line.line_no} {line.item_code} · ordered {line.qty} {line.unit}
            </option>)}
          </select></label>
          <label style={fieldStyle}>Delivered qty<input required type="number" min="0.0001" step="any" value={deliveryForm.delivered_qty} onChange={(e) => setDeliveryForm({ ...deliveryForm, delivered_qty: e.target.value })} /></label>
          <label style={fieldStyle}>LR / vehicle no.<input value={deliveryForm.lr_vehicle_no} onChange={(e) => setDeliveryForm({ ...deliveryForm, lr_vehicle_no: e.target.value })} /></label>
          <button className="btn btn-primary" type="submit" disabled={!canPurchase || !vendorPoId || !['issued', 'partially_delivered'].includes(vendorDetail.status)}>Record delivery</button>
        </form>}
        {!vendorDetail && <p>Select an issued vendor PO to record its deliveries.</p>}
        <h3>Delivery history</h3>
        <DataTable data={deliveries} columns={[
          { accessorKey: 'delivery_ref', header: 'Delivery' },
          { accessorKey: 'delivery_date', header: 'Date' },
          { accessorKey: 'vendor_po_no', header: 'Vendor PO' },
          { id: 'lines', header: 'Lines / qty', cell: ({ row }) => row.original.lines.map((line: Row) => line.delivered_qty).join(', ') },
          { accessorKey: 'lr_vehicle_no', header: 'LR / vehicle' },
          { accessorKey: 'status', header: 'Status' },
        ]} />
      </section>}

      {tab === 'Trace' && <section className="card">
        <div className="trace-heading">
          <div><h3>Trace view {trace?.client_po?.po_no || ''}</h3><p>Client fulfilment: {Number(trace?.fulfilment_pct || 0).toFixed(1)}%</p></div>
          {clientPoId && <button className="btn btn-secondary" onClick={() => run(() => apiDownload(`/client-pos/${clientPoId}/trace/export`, 'po-trace.xlsx'))}>Export Excel</button>}
        </div>
        {trace?.warnings?.map((warning, index) => <p key={index} className="alert alert-error">{warning.message}</p>)}
        {trace ? trace.lines.map((line) => <div className="trace-line card" key={line.client_po_line_id}>
          <div className="trace-line-heading">
            <strong>Client line {line.line_no}: {line.item_code} {line.finish_code ? `· ${line.finish_code}` : ''}</strong>
            <span className="badge">{line.status}</span>
          </div>
          <p>Ordered {line.qty} {line.unit} · allocated {line.allocated_qty} · delivered {line.delivered_qty} · short {line.unallocated_qty}</p>
          {line.bom_lines?.map((bomLine: Row) => <p className="trace-child" key={bomLine.bom_line_id}>BOM: {bomLine.item_code} · {bomLine.qty} · weight {bomLine.weight_kg ?? '—'} kg</p>)}
          {line.vendor_lines?.map((vendorLine: Row) => <div className="trace-child" key={vendorLine.vendor_po_line_id}>
            <p>Material: {vendorLine.vendor_po_no} line {vendorLine.line_no} · {vendorLine.item_code} · {vendorLine.allocation_qty} allocated / {vendorLine.delivered_qty} delivered · {vendorLine.vendor_po_status}</p>
            {vendorLine.deliveries.map((delivery: Row, index: number) => <p className="trace-child" key={`${delivery.delivery_ref}-${index}`}>Delivery {delivery.delivery_ref} · {delivery.qty} · {delivery.date} · {delivery.status}</p>)}
            {vendorLine.coating_lines.map((coating: Row) => <p className="trace-child" key={coating.vendor_po_line_id}>Coating: {coating.vendor_po_no} line {coating.line_no} · {coating.item_code} · {coating.delivered_qty} delivered · {coating.vendor_po_status}</p>)}
            <button className="btn btn-secondary btn-sm" onClick={() => run(async () => {
              setReverseTrace(await api<Row>(`/vendor-po-lines/${vendorLine.vendor_po_line_id}/trace`))
            })}>Reverse lookup</button>
          </div>)}
        </div>) : <p>Select a client PO to view its complete chain.</p>}
        {reverseTrace && <section className="card">
          <h4>Vendor line reverse lookup: {reverseTrace.vendor_line.vendor_po_no} line {reverseTrace.vendor_line.line_no}</h4>
          <DataTable data={reverseTrace.client_lines} columns={[
            { accessorKey: 'client_po_no', header: 'Client PO' },
            { accessorKey: 'line_no', header: 'Client line' },
            { accessorKey: 'item_code', header: 'Item' },
            { accessorKey: 'finish_code', header: 'Finish' },
            { accessorKey: 'allocated_qty', header: 'Allocated qty' },
            { accessorKey: 'client_po_status', header: 'Status' },
          ]} />
        </section>}
        {impactAlerts.length > 0 && <section className="card">
          <h4>Open impact alerts</h4>
          {impactAlerts.map((alert) => <p key={alert.impact_alert_id} className="alert alert-error">{alert.message}</p>)}
        </section>}
        {projectId && <p><button className="btn btn-secondary" onClick={() => run(async () => {
          const data = await api<Row>(`/projects/${projectId}/trace`)
          setNotice(`${data.client_pos.length} client PO trace(s) loaded for ${data.project.project_ref}`)
        })}>Check full project trace</button></p>}
      </section>}
    </div>
  )
}
