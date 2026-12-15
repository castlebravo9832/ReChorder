"""Keep historical destination versions and allow untargeted file exports."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("exports") as batch:
        batch.alter_column("target", existing_type=sa.String(), nullable=True)


def downgrade() -> None:
    op.execute("UPDATE exports SET target = 'file' WHERE target IS NULL")
    with op.batch_alter_table("exports") as batch:
        batch.alter_column("target", existing_type=sa.String(), nullable=False)
