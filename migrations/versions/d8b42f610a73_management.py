"""Organization invitations and management audit trail."""

from alembic import op
import sqlalchemy as sa

revision = "d8b42f610a73"
down_revision = "c7a91e2b4f60"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "organization_staff_invitations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(),
                  sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("member_type", sa.String(30), nullable=False),
        sa.Column("department_id", sa.Integer(),
                  sa.ForeignKey("organization_departments.id"), nullable=True),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("invited_by", sa.Integer(),
                  sa.ForeignKey("identity_users.id"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_staff_invites_org",
        "organization_staff_invitations",
        ["organization_id"],
    )

    op.create_table(
        "organization_management_audit",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(),
                  sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("actor_id", sa.Integer(),
                  sa.ForeignKey("identity_users.id"), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("target", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_management_audit_org",
        "organization_management_audit",
        ["organization_id"],
    )


def downgrade():
    op.drop_table("organization_management_audit")
    op.drop_table("organization_staff_invitations")
