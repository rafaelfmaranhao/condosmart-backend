import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional, TYPE_CHECKING
from sqlalchemy import CheckConstraint, Date, DateTime, Enum, ForeignKey, Numeric, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.extensions import db

if TYPE_CHECKING:
    from app.models.condominio import Condominio, Unidade
    from app.models.vinculo import VinculoUnidade

class CategoriaFinanceira(db.Model):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    __tablename__ = "categorias_financeiras"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    nome: Mapped[str] = mapped_column(String(100), nullable=False)
    tipo: Mapped[str] = mapped_column(
        Enum("receita", "despesa", name="tipo_categoria_enum"), 
        nullable=False
    )


class Despesa(db.Model):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
    
    __tablename__ = "despesas"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    condominio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("condominios.id"), nullable=False)
    categoria_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categorias_financeiras.id"), nullable=False)
    descricao: Mapped[str] = mapped_column(String(255), nullable=False)
    valor: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    data_vencimento: Mapped[date] = mapped_column(Date, nullable=False)
    data_pagamento: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    condominio: Mapped["Condominio"] = relationship(back_populates="despesas")
    categoria: Mapped["CategoriaFinanceira"] = relationship()


class Cobranca(db.Model):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    __tablename__ = "cobrancas"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    unidade_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("unidades.id"), nullable=False)
    categoria_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categorias_financeiras.id"), nullable=False)
    valor: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    data_vencimento: Mapped[date] = mapped_column(Date, nullable=False)
    data_pagamento: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(
        Enum("pendente", "pago", "atrasado", "cancelado", name="status_cobranca_enum"),
        default="pendente",
        nullable=False
    )

    unidade: Mapped["Unidade"] = relationship(back_populates="cobrancas")
    categoria: Mapped["CategoriaFinanceira"] = relationship()


class CobrancaParticular(db.Model):
    __tablename__ = "cobrancas_particulares"
    __table_args__ = (
        CheckConstraint("valor > 0", name="ck_particular_valor"),
        CheckConstraint("status IN ('pendente', 'paga', 'cancelada')", name="ck_particular_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    vinculo_proprietario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vinculos_unidade.id", ondelete="RESTRICT"), index=True)
    vinculo_responsavel_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vinculos_unidade.id", ondelete="RESTRICT"), index=True)
    descricao: Mapped[str] = mapped_column(String(200))
    valor: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    data_vencimento: Mapped[date]
    referencia: Mapped[str | None] = mapped_column(String(80))
    observacao: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(10), default="pendente")
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    data_pagamento: Mapped[date | None]
    forma_pagamento: Mapped[str | None] = mapped_column(String(20))
    baixada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    baixada_por_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("usuarios.id"))
    cancelada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(250))

    proprietario: Mapped["VinculoUnidade"] = relationship(foreign_keys=[vinculo_proprietario_id])
    responsavel: Mapped["VinculoUnidade"] = relationship(foreign_keys=[vinculo_responsavel_id])


class Receita(db.Model):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    __tablename__ = "receitas"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    condominio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("condominios.id"), nullable=False)
    categoria_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("categorias_financeiras.id"), nullable=True)
    descricao: Mapped[str] = mapped_column(String(255), nullable=False)
    valor: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    data_recebimento: Mapped[date] = mapped_column(Date, nullable=False)

    condominio: Mapped["Condominio"] = relationship(back_populates="receitas")
    categoria: Mapped[Optional["CategoriaFinanceira"]] = relationship()

