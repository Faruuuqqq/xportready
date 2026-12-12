"""Version-aware multilingual vector index.

Revision ID: 0002_regulation_vectors
Revises: 0001_projects
"""
from alembic import op
revision = "0002_regulation_vectors"
down_revision = "0001_projects"
branch_labels = None
depends_on = None

def upgrade():
    op.execute("""
      CREATE TABLE regulation_vectors (
        source_id text PRIMARY KEY,
        corpus_hash text NOT NULL,
        model_id text NOT NULL,
        embedding vector(384) NOT NULL,
        indexed_at timestamptz NOT NULL DEFAULT now()
      )
    """)
    op.execute("CREATE INDEX regulation_vectors_cosine ON regulation_vectors USING hnsw (embedding vector_cosine_ops)")

def downgrade():
    op.execute("DROP TABLE regulation_vectors")
