"""Stage 1 initial schema

Creates master data, order chain, platform (users/roles/audit), document and
parser tables per docs/architecture/01-er-diagram.md. All FKs, unique
constraints and check constraints are declared explicitly so the traceability
invariants are enforced in the database.

Revision ID: 0001_stage1_initial
Revises:
Create Date: 2027-01-01 00:00:00
"""
from alembic import op
import sqlalchemy as sa
import uuid


revision = '0001_stage1_initial'
down_revision = None
branch_labels = None
depends_on = None


def _utcnow():
    return sa.text("now()")


def upgrade() -> None:
    # ---- platform: roles, users, user_roles, audit_log ----
    op.create_table(
        'roles',
        sa.Column('role_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('code', sa.String(length=50), unique=True, nullable=False, index=True),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
    )

    op.create_table(
        'users',
        sa.Column('user_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('email', sa.String(length=255), unique=True, nullable=False, index=True),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default=sa.text('false'), index=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        'user_roles',
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.user_id', ondelete='CASCADE'), primary_key=True),
        sa.Column('role_id', sa.Uuid(), sa.ForeignKey('roles.role_id', ondelete='CASCADE'), primary_key=True),
    )
    op.create_index('ix_user_roles_role_id', 'user_roles', ['role_id'])

    op.create_table(
        'audit_log',
        sa.Column('audit_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('entity_type', sa.String(length=100), nullable=False),
        sa.Column('entity_id', sa.String(length=100), nullable=False),
        sa.Column('action', sa.String(length=50), nullable=False),
        sa.Column('actor_user_id', sa.Uuid(), sa.ForeignKey('users.user_id'), nullable=True),
        sa.Column('before_json', sa.JSON(), nullable=True),
        sa.Column('after_json', sa.JSON(), nullable=True),
        sa.Column('request_id', sa.String(length=100), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index('ix_audit_entity', 'audit_log', ['entity_type', 'entity_id'])
    op.create_index('ix_audit_created', 'audit_log', ['created_at'])
    op.create_index('ix_audit_actor', 'audit_log', ['actor_user_id', 'created_at'])
    op.create_index('ix_audit_request', 'audit_log', ['request_id'])

    # ---- master data ----
    op.create_table(
        'systems',
        sa.Column('system_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('system_code', sa.String(length=100), unique=True, nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default=sa.text('false'), index=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        'finishes',
        sa.Column('finish_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('finish_code', sa.String(length=100), unique=True, nullable=False),
        sa.Column('type', sa.String(length=30), nullable=False),
        sa.Column('ral_or_spec', sa.String(length=150), nullable=True),
        sa.Column('gloss', sa.String(length=100), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default=sa.text('false'), index=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("type in ('powder', 'anodised')", name='ck_finishes_type'),
    )

    op.create_table(
        'service_items',
        sa.Column('service_item_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('service_code', sa.String(length=100), unique=True, nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('category', sa.String(length=60), nullable=False),
        sa.Column('unit', sa.String(length=20), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default=sa.text('false'), index=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("unit in ('kg', 'm', 'pcs', 'roll', 'sqm')", name='ck_service_items_unit'),
    )

    op.create_table(
        'vendors',
        sa.Column('vendor_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('vendor_code', sa.String(length=100), unique=True, nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('gstin', sa.String(length=20), nullable=True),
        sa.Column('category', sa.String(length=40), nullable=False),
        sa.Column('city', sa.String(length=100), nullable=True),
        sa.Column('contact_name', sa.String(length=200), nullable=True),
        sa.Column('phone', sa.String(length=80), nullable=True),
        sa.Column('email', sa.String(length=255), nullable=True),
        sa.Column('payment_terms', sa.String(length=150), nullable=True),
        sa.Column('lead_time_days', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default=sa.text('false'), index=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("category in ('extrusion', 'powder_coating', 'gasket', 'thermal_break')", name='ck_vendors_category'),
        sa.CheckConstraint('lead_time_days >= 0', name='ck_vendors_lead_time'),
        sa.Index('ix_vendors_category', 'category'),
    )

    op.create_table(
        'profiles',
        sa.Column('profile_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('die_no', sa.String(length=100), unique=True, nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('system_id', sa.Uuid(), sa.ForeignKey('systems.system_id'), nullable=False),
        sa.Column('weight_kg_per_m', sa.Numeric(precision=10, scale=3), nullable=False),
        sa.Column('std_length_mm', sa.Integer(), nullable=False),
        sa.Column('vendor_default_id', sa.Uuid(), sa.ForeignKey('vendors.vendor_id'), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default=sa.text('false'), index=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint('weight_kg_per_m > 0', name='ck_profiles_weight'),
        sa.CheckConstraint('std_length_mm > 0', name='ck_profiles_length'),
        sa.Index('ix_profiles_system', 'system_id'),
    )

    op.create_table(
        'profile_allowed_finishes',
        sa.Column('profile_id', sa.Uuid(), sa.ForeignKey('profiles.profile_id', ondelete='CASCADE'), primary_key=True),
        sa.Column('finish_id', sa.Uuid(), sa.ForeignKey('finishes.finish_id', ondelete='CASCADE'), primary_key=True),
    )
    op.create_index('ix_profile_allowed_finishes_finish_id', 'profile_allowed_finishes', ['finish_id'])

    op.create_table(
        'gaskets',
        sa.Column('gasket_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('item_code', sa.String(length=100), unique=True, nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('system_id', sa.Uuid(), sa.ForeignKey('systems.system_id'), nullable=False),
        sa.Column('material', sa.String(length=100), nullable=True),
        sa.Column('unit', sa.String(length=20), nullable=False),
        sa.Column('std_length_m', sa.Numeric(precision=10, scale=3), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default=sa.text('false'), index=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("unit in ('kg', 'm', 'pcs', 'roll', 'sqm')", name='ck_gaskets_unit'),
        sa.CheckConstraint('std_length_m > 0', name='ck_gaskets_length'),
        sa.Index('ix_gaskets_system', 'system_id'),
    )

    op.create_table(
        'thermal_breaks',
        sa.Column('thermal_break_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('item_code', sa.String(length=100), unique=True, nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('system_id', sa.Uuid(), sa.ForeignKey('systems.system_id'), nullable=False),
        sa.Column('material', sa.String(length=100), nullable=True),
        sa.Column('width_mm', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('std_length_mm', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default=sa.text('false'), index=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint('width_mm > 0', name='ck_thermal_width'),
        sa.CheckConstraint('std_length_mm > 0', name='ck_thermal_length'),
        sa.Index('ix_thermal_system', 'system_id'),
    )

    op.create_table(
        'vendor_rates',
        sa.Column('vendor_rate_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('vendor_id', sa.Uuid(), sa.ForeignKey('vendors.vendor_id', ondelete='CASCADE'), nullable=False),
        sa.Column('item_kind', sa.String(length=30), nullable=False, server_default=sa.text("'profile'")),
        sa.Column('item_code', sa.String(length=100), nullable=False),
        sa.Column('item_ref_id', sa.Uuid(), nullable=True),
        sa.Column('service_item_id', sa.Uuid(), sa.ForeignKey('service_items.service_item_id'), nullable=True),
        sa.Column('finish_id', sa.Uuid(), sa.ForeignKey('finishes.finish_id'), nullable=True),
        sa.Column('rate_inr', sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column('unit', sa.String(length=20), nullable=False),
        sa.Column('valid_from', sa.Date(), nullable=False),
        sa.Column('valid_to', sa.Date(), nullable=True),
        sa.Column('source', sa.String(length=30), nullable=False, server_default=sa.text("'import'")),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default=sa.text('false'), index=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint('rate_inr >= 0', name='ck_vendor_rates_rate'),
        sa.CheckConstraint("unit in ('kg', 'm', 'pcs', 'roll', 'sqm')", name='ck_vendor_rates_unit'),
        sa.CheckConstraint('valid_to is null or valid_to >= valid_from', name='ck_vendor_rates_dates'),
        sa.CheckConstraint("item_kind in ('profile', 'gasket', 'thermal_break', 'service')", name='ck_vendor_rates_kind'),
        sa.Index('ix_vendor_rates_lookup', 'vendor_id', 'item_code', 'finish_id', 'valid_from'),
    )

    op.create_table(
        'fabricators',
        sa.Column('fabricator_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('name', sa.String(length=255), unique=True, nullable=False),
        sa.Column('gstin', sa.String(length=20), nullable=True),
        sa.Column('city', sa.String(length=100), nullable=True),
        sa.Column('contact_name', sa.String(length=200), nullable=True),
        sa.Column('phone', sa.String(length=80), nullable=True),
        sa.Column('email', sa.String(length=255), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default=sa.text('false'), index=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        'projects',
        sa.Column('project_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('project_ref', sa.String(length=100), unique=True, nullable=False),
        sa.Column('fabricator_id', sa.Uuid(), sa.ForeignKey('fabricators.fabricator_id'), nullable=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('status', sa.String(length=30), nullable=False, server_default=sa.text("'active'")),
        sa.Column('start_date', sa.Date(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default=sa.text('false'), index=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Index('ix_projects_fabricator', 'fabricator_id'),
        sa.Index('ix_projects_status', 'status'),
    )

    # ---- order chain ----
    op.create_table(
        'client_pos',
        sa.Column('client_po_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('po_no', sa.String(length=100), unique=True, nullable=False),
        sa.Column('internal_ref', sa.String(length=100), unique=True, nullable=True),
        sa.Column('po_date', sa.Date(), nullable=True),
        sa.Column('fabricator_id', sa.Uuid(), sa.ForeignKey('fabricators.fabricator_id'), nullable=True),
        sa.Column('project_id', sa.Uuid(), sa.ForeignKey('projects.project_id'), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=False, server_default=sa.text("'active'")),
        sa.Column('current_revision_no', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default=sa.text('false'), index=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint('current_revision_no >= 0', name='ck_client_pos_rev'),
        sa.Index('ix_client_pos_project', 'project_id'),
    )

    op.create_table(
        'client_po_lines',
        sa.Column('client_po_line_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('client_po_id', sa.Uuid(), sa.ForeignKey('client_pos.client_po_id', ondelete='CASCADE'), nullable=False),
        sa.Column('line_no', sa.Integer(), nullable=False),
        sa.Column('item_kind', sa.String(length=30), nullable=False, server_default=sa.text("'profile'")),
        sa.Column('item_code', sa.String(length=100), nullable=False),
        sa.Column('item_ref_id', sa.Uuid(), nullable=True),
        sa.Column('finish_id', sa.Uuid(), sa.ForeignKey('finishes.finish_id'), nullable=True),
        sa.Column('qty', sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column('length_mm', sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column('uom', sa.String(length=20), nullable=False),
        sa.Column('rate_inr', sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column('gst_pct', sa.Numeric(precision=5, scale=2), nullable=False, server_default=sa.text('18')),
        sa.Column('state_code', sa.String(length=2), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=False, server_default=sa.text("'active'")),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint('client_po_id', 'line_no', name='uq_client_po_lines_line'),
        sa.CheckConstraint('qty > 0', name='ck_client_po_lines_qty'),
        sa.CheckConstraint('length_mm IS NULL OR length_mm > 0', name='ck_client_po_lines_length'),
        sa.CheckConstraint('rate_inr IS NULL OR rate_inr >= 0', name='ck_client_po_lines_rate'),
        sa.CheckConstraint('gst_pct >= 0 AND gst_pct <= 100', name='ck_client_po_lines_gst'),
        sa.Index('ix_client_po_lines_po', 'client_po_id'),
        sa.Index('ix_client_po_lines_item', 'item_code'),
    )

    op.create_table(
        'vendor_pos',
        sa.Column('vendor_po_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('po_no', sa.String(length=100), unique=True, nullable=False),
        sa.Column('po_date', sa.Date(), nullable=True),
        sa.Column('vendor_id', sa.Uuid(), sa.ForeignKey('vendors.vendor_id'), nullable=False),
        sa.Column('project_id', sa.Uuid(), sa.ForeignKey('projects.project_id'), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=False, server_default=sa.text("'draft'")),
        sa.Column('current_revision_no', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default=sa.text('false'), index=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint('current_revision_no >= 0', name='ck_vendor_pos_rev'),
        sa.Index('ix_vendor_pos_project', 'project_id'),
        sa.Index('ix_vendor_pos_vendor', 'vendor_id'),
    )

    op.create_table(
        'vendor_po_lines',
        sa.Column('vendor_po_line_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('vendor_po_id', sa.Uuid(), sa.ForeignKey('vendor_pos.vendor_po_id', ondelete='CASCADE'), nullable=False),
        sa.Column('line_no', sa.Integer(), nullable=False),
        sa.Column('item_kind', sa.String(length=30), nullable=False, server_default=sa.text("'profile'")),
        sa.Column('item_code', sa.String(length=100), nullable=False),
        sa.Column('item_ref_id', sa.Uuid(), nullable=True),
        sa.Column('service_item_id', sa.Uuid(), sa.ForeignKey('service_items.service_item_id'), nullable=True),
        sa.Column('finish_id', sa.Uuid(), sa.ForeignKey('finishes.finish_id'), nullable=True),
        sa.Column('qty', sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column('length_mm', sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column('uom', sa.String(length=20), nullable=False),
        sa.Column('rate_inr', sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column('gst_pct', sa.Numeric(precision=5, scale=2), nullable=False, server_default=sa.text('18')),
        sa.Column('state_code', sa.String(length=2), nullable=True),
        sa.Column('parent_line_id', sa.Uuid(), sa.ForeignKey('vendor_po_lines.vendor_po_line_id'), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=False, server_default=sa.text("'open'")),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint('vendor_po_id', 'line_no', name='uq_vendor_po_lines_line'),
        sa.CheckConstraint('qty > 0', name='ck_vendor_po_lines_qty'),
        sa.CheckConstraint('length_mm IS NULL OR length_mm > 0', name='ck_vendor_po_lines_length'),
        sa.CheckConstraint('rate_inr IS NULL OR rate_inr >= 0', name='ck_vendor_po_lines_rate'),
        sa.CheckConstraint('gst_pct >= 0 AND gst_pct <= 100', name='ck_vendor_po_lines_gst'),
        sa.Index('ix_vendor_po_lines_po', 'vendor_po_id'),
        sa.Index('ix_vendor_po_lines_item', 'item_code'),
        sa.Index('ix_vendor_po_lines_parent', 'parent_line_id'),
    )

    op.create_table(
        'bom_lines',
        sa.Column('bom_line_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('project_id', sa.Uuid(), sa.ForeignKey('projects.project_id'), nullable=False),
        sa.Column('source_client_po_line_id', sa.Uuid(), sa.ForeignKey('client_po_lines.client_po_line_id'), nullable=True),
        sa.Column('item_kind', sa.String(length=30), nullable=False, server_default=sa.text("'profile'")),
        sa.Column('item_code', sa.String(length=100), nullable=False),
        sa.Column('item_ref_id', sa.Uuid(), nullable=True),
        sa.Column('finish_id', sa.Uuid(), sa.ForeignKey('finishes.finish_id'), nullable=True),
        sa.Column('qty', sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column('length_mm', sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column('wastage_pct', sa.Numeric(precision=5, scale=2), nullable=False, server_default=sa.text('0')),
        sa.Column('derived_qty', sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column('source', sa.String(length=30), nullable=False, server_default=sa.text("'manual'")),
        sa.Column('status', sa.String(length=30), nullable=False, server_default=sa.text("'draft'")),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint('qty > 0', name='ck_bom_lines_qty'),
        sa.Index('ix_bom_lines_project', 'project_id'),
        sa.Index('ix_bom_lines_client_line', 'source_client_po_line_id'),
    )

    op.create_table(
        'po_line_allocations',
        sa.Column('allocation_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('vendor_po_line_id', sa.Uuid(), sa.ForeignKey('vendor_po_lines.vendor_po_line_id', ondelete='CASCADE'), nullable=False),
        sa.Column('client_po_line_id', sa.Uuid(), sa.ForeignKey('client_po_lines.client_po_line_id', ondelete='CASCADE'), nullable=False),
        sa.Column('allocated_qty', sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column('allocated_length_mm', sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint('vendor_po_line_id', 'client_po_line_id', name='uq_po_alloc_pair'),
        sa.CheckConstraint('allocated_qty >= 0', name='ck_po_alloc_qty'),
        sa.CheckConstraint('allocated_length_mm IS NULL OR allocated_length_mm >= 0', name='ck_po_alloc_length'),
        sa.Index('ix_po_alloc_client', 'client_po_line_id'),
        sa.Index('ix_po_alloc_vendor', 'vendor_po_line_id'),
    )

    op.create_table(
        'po_revisions',
        sa.Column('po_revision_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('po_kind', sa.String(length=20), nullable=False),
        sa.Column('client_po_id', sa.Uuid(), sa.ForeignKey('client_pos.client_po_id'), nullable=True),
        sa.Column('vendor_po_id', sa.Uuid(), sa.ForeignKey('vendor_pos.vendor_po_id'), nullable=True),
        sa.Column('revision_no', sa.Integer(), nullable=False),
        sa.Column('revised_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('revised_by_user_id', sa.Uuid(), sa.ForeignKey('users.user_id'), nullable=True),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('before_snapshot', sa.JSON(), nullable=True),
        sa.Column('after_snapshot', sa.JSON(), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=False, server_default=sa.text("'applied'")),
        sa.Column('approval_status', sa.String(length=30), nullable=False, server_default=sa.text("'pending'")),
        sa.Column('approved_by_user_id', sa.Uuid(), sa.ForeignKey('users.user_id'), nullable=True),
        sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('po_kind', 'client_po_id', 'vendor_po_id', 'revision_no', name='uq_po_revision_no'),
        sa.CheckConstraint("po_kind in ('client', 'vendor')", name='ck_po_revision_kind'),
        sa.CheckConstraint("(po_kind = 'client' AND client_po_id IS NOT NULL AND vendor_po_id IS NULL) OR (po_kind = 'vendor' AND vendor_po_id IS NOT NULL AND client_po_id IS NULL)", name='ck_po_revision_target'),
        sa.CheckConstraint('revision_no > 0', name='ck_po_revision_number'),
        sa.Index('ix_po_rev_client', 'client_po_id'),
        sa.Index('ix_po_rev_vendor', 'vendor_po_id'),
    )

    op.create_table(
        'deliveries',
        sa.Column('delivery_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('delivery_ref', sa.String(length=100), unique=True, nullable=False),
        sa.Column('vendor_po_id', sa.Uuid(), sa.ForeignKey('vendor_pos.vendor_po_id'), nullable=True),
        sa.Column('vendor_id', sa.Uuid(), sa.ForeignKey('vendors.vendor_id'), nullable=True),
        sa.Column('project_id', sa.Uuid(), sa.ForeignKey('projects.project_id'), nullable=True),
        sa.Column('delivery_date', sa.Date(), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=False, server_default=sa.text("'planned'")),
        sa.Column('challan_ref', sa.String(length=100), nullable=True),
        sa.Column('lr_vehicle_no', sa.String(length=100), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("status in ('planned', 'partial', 'delivered', 'cancelled')", name='ck_deliveries_status'),
        sa.Index('ix_deliveries_vpo', 'vendor_po_id'),
        sa.Index('ix_deliveries_project', 'project_id'),
    )

    op.create_table(
        'delivery_lines',
        sa.Column('delivery_line_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('delivery_id', sa.Uuid(), sa.ForeignKey('deliveries.delivery_id', ondelete='CASCADE'), nullable=False),
        sa.Column('vendor_po_line_id', sa.Uuid(), sa.ForeignKey('vendor_po_lines.vendor_po_line_id'), nullable=False),
        sa.Column('delivered_qty', sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column('delivered_length_mm', sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column('remarks', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint('delivered_qty > 0', name='ck_delivery_lines_qty'),
        sa.Index('ix_delivery_lines_delivery', 'delivery_id'),
        sa.Index('ix_delivery_lines_vpo_line', 'vendor_po_line_id'),
    )

    # ---- parser tables (migrated now, no APIs yet in Stage 1) ----
    op.create_table(
        'mto_uploads',
        sa.Column('mto_upload_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('project_id', sa.Uuid(), sa.ForeignKey('projects.project_id'), nullable=True),
        sa.Column('client_po_id', sa.Uuid(), sa.ForeignKey('client_pos.client_po_id'), nullable=True),
        sa.Column('file_name', sa.String(length=255), nullable=False),
        sa.Column('file_type', sa.String(length=30), nullable=False),
        sa.Column('storage_key', sa.String(length=500), nullable=False),
        sa.Column('uploaded_by_user_id', sa.Uuid(), sa.ForeignKey('users.user_id'), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=False, server_default=sa.text("'uploaded'")),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Index('ix_mto_uploads_project', 'project_id'),
    )

    op.create_table(
        'mto_parse_runs',
        sa.Column('mto_parse_run_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('mto_upload_id', sa.Uuid(), sa.ForeignKey('mto_uploads.mto_upload_id', ondelete='CASCADE'), nullable=False),
        sa.Column('parser_version', sa.String(length=50), nullable=False),
        sa.Column('llm_provider', sa.String(length=50), nullable=True),
        sa.Column('llm_model', sa.String(length=100), nullable=True),
        sa.Column('prompt_version', sa.String(length=50), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=False, server_default=sa.text("'running'")),
        sa.Column('summary', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Index('ix_mto_parse_runs_upload', 'mto_upload_id'),
    )

    op.create_table(
        'mto_extracted_lines',
        sa.Column('mto_extracted_line_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('mto_parse_run_id', sa.Uuid(), sa.ForeignKey('mto_parse_runs.mto_parse_run_id', ondelete='CASCADE'), nullable=False),
        sa.Column('source_page', sa.Integer(), nullable=True),
        sa.Column('source_row', sa.Integer(), nullable=True),
        sa.Column('raw_text', sa.Text(), nullable=True),
        sa.Column('raw_fields', sa.JSON(), nullable=True),
        sa.Column('extracted_item_code', sa.String(length=100), nullable=True),
        sa.Column('extracted_description', sa.Text(), nullable=True),
        sa.Column('extracted_qty', sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column('extracted_length_mm', sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column('extracted_finish_code', sa.String(length=100), nullable=True),
        sa.Column('extracted_uom', sa.String(length=20), nullable=True),
        sa.Column('confidence', sa.Numeric(precision=4, scale=3), nullable=True),
        sa.Column('matched_item_id', sa.Uuid(), nullable=True),
        sa.Column('match_method', sa.String(length=30), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=False, server_default=sa.text("'needs_review'")),
        sa.Column('corrected_by_user_id', sa.Uuid(), sa.ForeignKey('users.user_id'), nullable=True),
        sa.Column('corrected_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('original_values', sa.JSON(), nullable=True),
        sa.Column('corrected_values', sa.JSON(), nullable=True),
        sa.Column('correction_reason', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Index('ix_mto_lines_run', 'mto_parse_run_id'),
        sa.Index('ix_mto_lines_status', 'status'),
    )

    # ---- documents ----
    op.create_table(
        'documents',
        sa.Column('document_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('project_id', sa.Uuid(), sa.ForeignKey('projects.project_id'), nullable=True),
        sa.Column('doc_type', sa.String(length=50), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('status', sa.String(length=30), nullable=False, server_default=sa.text("'active'")),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Index('ix_documents_project', 'project_id'),
    )

    op.create_table(
        'document_revisions',
        sa.Column('document_revision_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('document_id', sa.Uuid(), sa.ForeignKey('documents.document_id', ondelete='CASCADE'), nullable=False),
        sa.Column('revision_no', sa.Integer(), nullable=False),
        sa.Column('storage_key', sa.String(length=500), nullable=False),
        sa.Column('uploaded_by_user_id', sa.Uuid(), sa.ForeignKey('users.user_id'), nullable=True),
        sa.Column('uploaded_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Index('ix_document_revisions_doc', 'document_id'),
    )

    op.create_table(
        'approvals',
        sa.Column('approval_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('project_id', sa.Uuid(), sa.ForeignKey('projects.project_id'), nullable=True),
        sa.Column('entity_kind', sa.String(length=50), nullable=False),
        sa.Column('entity_id', sa.Uuid(), nullable=False),
        sa.Column('status', sa.String(length=30), nullable=False, server_default=sa.text("'pending'")),
        sa.Column('requested_by_user_id', sa.Uuid(), sa.ForeignKey('users.user_id'), nullable=True),
        sa.Column('decided_by_user_id', sa.Uuid(), sa.ForeignKey('users.user_id'), nullable=True),
        sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Index('ix_approvals_project', 'project_id'),
    )

    op.create_table(
        'impact_alerts',
        sa.Column('impact_alert_id', sa.Uuid(), primary_key=True, default=uuid.uuid4),
        sa.Column('project_id', sa.Uuid(), sa.ForeignKey('projects.project_id'), nullable=True),
        sa.Column('trigger_kind', sa.String(length=50), nullable=False),
        sa.Column('trigger_entity_id', sa.Uuid(), nullable=True),
        sa.Column('affected_entity_kind', sa.String(length=50), nullable=False),
        sa.Column('affected_entity_id', sa.Uuid(), nullable=True),
        sa.Column('severity', sa.String(length=20), nullable=False, server_default=sa.text("'warning'")),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default=sa.text("'open'")),
        sa.Column('resolved_by_user_id', sa.Uuid(), sa.ForeignKey('users.user_id'), nullable=True),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('details', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Index('ix_impact_alerts_project', 'project_id'),
        sa.Index('ix_impact_alerts_status', 'status'),
    )


def downgrade() -> None:
    op.drop_table('impact_alerts')
    op.drop_table('approvals')
    op.drop_table('document_revisions')
    op.drop_table('documents')
    op.drop_table('mto_extracted_lines')
    op.drop_table('mto_parse_runs')
    op.drop_table('mto_uploads')
    op.drop_table('delivery_lines')
    op.drop_table('deliveries')
    op.drop_table('po_revisions')
    op.drop_table('po_line_allocations')
    op.drop_table('bom_lines')
    op.drop_table('vendor_po_lines')
    op.drop_table('vendor_pos')
    op.drop_table('client_po_lines')
    op.drop_table('client_pos')
    op.drop_table('projects')
    op.drop_table('fabricators')
    op.drop_table('vendor_rates')
    op.drop_table('thermal_breaks')
    op.drop_table('gaskets')
    op.drop_table('profile_allowed_finishes')
    op.drop_table('profiles')
    op.drop_table('vendors')
    op.drop_table('service_items')
    op.drop_table('finishes')
    op.drop_table('systems')
    op.drop_table('audit_log')
    op.drop_table('user_roles')
    op.drop_table('users')
    op.drop_table('roles')
