import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Text, DateTime, ForeignKey, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.extensions import db

class Aviso(db.Model):
    __tablename__ = 'avisos'

    id:Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    titulo: Mapped[str] = mapped_column(String(150), nullable= False)
    conteudo: Mapped[str] = mapped_column(Text, nullable=False)
    prioridade: Mapped[str] = mapped_column(String(20), default= 'normal')
    condominio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('condominios.id'), nullable=False)
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('usuarios.id'), nullable=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
