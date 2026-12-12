"""Auditable source checks."""
from alembic import op
revision="0007_watch_checks"
down_revision="0006_regulation_watch"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""
      CREATE TABLE regulation_checks(
        id bigserial PRIMARY KEY,
        source_url text NOT NULL,
        outcome text NOT NULL CHECK(outcome IN ('baseline','changed','unchanged','failed')),
        trigger text NOT NULL CHECK(trigger IN ('scheduled','manual')),
        error_type text,
        checked_at timestamptz NOT NULL DEFAULT now()
      )
    """)
    op.execute("CREATE INDEX regulation_checks_latest ON regulation_checks(source_url,id DESC)")
    op.execute("""
      CREATE TABLE regulation_reviews(
        project_id text NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        observation_id bigint NOT NULL REFERENCES regulation_observations(id) ON DELETE CASCADE,
        reviewer_id text REFERENCES accounts(id) ON DELETE RESTRICT,
        note text NOT NULL CHECK(length(trim(note)) BETWEEN 1 AND 1500),
        reviewed_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(project_id,observation_id)
      )
    """)

def downgrade():
    op.execute("DROP TABLE regulation_reviews")
    op.execute("DROP TABLE regulation_checks")
