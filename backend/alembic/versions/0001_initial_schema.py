"""Initial schema for stations, trains, routes, aliases, users, subscriptions, and chat logs.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-03 00:08:00+05:30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "stations",
        sa.Column("code", sa.String(length=10), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("name_hi", sa.String(length=120), nullable=True),
        sa.Column("name_mr", sa.String(length=120), nullable=True),
        sa.Column("state", sa.String(length=60), nullable=False),
        sa.Column("zone", sa.String(length=16), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("is_junction", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.PrimaryKeyConstraint("code"),
    )
    op.create_index("ix_stations_name", "stations", ["name"])
    op.create_index("ix_stations_state", "stations", ["state"])
    op.create_index("ix_stations_zone", "stations", ["zone"])

    op.create_table(
        "station_aliases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("alias", sa.String(length=120), nullable=False),
        sa.Column("station_code", sa.String(length=10), nullable=False),
        sa.ForeignKeyConstraint(["station_code"], ["stations.code"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("alias"),
    )
    op.create_index("ix_station_aliases_alias", "station_aliases", ["alias"], unique=True)
    op.create_index("ix_station_aliases_station_code", "station_aliases", ["station_code"])

    op.create_table(
        "trains",
        sa.Column("number", sa.String(length=5), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("name_hi", sa.String(length=150), nullable=True),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("source_code", sa.String(length=10), nullable=False),
        sa.Column("destination_code", sa.String(length=10), nullable=False),
        sa.Column("runs_on", sa.String(length=7), nullable=False, server_default="1111111"),
        sa.Column("classes_available", sa.JSON(), nullable=False),
        sa.Column("avg_speed_kmph", sa.Float(), nullable=False, server_default="55.0"),
        sa.ForeignKeyConstraint(["destination_code"], ["stations.code"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["source_code"], ["stations.code"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("number"),
    )
    op.create_index("ix_trains_name", "trains", ["name"])
    op.create_index("ix_trains_type", "trains", ["type"])
    op.create_index("ix_trains_source_code", "trains", ["source_code"])
    op.create_index("ix_trains_destination_code", "trains", ["destination_code"])

    op.create_table(
        "train_aliases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("alias", sa.String(length=150), nullable=False),
        sa.Column("train_number", sa.String(length=5), nullable=False),
        sa.ForeignKeyConstraint(["train_number"], ["trains.number"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("alias", "train_number", name="uq_train_alias"),
    )
    op.create_index("ix_train_aliases_alias", "train_aliases", ["alias"])
    op.create_index("ix_train_aliases_train_number", "train_aliases", ["train_number"])

    op.create_table(
        "routes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("train_number", sa.String(length=5), nullable=False),
        sa.Column("station_code", sa.String(length=10), nullable=False),
        sa.Column("stop_sequence", sa.Integer(), nullable=False),
        sa.Column("arrival_time", sa.Time(), nullable=True),
        sa.Column("departure_time", sa.Time(), nullable=True),
        sa.Column("day_offset", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("distance_km", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("halt_minutes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("default_platform", sa.String(length=10), nullable=True),
        sa.ForeignKeyConstraint(["station_code"], ["stations.code"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["train_number"], ["trains.number"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("train_number", "stop_sequence", name="uq_route_train_seq"),
    )
    op.create_index("ix_routes_train_number", "routes", ["train_number"])
    op.create_index("ix_routes_station_code", "routes", ["station_code"])
    op.create_index("ix_route_station_train", "routes", ["station_code", "train_number"])

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("external_id", sa.String(length=120), nullable=False),
        sa.Column("channel", sa.String(length=24), nullable=False, server_default="web"),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("external_id"),
    )
    op.create_index("ix_users_external_id", "users", ["external_id"], unique=True)
    op.create_index("ix_users_channel", "users", ["channel"])

    op.create_table(
        "subscriptions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("train_number", sa.String(length=5), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("channel", sa.String(length=24), nullable=False, server_default="web"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["train_number"], ["trains.number"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_subscriptions_user_id", "subscriptions", ["user_id"])
    op.create_index("ix_subscriptions_train_number", "subscriptions", ["train_number"])

    op.create_table(
        "chat_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("session_id", sa.String(length=120), nullable=False),
        sa.Column("channel", sa.String(length=24), nullable=False, server_default="web"),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("user_message", sa.Text(), nullable=False),
        sa.Column("bot_response", sa.Text(), nullable=False),
        sa.Column("intent", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_chat_logs_user_id", "chat_logs", ["user_id"])
    op.create_index("ix_chat_logs_session_id", "chat_logs", ["session_id"])
    op.create_index("ix_chat_logs_intent", "chat_logs", ["intent"])


def downgrade() -> None:
    op.drop_index("ix_chat_logs_intent", table_name="chat_logs")
    op.drop_index("ix_chat_logs_session_id", table_name="chat_logs")
    op.drop_index("ix_chat_logs_user_id", table_name="chat_logs")
    op.drop_table("chat_logs")

    op.drop_index("ix_subscriptions_train_number", table_name="subscriptions")
    op.drop_index("ix_subscriptions_user_id", table_name="subscriptions")
    op.drop_table("subscriptions")

    op.drop_index("ix_users_channel", table_name="users")
    op.drop_index("ix_users_external_id", table_name="users")
    op.drop_table("users")

    op.drop_index("ix_route_station_train", table_name="routes")
    op.drop_index("ix_routes_station_code", table_name="routes")
    op.drop_index("ix_routes_train_number", table_name="routes")
    op.drop_table("routes")

    op.drop_index("ix_train_aliases_train_number", table_name="train_aliases")
    op.drop_index("ix_train_aliases_alias", table_name="train_aliases")
    op.drop_table("train_aliases")

    op.drop_index("ix_trains_destination_code", table_name="trains")
    op.drop_index("ix_trains_source_code", table_name="trains")
    op.drop_index("ix_trains_type", table_name="trains")
    op.drop_index("ix_trains_name", table_name="trains")
    op.drop_table("trains")

    op.drop_index("ix_station_aliases_station_code", table_name="station_aliases")
    op.drop_index("ix_station_aliases_alias", table_name="station_aliases")
    op.drop_table("station_aliases")

    op.drop_index("ix_stations_zone", table_name="stations")
    op.drop_index("ix_stations_state", table_name="stations")
    op.drop_index("ix_stations_name", table_name="stations")
    op.drop_table("stations")
