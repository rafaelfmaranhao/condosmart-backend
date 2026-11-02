import uuid
from datetime import datetime
from app.extensions import db
from app.models.portaria import RegistroAcesso, Encomenda

class PortariaOperacaoService:

    @staticmethod
    def listar_ultimos_acessos(condominio_id: uuid.UUID, limite: int = 10):
        stmt=(
            db.select(RegistroAcesso)
            .where(RegistroAcesso.condominio_id == condominio_id)
            .order_by(RegistroAcesso.data_entrada.desc())
            .limit(limite)
        )
        acessos = db.session.scalars(stmt).all()
        return [
            {
                "id": str(a.id),
                "nome_visitante": a.nome_visitante,
                "tipo": a.tipo,
                "unidade_numero": a.unidade.numero if a.unidade else "N/A",
                "data_entrada": a.data_entrada.strftime('%H:%M') if a.data_entrada else '',
                "data_saida": a.data_saida.strftime('%H:%M') if a.data_saida else None
            }
            for a in acessos
        ]
    @staticmethod
    def listar_encomendas_pendentes(condominio_id: uuid.UUID):
        stmt = (
            db.select(Encomenda)
            .where(
                Encomenda.condominio_id == condominio_id,
                Encomenda.status == 'aguardando_retirada'
            )
            .order_by(Encomenda.data_recebimento.asc())
        )
        encomendas = db.session.scalars(stmt).all()
        return[
            {
                "id": str(e.id),
                'descricao' : e.descricao,
                "unidade_numero": e.unidade.numero,
                "data_recebimento": e.data_recebimento.strftime("%d/%m")
            }
            for e in encomendas
        ]