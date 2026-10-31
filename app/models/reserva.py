import uuid
from datetime import datetime, time
from decimal import Decimal
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, Text, Boolean, Integer, Numeric, Time, DateTime, ForeignKey, Enum, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.extensions import db
from app.utils.data_hora import garantir_utc

if TYPE_CHECKING:
    from app.models.condominio import Condominio, Unidade
    from app.models.usuario import Usuario
    from app.models.financeiro import Cobranca


class EspacoComum(db.Model):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    __tablename__ = "espacos_comuns"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    condominio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("condominios.id"), nullable=False)
    nome: Mapped[str] = mapped_column(String(100), nullable=False)
    descricao: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    capacidade: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    valor_taxa: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    requer_aprovacao: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    horario_abertura: Mapped[time] = mapped_column(Time, default=time(8, 0), nullable=False)
    horario_fechamento: Mapped[time] = mapped_column(Time, default=time(22, 0), nullable=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    reservas: Mapped[List["Reserva"]] = relationship(back_populates="espaco", cascade="all, delete-orphan")


class Reserva(db.Model):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    __tablename__ = "reservas"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    espaco_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("espacos_comuns.id"), nullable=False)
    unidade_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("unidades.id"), nullable=False)
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    fim: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        Enum("pendente", "aprovada", "recusada", "cancelada", name="status_reserva_enum"),
        default="pendente",
        nullable=False,
    )
    motivo_recusa: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    cobranca_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("cobrancas.id"), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    espaco: Mapped["EspacoComum"] = relationship(back_populates="reservas")
    unidade: Mapped["Unidade"] = relationship("Unidade")
    usuario: Mapped["Usuario"] = relationship("Usuario")
    cobranca: Mapped[Optional["Cobranca"]] = relationship("Cobranca")

    @property
    def inicio_utc(self) -> Optional[datetime]:
        return garantir_utc(self.inicio)

    @property
    def fim_utc(self) -> Optional[datetime]:
        return garantir_utc(self.fim)
