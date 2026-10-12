"""Separate coursework and open repositories; add community persistence."""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = depends_on = None


def upgrade():
    op.add_column("projects", sa.Column("purpose", sa.String(20), nullable=False, server_default="open"))
    op.add_column("projects", sa.Column("category", sa.String(30), nullable=False, server_default="校园工具"))
    # SQLite supports an added nullable REFERENCES column without rebuilding the
    # referenced projects table (which already has historical submissions).
    op.execute("ALTER TABLE projects ADD COLUMN forked_from_id INTEGER REFERENCES projects(id)")
    op.create_index("ix_projects_purpose", "projects", ["purpose"])
    op.execute("UPDATE projects SET purpose='coursework', published=0 WHERE course_id IS NOT NULL")
    op.create_table("workspaces",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("assignment_id", sa.Integer(), sa.ForeignKey("assignments.id"), nullable=False),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("legacy_project_id", sa.Integer(), sa.ForeignKey("projects.id")),
        sa.Column("job_id", sa.Integer(), sa.ForeignKey("jobs.id")),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("assignment_id", "owner_id"), sa.UniqueConstraint("project_id"))
    op.create_table("publications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("submission_id", sa.Integer(), sa.ForeignKey("submissions.id"), nullable=False),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id"), nullable=False, unique=True),
        sa.Column("job_id", sa.Integer(), sa.ForeignKey("jobs.id"), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(), nullable=False))
    op.create_table("public_profiles",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("display_name", sa.String(80), nullable=False), sa.Column("bio", sa.Text(), nullable=False))
    op.create_table("discussions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("author_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("category", sa.String(30), nullable=False), sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False), sa.Column("locked", sa.Boolean(), nullable=False),
        sa.Column("answer_id", sa.Integer()), sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False))
    op.create_index("ix_discussions_project_id", "discussions", ["project_id"])
    op.create_table("discussion_replies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("discussion_id", sa.Integer(), sa.ForeignKey("discussions.id"), nullable=False),
        sa.Column("author_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("body", sa.Text(), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False))
    op.create_index("ix_discussion_replies_discussion_id", "discussion_replies", ["discussion_id"])
    op.create_table("workflows",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("path", sa.String(500), nullable=False), sa.Column("name", sa.String(160), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False), sa.Column("commit_sha", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False), sa.UniqueConstraint("project_id", "path"))


def downgrade():
    for name in ("workflows", "discussion_replies", "discussions", "public_profiles", "publications", "workspaces"):
        op.drop_table(name)
    op.drop_index("ix_projects_purpose", table_name="projects")
    op.drop_column("projects", "forked_from_id")
    op.drop_column("projects", "category")
    op.drop_column("projects", "purpose")
