import uuid
from datetime import datetime
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, DateTime, ForeignKey, Enum, Uuid, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.extensions import db

if TYPE_CHECKING:
    from app.models.comunicacao import Condominio, Unidade
    from app.models.usuario import Usuario

class RegistroAcesso(db.Model):
    __tablename__ = 'registros_acesso'

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    condominio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('condominios.id'), nullable=False)
    unidade_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey('unidades.id'), nullable=True)
    porteiro_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('usuarios.id'), nullable=False)
    nome_visitante: Mapped[str] = mapped_column(String(120), nullable=False)
    documento: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    tipo: Mapped[str] = mapped_column(
        Enum('visitante', 'prestador', 'outro', name='tipo_acesso_enum'),
        default='visitante',
        nullable=False
    )
    data_entrada: Mapped[datetime]= mapped_column(DateTime(timezone=True), server_default=func.now())
    data_saida: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    observacao: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    condominio: Mapped['Condominio'] = relationship()
    unidade: Mapped[Optional['Unidade']] = relationship()
    porteiro:Mapped[Optional['Usuario']] = relationship()

class Encomenda(db.Model):
    __tablename__ = 'encomendas'

    id:Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    condominio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('condominios.id'), nullable=False)
    unidade_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('unidades.id'), nullable=False)
    porteiro_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('usuarios.id'), nullable=False)

    descricao: Mapped[str] = mapped_column(String(150),nullable=False)
    codigo_rastreio: Mapped[Optional[str]] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(
        Enum('aguardando_retirada', 'entregue', name='status_encomenda_enum' ),
        default='aguardando_retirada',
        nullable=False
    )
    data_recebimento: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now())
    data_entrega: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    retirado_por: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    condominio: Mapped["Condominio"] = relationship()
    unidade: Mapped["Unidade"] = relationship()
    porteiro: Mapped["Usuario"] = relationship()