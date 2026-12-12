"""Organization workspaces and audit."""
from alembic import op
revision="0008_organizations"
down_revision="0007_watch_checks"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("""CREATE TABLE organizations(
        id text PRIMARY KEY, name text NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 100),
        created_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("""CREATE TABLE organization_members(
        organization_id text NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
        user_id text NOT NULL REFERENCES accounts(id) ON DELETE RESTRICT,
        role text NOT NULL CHECK(role IN ('owner','admin','editor','viewer')),
        created_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(organization_id,user_id))""")
    op.execute("CREATE UNIQUE INDEX organization_single_owner ON organization_members(organization_id) WHERE role='owner'")
    op.execute("CREATE INDEX organization_member_user ON organization_members(user_id,organization_id)")
    op.execute("ALTER TABLE projects ADD COLUMN organization_id text REFERENCES organizations(id) ON DELETE RESTRICT")
    op.execute("ALTER TABLE projects ADD CONSTRAINT organization_project_has_creator CHECK(organization_id IS NULL OR owner_id IS NOT NULL)")
    op.execute("CREATE INDEX projects_org_created ON projects(organization_id,created_at DESC)")
    op.execute("""CREATE TABLE organization_audit(
        id bigserial PRIMARY KEY, organization_id text NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT,
        actor_id text NOT NULL, action text NOT NULL, target_id text NOT NULL,
        details jsonb NOT NULL DEFAULT '{}', created_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("CREATE INDEX organization_audit_latest ON organization_audit(organization_id,id DESC)")

def downgrade():
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT 1 FROM organizations) THEN
        RAISE EXCEPTION 'Export and remove organization data before downgrade';
        END IF; END $$;""")
    op.execute("ALTER TABLE projects DROP COLUMN organization_id")
    op.execute("DROP TABLE organization_audit")
    op.execute("DROP TABLE organization_members")
    op.execute("DROP TABLE organizations")
