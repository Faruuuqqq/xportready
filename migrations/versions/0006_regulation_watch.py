"""Store observed page snapshots, not automatically adopted regulations."""
from alembic import op
revision="0006_regulation_watch"
down_revision="0005_assessments"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""
        CREATE TABLE regulation_observations(
          id bigserial PRIMARY KEY,
          source_url text NOT NULL,
          content_hash text NOT NULL,
          normalized_text text NOT NULL,
          previous_id bigint REFERENCES regulation_observations(id),
          observed_at timestamptz NOT NULL DEFAULT now(),
          last_seen_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX regulation_observations_url ON regulation_observations(source_url,id DESC)")

def downgrade():
    op.execute("DROP TABLE regulation_observations")
