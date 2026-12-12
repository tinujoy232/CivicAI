
"""create complaints table

Revision ID: 4f61071375ef
Revises:
Create Date: 2026-12-08
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# Migration identifiers
revision = "4f61071375ef"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "complaints",

        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False
        ),

        sa.Column(
            "description",
            sa.Text(),
            nullable=False
        ),

        sa.Column(
            "category",
            sa.String(length=50),
            nullable=False
        ),

        sa.Column(
            "location",
            sa.String(length=200),
            nullable=False
        ),

        sa.Column(
            "status",
            sa.String(length=30),
            nullable=False
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_table("complaints")
