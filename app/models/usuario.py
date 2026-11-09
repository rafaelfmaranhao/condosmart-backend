import uuid
from datetime import datetime
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import String, DateTime, Integer, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.extensions import db

if TYPE_CHECKING:
    from app.models.vinculo import VinculoCondominio, VinculoUnidade

class Usuario(db.Model):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    __tablename__ = "usuarios"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    nome: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(150), unique=True, index=True, nullable=False)
    senha_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    telefone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    codigo_recuperacao: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    codigo_expira_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    recuperacao_tentativas: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    recuperacao_envios: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    recuperacao_janela_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    recuperacao_enviado_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    auth_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)

    vinculos_condominio: Mapped[List["VinculoCondominio"]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )
    vinculos_unidade: Mapped[List["VinculoUnidade"]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )
