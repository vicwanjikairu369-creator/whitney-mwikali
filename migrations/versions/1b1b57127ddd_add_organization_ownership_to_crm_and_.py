"""Add organization ownership to CRM and sales tables.

This migration is safe to resume when some columns already exist.
Existing data and existing organization_id values are preserved.
"""
from alembic import op
import sqlalchemy as sa

revision = "1b1b57127ddd"
down_revision = "733509168183"
branch_labels = None
depends_on = None

TABLES = (
    "crm_clients",
    "crm_leads",
    "sales_opportunities",
    "sales_quotations",
)


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    for table in TABLES:
        if table not in inspector.get_table_names():
            raise RuntimeError(
                f"Cannot add organization ownership: "
                f"table {table!r} does not exist."
            )

        columns = {
            column["name"]
            for column in inspector.get_columns(table)
        }

        if "organization_id" not in columns:
            if bind.dialect.name == "sqlite":
                op.execute(
                    sa.text(
                        f"ALTER TABLE {table} "
                        "ADD COLUMN organization_id INTEGER "
                        "REFERENCES organizations(id) ON DELETE RESTRICT"
                    )
                )
            else:
                op.add_column(
                    table,
                    sa.Column(
                        "organization_id",
                        sa.Integer(),
                        nullable=True,
                    ),
                )
                op.create_foreign_key(
                    f"fk_{table}_organization_id_organizations",
                    table,
                    "organizations",
                    ["organization_id"],
                    ["id"],
                    ondelete="RESTRICT",
                )

        inspector = sa.inspect(bind)
        indexes = {
            index["name"]
            for index in inspector.get_indexes(table)
        }
        index_name = f"ix_{table}_organization"

        if index_name not in indexes:
            op.create_index(
                index_name,
                table,
                ["organization_id"],
                unique=False,
            )


def downgrade():
    bind = op.get_bind()

    for table in reversed(TABLES):
        inspector = sa.inspect(bind)
        indexes = {
            index["name"]
            for index in inspector.get_indexes(table)
        }
        index_name = f"ix_{table}_organization"

        if index_name in indexes:
            op.drop_index(index_name, table_name=table)

        columns = {
            column["name"]
            for column in sa.inspect(bind).get_columns(table)
        }

        if "organization_id" in columns:
            if bind.dialect.name == "sqlite":
                with op.batch_alter_table(table) as batch:
                    batch.drop_column("organization_id")
            else:
                op.drop_constraint(
                    f"fk_{table}_organization_id_organizations",
                    table,
                    type_="foreignkey",
                )
                op.drop_column(table, "organization_id")
