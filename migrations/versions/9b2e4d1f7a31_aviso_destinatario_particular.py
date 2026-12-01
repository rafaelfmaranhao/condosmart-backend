"""Adiciona destinatario_id opcional para avisos particulares.

Revision ID: 9b2e4d1f7a31
Revises: c33530d2cf0a, f41a8d37b908
Create Date: 2026-11-30 22:36:40

"""
from alembic import op
import sqlalchemy as sa


revision = "9b2e4d1f7a31"
down_revision = ("c33530d2cf0a", "f41a8d37b908")
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("avisos") as batch_op:
        batch_op.add_column(sa.Column("destinatario_id", sa.Uuid(), nullable=True))
        batch_op.create_index("ix_avisos_destinatario_id", ["destinatario_id"], unique=False)
        batch_op.create_foreign_key(
            "fk_avisos_destinatario_id_usuarios",
            "usuarios",
            ["destinatario_id"],
            ["id"],
        )


def downgrade():
    with op.batch_alter_table("avisos") as batch_op:
        batch_op.drop_constraint("fk_avisos_destinatario_id_usuarios", type_="foreignkey")
        batch_op.drop_index("ix_avisos_destinatario_id")
        batch_op.drop_column("destinatario_id")
