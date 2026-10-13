import uuid
from datetime import datetime
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import String, DateTime, ForeignKey, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.extensions import db

if TYPE_CHECKING:
    from app.models.vinculo import VinculoCondominio, VinculoUnidade
    from app.models.financeiro import Despesa, Cobranca, Receita

class Condominio(db.Model):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    __tablename__ = "condominios"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    nome: Mapped[str] = mapped_column(String(150), nullable=False)
    cnpj: Mapped[Optional[str]] = mapped_column(String(18), unique=True, nullable=True)
    endereco: Mapped[str] = mapped_column(String(255), nullable=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    blocos: Mapped[List["Bloco"]] = relationship(back_populates="condominio", cascade="all, delete-orphan")
    vinculos: Mapped[List["VinculoCondominio"]] = relationship(back_populates="condominio", cascade="all, delete-orphan")
    despesas: Mapped[List["Despesa"]] = relationship(back_populates="condominio")
    receitas: Mapped[List["Receita"]] = relationship(back_populates="condominio")


class Bloco(db.Model):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    __tablename__ = "blocos"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    nome: Mapped[str] = mapped_column(String(50), nullable=False)
    condominio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("condominios.id"), nullable=False)

    condominio: Mapped["Condominio"] = relationship(back_populates="blocos")
    unidades: Mapped[List["Unidade"]] = relationship(back_populates="bloco", cascade="all, delete-orphan")


class Unidade(db.Model):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    __tablename__ = "unidades"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    numero: Mapped[str] = mapped_column(String(20), nullable=False)
    bloco_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("blocos.id"), nullable=False)

    bloco: Mapped["Bloco"] = relationship(back_populates="unidades")
    vinculos: Mapped[List["VinculoUnidade"]] = relationship(back_populates="unidade", cascade="all, delete-orphan")
    cobrancas: Mapped[List["Cobranca"]] = relationship(back_populates="unidade")
