"""Account ownership and revocable sessions.

Revision ID: 0003_accounts
Revises: 0002_regulation_vectors
"""
from alembic import op
revision = "0003_accounts"
down_revision = "0002_regulation_vectors"
branch_labels = None
depends_on = None

def upgrade():
    op.execute("""
        CREATE TABLE accounts (
          id text PRIMARY KEY,
          email text NOT NULL UNIQUE,
          password_hash text NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE account_sessions (
          token_hash text PRIMARY KEY,
          user_id text NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
          expires_at timestamptz NOT NULL
        )
    """)
    op.execute("CREATE INDEX account_sessions_expiry ON account_sessions(expires_at)")
    op.execute("ALTER TABLE projects ADD COLUMN owner_id text REFERENCES accounts(id) ON DELETE RESTRICT")
    op.execute("CREATE INDEX projects_owner_created ON projects(owner_id,created_at DESC)")

def downgrade():
    # Refuse to expose owned data through an older unscoped application.
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM projects WHERE owner_id IS NOT NULL) THEN
            RAISE EXCEPTION 'Remove or securely export owned projects before downgrading';
          END IF;
        END $$
    """)
    op.execute("ALTER TABLE projects DROP COLUMN owner_id")
    op.execute("DROP TABLE account_sessions")
    op.execute("DROP TABLE accounts")
