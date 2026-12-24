"""Mini-program anonymous user tracking.

Adds anonymous client binding and optional profile fields to ``users`` and a
``mini_user_visits`` table used by the admin data overview.  All new user
columns are nullable so existing rows remain valid.

Revision ID: 20261223_001
Revises: 20261219_002
"""

from alembic import op
import sqlalchemy as sa

revision = "20261223_001"
down_revision = "20261219_002"
branch_labels = None
dependencies = None


def upgrade() -> None:
    op.add_column("users", sa.Column("client_id_hash", sa.String(length=128), nullable=True))
    op.add_column("users", sa.Column("gender", sa.String(length=10), nullable=True))
    op.add_column("users", sa.Column("age", sa.Integer(), nullable=True))
    op.add_column("users", sa.Column("region", sa.String(length=120), nullable=True))
    op.add_column("users", sa.Column("device_model", sa.String(length=120), nullable=True))
    op.create_unique_constraint("uq_users_client_id_hash", "users", ["client_id_hash"])
    op.create_check_constraint("ck_users_gender", "users", "gender IS NULL OR gender IN ('男','女','保密')")
    op.create_check_constraint("ck_users_age", "users", "age IS NULL OR (age BETWEEN 1 AND 120)")

    op.create_table(
        "mini_user_visits",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "user_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("visited_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("device_model", sa.String(length=120), nullable=True),
    )
    op.create_index("idx_mini_user_visits_user_time", "mini_user_visits", ["user_id", "visited_at"])
    op.create_index("idx_mini_user_visits_visited_at", "mini_user_visits", ["visited_at"])


def downgrade() -> None:
    op.drop_index("idx_mini_user_visits_visited_at", table_name="mini_user_visits")
    op.drop_index("idx_mini_user_visits_user_time", table_name="mini_user_visits")
    op.drop_table("mini_user_visits")
    op.drop_constraint("ck_users_age", "users", type_="check")
    op.drop_constraint("ck_users_gender", "users", type_="check")
    op.drop_constraint("uq_users_client_id_hash", "users", type_="unique")
    op.drop_column("users", "device_model")
    op.drop_column("users", "region")
    op.drop_column("users", "age")
    op.drop_column("users", "gender")
    op.drop_column("users", "client_id_hash")
