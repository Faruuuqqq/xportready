"""PostgreSQL project storage and pgvector extension.

Revision ID: 0001_projects
Revises:
"""
from alembic import op
revision = "0001_projects"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("""
      CREATE TABLE projects (
        id text PRIMARY KEY,
        payload jsonb NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        CHECK (jsonb_typeof(payload) = 'object'),
        CHECK (payload ? 'id' AND payload->>'id' = id)
      )
    """)

def downgrade():
    op.execute("DROP TABLE projects")
    # Keep vector extension: other applications may use it.
