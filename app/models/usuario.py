import uuid
from datetime import datetime
from typing import List, Optional
from sqlalchemy import String, DateTime, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.extensions import db

class Usuario(db.Model):
    __tablename__ = "usuarios"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    nome: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(150), unique=True, index=True, nullable=False)
    senha_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    telefone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    codigo_recuperacao: Mapped[Optional[str]] = mapped_column(String(6), nullable=True)
    codigo_expira_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    vinculos_condominio: Mapped[List["VinculoCondominio"]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )
    vinculos_unidade: Mapped[List["VinculoUnidade"]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )
