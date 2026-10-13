import uuid
from datetime import date
from decimal import Decimal
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Numeric, Date, ForeignKey, Enum, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.extensions import db

if TYPE_CHECKING:
    from app.models.condominio import Condominio, Unidade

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

