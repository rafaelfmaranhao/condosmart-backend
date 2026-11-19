import uuid
from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from app.extensions import db
from app.models.ocorrencia import Ocorrencia
from app.models.condominio import Condominio, Bloco, Unidade
from app.models.vinculo import VinculoUnidade
from app.services.permissao_service import PermissaoService
from app.utils.data_hora import agora_utc


CATEGORIAS_VALIDAS = {"barulho", "manutencao", "limpeza", "seguranca", "geral"}
STATUS_VALIDOS = {"aberta", "em_analise", "resolvida", "arquivada"}


class OcorrenciaService:

    @staticmethod
    def _resolver_e_validar_unidade(
        condominio_id: uuid.UUID,
        usuario_id: uuid.UUID,
        unidade_id: Optional[uuid.UUID],
    ) -> Optional[uuid.UUID]:
        """
        Garante que a unidade pertence ao condomínio e que o morador possui vínculo ativo nela.
        Se unidade_id não for informada, tenta localizar automaticamente a unidade ativa do morador no condomínio.
        """
        eh_gestor = PermissaoService.eh_sindico(usuario_id, condominio_id)

        if unidade_id is not None:

            stmt_unidade = (
                select(Unidade.id)
                .join(Bloco, Bloco.id == Unidade.bloco_id)
                .where(
                    Unidade.id == unidade_id,
                    Bloco.condominio_id == condominio_id,
                )
            )
            if db.session.scalar(stmt_unidade) is None:
                raise ValueError("A unidade informada não pertence a este condomínio.")

            if not eh_gestor:
                stmt_vinculo = select(VinculoUnidade.id).where(
                    VinculoUnidade.usuario_id == usuario_id,
                    VinculoUnidade.unidade_id == unidade_id,
                    VinculoUnidade.ativo.is_(True),
                )
                if db.session.scalar(stmt_vinculo) is None:
                    raise PermissionError("Você não possui vínculo ativo com a unidade selecionada.")

            return unidade_id

        stmt_auto = (
            select(VinculoUnidade.unidade_id)
            .join(Unidade, Unidade.id == VinculoUnidade.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                VinculoUnidade.usuario_id == usuario_id,
                Bloco.condominio_id == condominio_id,
                VinculoUnidade.ativo.is_(True),
            )
        )
        return db.session.scalar(stmt_auto)

    @staticmethod
    def criar_ocorrencia(
        condominio_id: uuid.UUID,
        usuario_id: uuid.UUID,
        titulo: str,
        descricao: str,
        categoria: str = "geral",
        unidade_id: Optional[uuid.UUID] = None,
    ) -> Ocorrencia:
        """Registra uma nova reclamação/ocorrência vinculada ao condomínio."""
        PermissaoService.validar_acesso_condominio(usuario_id, condominio_id)

        condominio = db.session.get(Condominio, condominio_id)
        if not condominio:
            raise ValueError("Condomínio não encontrado.")

        titulo_limpo = (titulo or "").strip()
        if not titulo_limpo:
            raise ValueError("O título da ocorrência é obrigatório.")

        descricao_limpa = (descricao or "").strip()
        if len(descricao_limpa) < 5:
            raise ValueError("A descrição deve conter pelo menos 5 caracteres.")

        categoria_limpa = (categoria or "geral").strip().lower()
        if categoria_limpa not in CATEGORIAS_VALIDAS:
            categoria_limpa = "geral"

        unidade_validada_id = OcorrenciaService._resolver_e_validar_unidade(
            condominio_id=condominio_id,
            usuario_id=usuario_id,
            unidade_id=unidade_id,
        )

        ocorrencia = Ocorrencia(
            condominio_id=condominio_id,
            unidade_id=unidade_validada_id,
            usuario_id=usuario_id,
            titulo=titulo_limpo,
            categoria=categoria_limpa,
            descricao=descricao_limpa,
            status="aberta",
        )
        db.session.add(ocorrencia)
        db.session.commit()
        return ocorrencia

    @staticmethod
    def listar_ocorrencias(
        condominio_id: uuid.UUID,
        usuario_id: uuid.UUID,
        apenas_minhas: bool = False,
        status: Optional[str] = None,
    ) -> List[Ocorrencia]:
        """Lista ocorrências do condomínio (ou apenas do autor)."""
        PermissaoService.validar_acesso_condominio(usuario_id, condominio_id)

        if not PermissaoService.eh_sindico(usuario_id, condominio_id):
            apenas_minhas = True

        stmt = (
            select(Ocorrencia)
            .options(
                joinedload(Ocorrencia.usuario),
                joinedload(Ocorrencia.unidade).joinedload(Unidade.bloco),
            )
            .where(Ocorrencia.condominio_id == condominio_id)
        )

        if apenas_minhas:
            stmt = stmt.where(Ocorrencia.usuario_id == usuario_id)

        if status and status in STATUS_VALIDOS:
            stmt = stmt.where(Ocorrencia.status == status)

        stmt = stmt.order_by(Ocorrencia.criado_em.desc())
        return list(db.session.scalars(stmt).unique().all())

    @staticmethod
    def responder_ocorrencia(
        ocorrencia_id: uuid.UUID,
        usuario_id: uuid.UUID,
        status: str,
        resposta_sindico: Optional[str] = None,
    ) -> Ocorrencia:
        """Atualiza status e resposta oficial da ocorrência (apenas síndico)."""
        ocorrencia = db.session.get(Ocorrencia, ocorrencia_id)
        if not ocorrencia:
            raise ValueError("Ocorrência não encontrada.")

        PermissaoService.validar_sindico(usuario_id, ocorrencia.condominio_id)

        status_limpo = (status or "").strip().lower()
        if status_limpo not in STATUS_VALIDOS:
            raise ValueError("Status inválido.")

        ocorrencia.status = status_limpo
        if resposta_sindico is not None:
            texto_resposta = resposta_sindico.strip()
            ocorrencia.resposta_sindico = texto_resposta or None
            if texto_resposta:
                ocorrencia.respondido_em = agora_utc()

        db.session.commit()
        return ocorrencia