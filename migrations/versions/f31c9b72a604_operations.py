from alembic import op
import sqlalchemy as sa
revision='f31c9b72a604'
down_revision='e9a2c6f104bd'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('ops_records',
      sa.Column('id',sa.Integer(),primary_key=True),
      sa.Column('organization_id',sa.Integer(),sa.ForeignKey('organizations.id'),nullable=False),
      sa.Column('kind',sa.String(20),nullable=False),
      sa.Column('title',sa.String(180),nullable=False),
      sa.Column('description',sa.Text(),nullable=False),
      sa.Column('status',sa.String(30),nullable=False),
      sa.Column('amount',sa.String(32),nullable=False),
      sa.Column('currency',sa.String(3),nullable=False),
      sa.Column('direction',sa.String(10),nullable=False),
      sa.Column('assignee',sa.Integer(),sa.ForeignKey('identity_users.id'),nullable=True),
      sa.Column('due_date',sa.String(10),nullable=False),
      sa.Column('url',sa.String(1000),nullable=False),
      sa.Column('updated_at',sa.String(40),nullable=False),
      sa.Column('actor_id',sa.Integer(),sa.ForeignKey('identity_users.id'),nullable=False))
    op.create_index('ix_ops_org_kind','ops_records',['organization_id','kind'])

def downgrade():
    op.drop_index('ix_ops_org_kind',table_name='ops_records')
    op.drop_table('ops_records')
