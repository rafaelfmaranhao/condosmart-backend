from time import timezone
from sqlalchemy import UniqueConstraint
from typing import List
import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Text, DateTime, ForeignKey, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.extensions import db

class Aviso(db.Model):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    __tablename__ = 'avisos'

    id:Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    titulo: Mapped[str] = mapped_column(String(150), nullable= False)
    conteudo: Mapped[str] = mapped_column(Text, nullable=False)
    prioridade: Mapped[str] = mapped_column(String(20), default= 'normal')
    condominio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('condominios.id'), nullable=False)
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('usuarios.id'), nullable=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Enquete(db.Model):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    __tablename__ = 'enquete'

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    pergunta: Mapped[str] = mapped_column(String(255), nullable=False)
    condominio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('condominios.id'), nullable=False)
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('usuarios.id'), nullable=False)

    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    encerra_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    opcoes: Mapped[List['OpcaoEnquete']] = relationship (
        back_populates='enquete', cascade='all, delete-orphan'
    )
    votos: Mapped[List['VotosEnquetes']] = relationship(
        back_populates='enquete', cascade='all, delete-orphan'
    )


class OpcaoEnquete(db.Model):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    __tablename__ = 'opcoes_enquete'

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    texto: Mapped[str] = mapped_column(String(150), nullable=False)
    enquete_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("enquete.id"), nullable=False)
    enquete: Mapped['Enquete'] = relationship(back_populates='opcoes')
    votos: Mapped[List['VotosEnquetes']] = relationship(
        back_populates='opcao', cascade='all, delete-orphan'
    )


class VotosEnquetes(db.Model):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    __tablename__ = 'votos_enquetes'


    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    enquete_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('enquete.id'), nullable=False)
    opcao_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('opcoes_enquete.id'), nullable=False)
    votado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    usuario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('usuarios.id'), nullable=False)
    enquete: Mapped['Enquete'] = relationship(back_populates='votos')
    opcao: Mapped['OpcaoEnquete'] = relationship(back_populates='votos')

    __table_args__ = (
        UniqueConstraint('enquete_id', 'usuario_id', name='uq_voto_unico_por_enquete'),
    )