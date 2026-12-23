"""Portfolio content."""
from alembic import op
import sqlalchemy as sa
revision = "e9a2c6f104bd"
down_revision = "d8b42f610a73"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("portfolio_content",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(80), nullable=False, unique=True),
        sa.Column("draft", sa.JSON(), nullable=False),
        sa.Column("published", sa.JSON(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))

def downgrade():
    op.drop_table("portfolio_content")
