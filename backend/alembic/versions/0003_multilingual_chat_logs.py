"""Add reply_language and code_mixed columns to chat_logs.

Revision ID: 0003_multilingual_chat_logs
Revises: 0002_chat_log_metrics
Create Date: 2026-12-04 00:20:00+05:30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_multilingual_chat_logs"
down_revision: str | Sequence[str] | None = "0002_chat_log_metrics"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "chat_logs",
        sa.Column("reply_language", sa.String(length=16), nullable=False, server_default="en"),
    )
    op.add_column(
        "chat_logs",
        sa.Column("code_mixed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )


def downgrade() -> None:
    op.drop_column("chat_logs", "code_mixed")
    op.drop_column("chat_logs", "reply_language")
