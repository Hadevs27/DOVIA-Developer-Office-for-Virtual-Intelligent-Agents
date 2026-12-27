"""provider model discovery and default model

Revision ID: c4a1e9f7b2d0
Revises: b26fcf19a899
Create Date: 2026-12-26 10:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4a1e9f7b2d0"
down_revision: Union[str, Sequence[str], None] = "b26fcf19a899"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("provider_configs") as batch:
        batch.add_column(sa.Column("default_model", sa.String(length=160), nullable=False, server_default=""))
        batch.add_column(sa.Column("models_cache", sa.JSON(), nullable=False, server_default="[]"))
        batch.add_column(sa.Column("local_models", sa.JSON(), nullable=False, server_default="[]"))


def downgrade() -> None:
    with op.batch_alter_table("provider_configs") as batch:
        batch.drop_column("local_models")
        batch.drop_column("models_cache")
        batch.drop_column("default_model")
