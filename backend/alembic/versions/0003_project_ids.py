"""Never reuse deleted repository IDs referenced by durable job/audit history."""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = depends_on = None


def upgrade():
    with op.batch_alter_table("projects", recreate="always", table_kwargs={"sqlite_autoincrement": True}):
        pass
    op.execute("""UPDATE sqlite_sequence SET seq = MAX(seq,
        (SELECT COALESCE(MAX(CAST(entity AS INTEGER)),0) FROM audit WHERE action='project.delete'))
        WHERE name='projects'""")


def downgrade():
    with op.batch_alter_table("projects", recreate="always", table_kwargs={"sqlite_autoincrement": False}):
        pass
