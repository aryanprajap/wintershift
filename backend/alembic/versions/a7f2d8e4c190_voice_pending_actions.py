"""voice_pending_actions

Revision ID: a7f2d8e4c190
Revises: 9c4e7f2b1a80
Create Date: 2026-12-19 22:32:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "a7f2d8e4c190"
down_revision: Union[str, None] = "9c4e7f2b1a80"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "voice_pending_actions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.Column("site_id", sa.Integer(), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("copilot_role", sa.String(length=20), nullable=False),
        sa.Column("action_type", sa.String(length=60), nullable=False),
        sa.Column("summary", sa.String(length=255), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("result_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["site_id"], ["sites.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_voice_pending_actions_organization_id", "voice_pending_actions", ["organization_id"], unique=False)
    op.create_index("ix_voice_pending_actions_user_id", "voice_pending_actions", ["user_id"], unique=False)
    op.create_index("ix_voice_pending_user_status", "voice_pending_actions", ["user_id", "status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_voice_pending_user_status", table_name="voice_pending_actions")
    op.drop_index("ix_voice_pending_actions_user_id", table_name="voice_pending_actions")
    op.drop_index("ix_voice_pending_actions_organization_id", table_name="voice_pending_actions")
    op.drop_table("voice_pending_actions")
