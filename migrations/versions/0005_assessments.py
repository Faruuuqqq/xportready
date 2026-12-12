"""Reviewable compliance assessment snapshots."""
from alembic import op
revision="0005_assessments"
down_revision="0004_document_jobs"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""
        CREATE TABLE assessment_runs(
          id text PRIMARY KEY,
          project_id text NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
          project_hash text NOT NULL,
          corpus_hash text NOT NULL,
          state text NOT NULL CHECK(state IN ('awaiting_review','reviewed','rejected')),
          result jsonb NOT NULL,
          review_note text,
          reviewed_by text REFERENCES accounts(id) ON DELETE RESTRICT,
          created_at timestamptz NOT NULL DEFAULT now(),
          reviewed_at timestamptz
        )
    """)
    op.execute("CREATE INDEX assessment_runs_project ON assessment_runs(project_id,created_at DESC)")

def downgrade():
    op.execute("DROP TABLE assessment_runs")
