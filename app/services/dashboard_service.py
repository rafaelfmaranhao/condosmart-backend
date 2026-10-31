import uuid
from datetime import timedelta
from app.models.condominio import Condominio, Bloco, Unidade
from app.models.vinculo import VinculoCondominio, VinculoUnidade
from app.models.financeiro import Cobranca
from app.models.reserva import EspacoComum, Reserva
from app.models.usuario import Usuario
from app.extensions import db
from app.services.permissao_service import PermissaoService
from app.utils.data_hora import agora_utc, hoje_local


class DashboardService:

    @staticmethod
    def obter_resumo(condominio_id: uuid.UUID, usuario_id: uuid.UUID):
        """Retorna métricas consolidadas do condomínio para o dashboard."""
        PermissaoService.validar_acesso_condominio(usuario_id, condominio_id)

        # Dados do condomínio
        condominio = db.session.get(Condominio, condominio_id)
        if not condominio:
            raise ValueError("Condomínio não encontrado.")

        # Nome do síndico logado
        usuario = db.session.get(Usuario, usuario_id)
        nome_sindico = usuario.nome if usuario else "Síndico"

        # Total de unidades do condomínio
        stmt_unidades = (
            db.select(db.func.count(Unidade.id))
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(Bloco.condominio_id == condominio_id)
        )
        total_unidades = db.session.scalar(stmt_unidades) or 0

        # Unidades ocupadas (com pelo menos 1 vínculo ativo)
        stmt_ocupadas = (
            db.select(db.func.count(db.func.distinct(VinculoUnidade.unidade_id)))
            .join(Unidade, Unidade.id == VinculoUnidade.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                Bloco.condominio_id == condominio_id,
                VinculoUnidade.ativo.is_(True),
            )
        )
        unidades_ocupadas = db.session.scalar(stmt_ocupadas) or 0

        # Total de moradores ativos
        stmt_moradores = (
            db.select(db.func.count(VinculoUnidade.id))
            .join(Unidade, Unidade.id == VinculoUnidade.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                Bloco.condominio_id == condominio_id,
                VinculoUnidade.ativo.is_(True),
            )
        )
        total_moradores = db.session.scalar(stmt_moradores) or 0

        # Inadimplência: cobranças atrasadas (vencidas e não pagas)
        hoje = hoje_local()
        stmt_total_cobrancas = (
            db.select(db.func.count(Cobranca.id))
            .join(Unidade, Unidade.id == Cobranca.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                Bloco.condominio_id == condominio_id,
                Cobranca.status != "cancelado",
            )
        )
        total_cobrancas = db.session.scalar(stmt_total_cobrancas) or 0

        stmt_atrasadas = (
            db.select(db.func.count(Cobranca.id))
            .join(Unidade, Unidade.id == Cobranca.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                Bloco.condominio_id == condominio_id,
                Cobranca.status.in_(["pendente", "atrasado"]),
                Cobranca.data_vencimento < hoje,
            )
        )
        cobrancas_atrasadas = db.session.scalar(stmt_atrasadas) or 0

        taxa_inadimplencia = 0
        if total_cobrancas > 0:
            taxa_inadimplencia = round((cobrancas_atrasadas / total_cobrancas) * 100, 1)

        # Total de blocos
        stmt_blocos = (
            db.select(db.func.count(Bloco.id))
            .where(Bloco.condominio_id == condominio_id)
        )
        total_blocos = db.session.scalar(stmt_blocos) or 0

        # Métricas de reservas (próximos 7 dias e pendentes de aprovação)
        agora = agora_utc()
        limite_semana_utc = agora + timedelta(days=7)

        stmt_reservas_semana = (
            db.select(db.func.count(Reserva.id))
            .join(EspacoComum, EspacoComum.id == Reserva.espaco_id)
            .where(
                EspacoComum.condominio_id == condominio_id,
                Reserva.status.in_(["pendente", "aprovada"]),
                Reserva.inicio >= agora,
                Reserva.inicio <= limite_semana_utc,
            )
        )
        reservas_semana = db.session.scalar(stmt_reservas_semana) or 0

        stmt_reservas_pendentes = (
            db.select(db.func.count(Reserva.id))
            .join(EspacoComum, EspacoComum.id == Reserva.espaco_id)
            .where(
                EspacoComum.condominio_id == condominio_id,
                Reserva.status == "pendente",
            )
        )
        reservas_pendentes = db.session.scalar(stmt_reservas_pendentes) or 0

        return {
            "condominio": {
                "id": str(condominio.id),
                "nome": condominio.nome,
                "endereco": condominio.endereco,
            },
            "sindico_nome": nome_sindico,
            "total_blocos": total_blocos,
            "total_unidades": total_unidades,
            "unidades_ocupadas": unidades_ocupadas,
            "unidades_vagas": total_unidades - unidades_ocupadas,
            "total_moradores": total_moradores,
            "reservas_semana": reservas_semana,
            "reservas_pendentes": reservas_pendentes,
            "inadimplencia": {
                "taxa_percentual": taxa_inadimplencia,
                "cobrancas_atrasadas": cobrancas_atrasadas,
                "total_cobrancas": total_cobrancas,
            },
        }
