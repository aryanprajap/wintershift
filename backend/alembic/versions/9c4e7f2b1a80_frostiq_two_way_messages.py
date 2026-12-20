"""frostiq_two_way_messages

Revision ID: 9c4e7f2b1a80
Revises: 221b0443b40c
Create Date: 2026-12-19 22:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "9c4e7f2b1a80"
down_revision: Union[str, None] = "221b0443b40c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("incidents") as batch_op:
        batch_op.add_column(sa.Column("manager_response", sa.Text(), nullable=False, server_default=""))

    with op.batch_alter_table("alerts") as batch_op:
        batch_op.add_column(sa.Column("related_user_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("alert_type", sa.String(length=40), nullable=False, server_default="general"))
        batch_op.add_column(sa.Column("manager_response", sa.Text(), nullable=False, server_default=""))
        batch_op.add_column(sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("is_cleared", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column("cleared_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_foreign_key(
            "fk_alerts_related_user_id_users",
            "users",
            ["related_user_id"],
            ["id"],
            ondelete="SET NULL",
        )

    with op.batch_alter_table("notifications") as batch_op:
        batch_op.add_column(sa.Column("is_cleared", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column("cleared_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("notifications") as batch_op:
        batch_op.drop_column("cleared_at")
        batch_op.drop_column("is_cleared")

    with op.batch_alter_table("alerts") as batch_op:
        batch_op.drop_constraint("fk_alerts_related_user_id_users", type_="foreignkey")
        batch_op.drop_column("cleared_at")
        batch_op.drop_column("is_cleared")
        batch_op.drop_column("responded_at")
        batch_op.drop_column("manager_response")
        batch_op.drop_column("alert_type")
        batch_op.drop_column("related_user_id")

    with op.batch_alter_table("incidents") as batch_op:
        batch_op.drop_column("manager_response")
