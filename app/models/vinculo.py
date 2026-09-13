import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, Enum, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.extensions import db

class VinculoCondominio(db.Model):
    __tablename__ = "vinculos_condominio"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    condominio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("condominios.id"), nullable=False)
    
    papel: Mapped[str] = mapped_column(
        Enum("sindico", "porteiro", "administrador", name="papel_condominio_enum"),
        nullable=False
    )
    data_inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    data_fim: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    usuario: Mapped["Usuario"] = relationship(back_populates="vinculos_condominio")
    condominio: Mapped["Condominio"] = relationship(back_populates="vinculos")


class VinculoUnidade(db.Model):
    __tablename__ = "vinculos_unidade"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    unidade_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("unidades.id"), nullable=False)
    
    tipo_vinculo: Mapped[str] = mapped_column(
        Enum("proprietario", "morador", "inquilino", name="tipo_vinculo_unidade_enum"),
        nullable=False
    )
    data_inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    data_fim: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    usuario: Mapped["Usuario"] = relationship(back_populates="vinculos_unidade")
    unidade: Mapped["Unidade"] = relationship(back_populates="vinculos")
