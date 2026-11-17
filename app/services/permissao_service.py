import uuid
from app.models.condominio import Bloco, Unidade
from app.models.vinculo import VinculoCondominio, VinculoUnidade
from app.extensions import db


class PermissaoService:
    @staticmethod
    def tem_gestao(usuario_id: uuid.UUID, condominio_id: uuid.UUID) -> bool:
        return db.session.scalar(
            db.select(VinculoCondominio.id).where(
                VinculoCondominio.usuario_id == usuario_id,
                VinculoCondominio.condominio_id == condominio_id,
                VinculoCondominio.papel.in_(["sindico", "administrador"]),
                VinculoCondominio.ativo.is_(True),
            )
        ) is not None

    @staticmethod
    def validar_operacao_portaria(usuario_id: uuid.UUID, condominio_id: uuid.UUID):
        stmt = db.select(VinculoCondominio.id).where(
            VinculoCondominio.usuario_id == usuario_id,
            VinculoCondominio.condominio_id == condominio_id,
            VinculoCondominio.papel.in_(["sindico", "porteiro", "administrador"]),
            VinculoCondominio.ativo.is_(True),
        )
        if db.session.scalar(stmt) is None:
            raise PermissionError("Você não tem permissão para consultar a portaria deste condomínio.")

    @staticmethod
    def eh_sindico(usuario_id: uuid.UUID, condominio_id: uuid.UUID) -> bool:
        """Verifica se o usuário possui vínculo ativo como síndico no condomínio."""
        stmt = db.select(VinculoCondominio).where(
            VinculoCondominio.usuario_id == usuario_id,
            VinculoCondominio.condominio_id == condominio_id,
            VinculoCondominio.papel == "sindico",
            VinculoCondominio.ativo.is_(True),
        )
        return db.session.scalar(stmt) is not None

    @staticmethod
    def validar_sindico(usuario_id: uuid.UUID, condominio_id: uuid.UUID):
        """Lança PermissionError se o usuário não for síndico ativo do condomínio."""
        if not PermissaoService.eh_sindico(usuario_id, condominio_id):
            raise PermissionError("Apenas o síndico deste condomínio tem permissão para realizar esta operação.")

    @staticmethod
    def tem_acesso_condominio(usuario_id: uuid.UUID, condominio_id: uuid.UUID) -> bool:
        """Verifica se o usuário pertence ao condomínio (como síndico/administrador ou morador/proprietário)."""
        # 1. Verifica vínculo direto com o condomínio (síndico, porteiro, administrador)
        stmt_cond = db.select(VinculoCondominio).where(
            VinculoCondominio.usuario_id == usuario_id,
            VinculoCondominio.condominio_id == condominio_id,
            VinculoCondominio.ativo.is_(True),
        )
        if db.session.scalar(stmt_cond):
            return True

        # 2. Verifica vínculo com alguma unidade do condomínio (morador ou proprietário)
        stmt_unid = (
            db.select(VinculoUnidade)
            .join(Unidade, Unidade.id == VinculoUnidade.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                VinculoUnidade.usuario_id == usuario_id,
                Bloco.condominio_id == condominio_id,
                VinculoUnidade.ativo.is_(True),
            )
        )
        return db.session.scalar(stmt_unid) is not None

    @staticmethod
    def validar_acesso_condominio(usuario_id: uuid.UUID, condominio_id: uuid.UUID):
        """Lança PermissionError se o usuário não tiver nenhum vínculo ativo com o condomínio."""
        if not PermissaoService.tem_acesso_condominio(usuario_id, condominio_id):
            raise PermissionError("Você não tem permissão para acessar os dados deste condomínio.")

