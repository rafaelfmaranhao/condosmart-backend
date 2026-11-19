import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Text, DateTime, ForeignKey, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.extensions import db
from app.utils.data_hora import garantir_utc

class Ocorrencia(db.Model):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        __tablename__ = 'ocorrencias'

    id:Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    condominio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('condominios.id'), nullable=False)
    unidade_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey('unidades.id'), nullable=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('usuarios.id'), nullable=False)

    titulo: Mapped[str] = mapped_column(String(150), nullable=False)
    categoria: Mapped[str] = mapped_column(String(50), default='geral', nullable=False)
    descricao: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default='aberta', nullable=False)

    resposta_sindico: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    respondido_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now(), onupdate=func.now())

    usuario = relationship('Usuario', lazy='joined')
    unidade = relationship('Unidade', lazy='joined')

    @property
    def criado_em_utc(self) -> Optional[datetime]:
        return garantir_utc(self.criado_em)

    @property
    def respondido_em_utc(self) -> Optional[datetime]:
        return garantir_utc(self.respondido_em)