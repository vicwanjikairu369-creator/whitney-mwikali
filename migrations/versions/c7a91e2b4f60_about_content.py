"""Add About content manager."""
from alembic import op
import sqlalchemy as sa

revision = "c7a91e2b4f60"
down_revision = "1b1b57127ddd"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "about_content",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(80), nullable=False, unique=True),
        sa.Column("draft", sa.JSON(), nullable=False),
        sa.Column("published", sa.JSON(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

def downgrade():
    op.drop_table("about_content")
