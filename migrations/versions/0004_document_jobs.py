"""Durable asynchronous document jobs.

Revision ID: 0004_document_jobs
Revises: 0003_accounts
"""
from alembic import op
revision = "0004_document_jobs"
down_revision = "0003_accounts"
branch_labels = None
depends_on = None

def upgrade():
    op.execute("""
        CREATE TABLE document_jobs (
          id text PRIMARY KEY,
          project_id text NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
          kind text NOT NULL CHECK (kind IN ('invoice','packing')),
          filename text NOT NULL,
          object_key text NOT NULL UNIQUE,
          sha256 text NOT NULL,
          base_document jsonb,
          state text NOT NULL CHECK (state IN ('queued','running','succeeded','failed','applied')),
          attempt integer NOT NULL DEFAULT 1 CHECK (attempt>0),
          run_token text,
          result jsonb,
          error text,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX document_jobs_project ON document_jobs(project_id,created_at DESC)")
def downgrade():
    op.execute("DROP TABLE document_jobs")
