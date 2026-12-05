"""Add confidence, latency_ms, and used_llm columns to chat_logs.

Revision ID: 0002_chat_log_metrics
Revises: 0001_initial_schema
Create Date: 2026-12-03 23:45:00+05:30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_chat_log_metrics"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("chat_logs", sa.Column("confidence", sa.Float(), nullable=True))
    op.add_column("chat_logs", sa.Column("latency_ms", sa.Integer(), nullable=True))
    op.add_column(
        "chat_logs",
        sa.Column("used_llm", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_index("ix_chat_logs_confidence", "chat_logs", ["confidence"])


def downgrade() -> None:
    op.drop_index("ix_chat_logs_confidence", table_name="chat_logs")
    op.drop_column("chat_logs", "used_llm")
    op.drop_column("chat_logs", "latency_ms")
    op.drop_column("chat_logs", "confidence")
