"""Add area_m2_per_m to profiles

Adds a nullable ``area_m2_per_m`` column to ``profiles`` so coating quantity
can be expressed in square metres (m2) when the profile's surface area per
linear metre is known.

Revision ID: f834f644bbcb
Revises: 0001_stage1_initial
Create Date: 2027-01-02 00:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = 'f834f644bbcb'
down_revision = '0001_stage1_initial'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'profiles',
        sa.Column('area_m2_per_m', sa.Numeric(precision=10, scale=4), nullable=True),
    )


def downgrade() -> None:
    op.drop_column('profiles', 'area_m2_per_m')
