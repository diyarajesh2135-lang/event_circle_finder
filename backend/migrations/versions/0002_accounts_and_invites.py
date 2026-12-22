"""Accounts, sessions and the invite/approval flow.

Existing rows keep working: old attendances become 'approved', old events stay
open (no approval required).

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("password_hash", sa.String(255), nullable=True))
    op.add_column("events", sa.Column("approval_required", sa.Boolean, nullable=False, server_default=sa.false()))
    op.add_column("events", sa.Column("plus_ones_max", sa.Integer, nullable=False, server_default="2"))
    op.add_column("attendances", sa.Column("status", sa.String(12), nullable=False, server_default="approved"))
    op.add_column("attendances", sa.Column("guests", sa.Integer, nullable=False, server_default="0"))
    op.create_table(
        "sessions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])
    op.create_index("ix_sessions_token_hash", "sessions", ["token_hash"], unique=True)


def downgrade() -> None:
    op.drop_table("sessions")
    op.drop_column("attendances", "guests")
    op.drop_column("attendances", "status")
    op.drop_column("events", "plus_ones_max")
    op.drop_column("events", "approval_required")
    op.drop_column("users", "password_hash")
