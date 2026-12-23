"""add the user's own scenarios"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scenarios",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("scenario", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False, index=True),
    )
    with op.batch_alter_table("simulations") as batch_op:
        batch_op.add_column(sa.Column("scenario_id", sa.String(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("simulations") as batch_op:
        batch_op.drop_column("scenario_id")
    op.drop_table("scenarios")
