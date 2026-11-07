"""Protege recuperacao de senha e permite revogar sessoes.

Revision ID: a38c912ef047
Revises: 326251f66afa
"""
from alembic import op
import sqlalchemy as sa

revision = "a38c912ef047"
down_revision = "326251f66afa"
branch_labels = None
depends_on = None


def upgrade():
    # Old plaintext codes must never be accepted as password hashes.
    op.execute("UPDATE usuarios SET codigo_recuperacao = NULL, codigo_expira_em = NULL")
    with op.batch_alter_table("usuarios") as batch:
        batch.alter_column("codigo_recuperacao", existing_type=sa.String(6), type_=sa.String(255), existing_nullable=True)
        for name in ("recuperacao_tentativas", "recuperacao_envios", "auth_version"):
            batch.add_column(sa.Column(name, sa.Integer(), server_default="0", nullable=False))
        batch.add_column(sa.Column("recuperacao_janela_em", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("recuperacao_enviado_em", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    op.execute("UPDATE usuarios SET codigo_recuperacao = NULL, codigo_expira_em = NULL")
    with op.batch_alter_table("usuarios") as batch:
        batch.alter_column("codigo_recuperacao", existing_type=sa.String(255), type_=sa.String(6), existing_nullable=True)
        for name in ("recuperacao_tentativas", "recuperacao_envios", "auth_version", "recuperacao_janela_em", "recuperacao_enviado_em"):
            batch.drop_column(name)
