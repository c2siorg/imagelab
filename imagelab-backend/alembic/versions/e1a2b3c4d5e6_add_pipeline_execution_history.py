"""add pipeline execution history table

Revision ID: e1a2b3c4d5e6
Revises: d4e5f6a7b8c9
Create Date: 2026-12-24 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e1a2b3c4d5e6"
down_revision: str | None = "d4e5f6a7b8c9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "pipeline_execution",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("execution_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("step", sa.Integer(), nullable=True),
        sa.Column("error_block_id", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("image_format", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column("request_json", sa.JSON(), nullable=False),
        sa.Column("timings_json", sa.JSON(), nullable=True),
        sa.Column("step_results_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_pipeline_execution_id"), "pipeline_execution", ["id"], unique=False)
    op.create_index(
        op.f("ix_pipeline_execution_execution_id"),
        "pipeline_execution",
        ["execution_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_pipeline_execution_execution_id"), table_name="pipeline_execution")
    op.drop_index(op.f("ix_pipeline_execution_id"), table_name="pipeline_execution")
    op.drop_table("pipeline_execution")
