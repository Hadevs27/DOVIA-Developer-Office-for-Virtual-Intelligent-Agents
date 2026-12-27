"""workflow run lease, persisted control, and checkpoint tracking

Revision ID: f1a2b3c4d5e6
Revises: c4a1e9f7b2d0
Create Date: 2026-12-27 10:30:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, Sequence[str], None] = "c4a1e9f7b2d0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("workflows") as batch:
        batch.add_column(sa.Column("control_action", sa.String(length=20), nullable=True))
        batch.add_column(sa.Column("control_requested_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("run_id", sa.String(length=80), nullable=True))
        batch.add_column(sa.Column("run_owner", sa.String(length=120), nullable=True))
        batch.add_column(sa.Column("run_thread_id", sa.String(length=200), nullable=True))
        batch.add_column(sa.Column("run_started_at", sa.Float(), nullable=True))
        batch.add_column(sa.Column("run_heartbeat_at", sa.Float(), nullable=True))
        batch.add_column(sa.Column("run_lease_until", sa.Float(), nullable=True))
    op.create_table(
        "workflow_runs",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("workflow_id", sa.String(length=40), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False, server_default="exec"),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="running"),
        sa.Column("thread_id", sa.String(length=200), nullable=True),
        sa.Column("owner", sa.String(length=120), nullable=True),
        sa.Column("started_at", sa.Float(), nullable=False, server_default="0"),
        sa.Column("heartbeat_at", sa.Float(), nullable=True),
        sa.Column("lease_until", sa.Float(), nullable=True),
        sa.Column("finished_at", sa.Float(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["workflow_id"], ["workflows.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_workflow_runs_workflow_id", "workflow_runs", ["workflow_id"])


def downgrade() -> None:
    op.drop_index("ix_workflow_runs_workflow_id", table_name="workflow_runs")
    op.drop_table("workflow_runs")
    with op.batch_alter_table("workflows") as batch:
        batch.drop_column("run_lease_until")
        batch.drop_column("run_heartbeat_at")
        batch.drop_column("run_started_at")
        batch.drop_column("run_thread_id")
        batch.drop_column("run_owner")
        batch.drop_column("run_id")
        batch.drop_column("control_requested_at")
        batch.drop_column("control_action")
