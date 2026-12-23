"""add organization ownership to crm and sales

Revision ID: 1b1b57127ddd
Revises: 733509168183
Create Date: 2026-12-22 07:21:33.260602

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1b1b57127ddd'
down_revision: Union[str, Sequence[str], None] = '733509168183'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add organization ownership using SQLite-compatible DDL."""
    bind = op.get_bind()

    tables = [
        ("crm_clients", "fk_crm_clients_organization_id_organizations"),
        ("crm_leads", "fk_crm_leads_organization_id_organizations"),
        ("sales_opportunities", "fk_sales_opportunities_organization_id_organizations"),
        ("sales_quotations", "fk_sales_quotations_organization_id_organizations"),
    ]

    for table, constraint_name in tables:
        if bind.dialect.name == "sqlite":
            op.execute(
                sa.text(
                    f"ALTER TABLE {table} "
                    f"ADD COLUMN organization_id INTEGER "
                    f"CONSTRAINT {constraint_name} "
                    "REFERENCES organizations(id) ON DELETE RESTRICT"
                )
            )
        else:
            op.add_column(
                table,
                sa.Column("organization_id", sa.Integer(), nullable=True),
            )
            op.create_foreign_key(
                constraint_name,
                table,
                "organizations",
                ["organization_id"],
                ["id"],
                ondelete="RESTRICT",
            )

        op.create_index(
            f"ix_{table}_organization",
            table,
            ["organization_id"],
            unique=False,
        )


def downgrade() -> None:
    """Remove only the organization ownership additions."""
    bind = op.get_bind()

    tables = [
        ("sales_quotations", "fk_sales_quotations_organization_id_organizations"),
        ("sales_opportunities", "fk_sales_opportunities_organization_id_organizations"),
        ("crm_leads", "fk_crm_leads_organization_id_organizations"),
        ("crm_clients", "fk_crm_clients_organization_id_organizations"),
    ]

    for table, constraint_name in tables:
        op.drop_index(f"ix_{table}_organization", table_name=table)

        if bind.dialect.name == "sqlite":
            op.execute(
                sa.text(
                    f"ALTER TABLE {table} DROP COLUMN organization_id"
                )
            )
        else:
            op.drop_constraint(
                constraint_name,
                table,
                type_="foreignkey",
            )
            op.drop_column(table, "organization_id")
