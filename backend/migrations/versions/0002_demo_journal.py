"""Add server-side virtual demo session journal.

Revision ID: 0002_demo_journal
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_demo_journal"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    # 0001_initial currently creates metadata dynamically; on a fresh install
    # these tables may already exist. Existing databases receive them here.
    if not inspector.has_table("demo_sessions"):
        op.create_table(
            "demo_sessions",
            sa.Column("id", sa.String(length=64), primary_key=True),
            sa.Column("access_token_hash", sa.String(length=64), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False),
            sa.Column("duration_seconds", sa.Integer(), nullable=False),
            sa.Column("elapsed_seconds", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_demo_sessions_access_token_hash", "demo_sessions", ["access_token_hash"])
    if not inspector.has_table("demo_session_events"):
        op.create_table(
            "demo_session_events",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("session_id", sa.String(length=64), sa.ForeignKey("demo_sessions.id"), nullable=False),
            sa.Column("event_type", sa.String(length=32), nullable=False),
            sa.Column("elapsed_seconds", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_demo_session_events_session_id", "demo_session_events", ["session_id"])


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("demo_session_events"):
        op.drop_table("demo_session_events")
    if inspector.has_table("demo_sessions"):
        indexes = {item["name"] for item in inspector.get_indexes("demo_sessions")}
        if "ix_demo_sessions_access_token_hash" in indexes:
            op.drop_index("ix_demo_sessions_access_token_hash", table_name="demo_sessions")
        op.drop_table("demo_sessions")
