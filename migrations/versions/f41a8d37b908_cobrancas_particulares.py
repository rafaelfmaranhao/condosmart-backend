"""Cobranças particulares avulsas entre proprietário e morador."""
from alembic import op
import sqlalchemy as sa


revision = "f41a8d37b908"
down_revision = "a38c912ef047"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "cobrancas_particulares",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("vinculo_proprietario_id", sa.Uuid(), sa.ForeignKey("vinculos_unidade.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("vinculo_responsavel_id", sa.Uuid(), sa.ForeignKey("vinculos_unidade.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("descricao", sa.String(200), nullable=False),
        sa.Column("valor", sa.Numeric(10, 2), nullable=False),
        sa.Column("data_vencimento", sa.Date(), nullable=False),
        sa.Column("referencia", sa.String(80)),
        sa.Column("observacao", sa.String(500)),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("criada_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("data_pagamento", sa.Date()),
        sa.Column("forma_pagamento", sa.String(20)),
        sa.Column("baixada_em", sa.DateTime(timezone=True)),
        sa.Column("baixada_por_id", sa.Uuid(), sa.ForeignKey("usuarios.id")),
        sa.Column("cancelada_em", sa.DateTime(timezone=True)),
        sa.Column("motivo_cancelamento", sa.String(250)),
        sa.CheckConstraint("valor > 0", name="ck_particular_valor"),
        sa.CheckConstraint("status IN ('pendente', 'paga', 'cancelada')", name="ck_particular_status"),
    )
    for coluna in ("vinculo_proprietario_id", "vinculo_responsavel_id"):
        op.create_index(f"ix_cobrancas_particulares_{coluna}", "cobrancas_particulares", [coluna])


def downgrade():
    op.drop_table("cobrancas_particulares")
