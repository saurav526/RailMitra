"""Phase 9A: Add emergency flags to chat_logs and create kb_gaps table."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_phase9a_safety_and_kb"
down_revision: str | None = "0004_optional_station_coordinates"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "chat_logs",
        sa.Column("is_emergency", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "chat_logs",
        sa.Column("emergency_category", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "chat_logs",
        sa.Column("needs_review", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_chat_logs_is_emergency", "chat_logs", ["is_emergency"])
    op.create_index("ix_chat_logs_needs_review", "chat_logs", ["needs_review"])

    op.create_table(
        "kb_gaps",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("query_text", sa.Text(), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False),
        sa.Column("hit_count", sa.Integer(), nullable=False),
        sa.Column("last_asked_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("query_text"),
    )


def downgrade() -> None:
    op.drop_table("kb_gaps")
    op.drop_index("ix_chat_logs_needs_review", table_name="chat_logs")
    op.drop_index("ix_chat_logs_is_emergency", table_name="chat_logs")
    op.drop_column("chat_logs", "needs_review")
    op.drop_column("chat_logs", "emergency_category")
    op.drop_column("chat_logs", "is_emergency")
