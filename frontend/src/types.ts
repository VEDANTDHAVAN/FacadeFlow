export interface User {
  user_id: string
  email: string
  name: string
  roles: string[]
  is_active: boolean
}

export interface Paged<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export interface ColumnDef {
  key: string
  label: string
}

export interface FieldDef {
  name: string
  label: string
  type: 'text' | 'number' | 'date' | 'select' | 'multiselect' | 'textarea' | 'boolean'
  options?: string[]
  required?: boolean
}

export interface TableConfig {
  key: string
  label: string
  endpoint: string
  idField: string
  columns: ColumnDef[]
  createFields: FieldDef[]
  updateFields?: FieldDef[]
  // optional transform for display of complex fields
  displayTransform?: (row: any) => Record<string, any>
}

export const TABLES: TableConfig[] = [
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
      { name: 'project_ref', label: 'Project Ref', type: 'text', required: true },
      { name: 'name', label: 'Name', type: 'text', required: true },
      { name: 'fabricator_name', label: 'Fabricator Name', type: 'text' },
      { name: 'status', label: 'Status', type: 'select', options: ['active', 'on_hold', 'closed'], required: true },
      { name: 'start_date', label: 'Start Date', type: 'date' },
      { name: 'notes', label: 'Notes', type: 'textarea' },
    ],
  },
]

export function tableForKey(key: string): TableConfig | undefined {
  return TABLES.find((t) => t.key === key)
}
