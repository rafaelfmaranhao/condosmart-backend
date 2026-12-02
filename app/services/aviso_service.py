import uuid
from typing import Optional
from sqlalchemy import or_
from sqlalchemy.orm import joinedload
from app.models.comunicacao import Aviso
from app.models.condominio import Bloco, Unidade
from app.models.usuario import Usuario
from app.models.vinculo import VinculoCondominio, VinculoUnidade
from app.extensions import db
from app.services.permissao_service import PermissaoService

ROTULO_PAPEL = {
    "sindico": "Síndico",
    "administrador": "Administrador",
    "porteiro": "Porteiro",
    "morador": "Morador",
    "proprietario": "Proprietário",
}


class AvisoService:

    @staticmethod
    def criar(
        condominio_id: uuid.UUID,
        usuario_id: uuid.UUID,
        titulo: str,
        conteudo: str,
        prioridade: str = "normal",
        destinatario_id: Optional[uuid.UUID] = None,
    ):
        """Cria um novo aviso oficial (geral ou particular) no condomínio (apenas síndico)."""
        PermissaoService.validar_sindico(usuario_id, condominio_id)

        if destinatario_id is not None:
            if not PermissaoService.tem_acesso_condominio(destinatario_id, condominio_id):
                raise ValueError(
                    "O destinatário selecionado não possui vínculo ativo neste condomínio."
                )

        novo_aviso = Aviso(
            condominio_id=condominio_id,
            usuario_id=usuario_id,
            destinatario_id=destinatario_id,
            titulo=titulo.strip(),
            conteudo=conteudo.strip(),
            prioridade=prioridade,
        )
        db.session.add(novo_aviso)
        db.session.commit()
        return novo_aviso

    @staticmethod
    def listar(condominio_id: uuid.UUID, usuario_id: Optional[uuid.UUID] = None):
        """Lista os avisos do condomínio respeitando a privacidade de avisos particulares."""
        if usuario_id:
            PermissaoService.validar_acesso_condominio(usuario_id, condominio_id)

        stmt = (
            db.select(Aviso)
            .options(joinedload(Aviso.destinatario))
            .where(Aviso.condominio_id == condominio_id)
        )

        # Usuários sem perfil de gestão veem apenas avisos gerais ou particulares direcionados a eles
        if usuario_id and not PermissaoService.tem_gestao(usuario_id, condominio_id):
            stmt = stmt.where(
                or_(
                    Aviso.destinatario_id.is_(None),
                    Aviso.destinatario_id == usuario_id,
                )
            )

        stmt = stmt.order_by(Aviso.criado_em.desc())
        return list(db.session.scalars(stmt).all())

    @staticmethod
    def listar_destinatarios(condominio_id: uuid.UUID, usuario_id: uuid.UUID):
        """Lista todos os usuários com vínculo ativo no condomínio para envio de aviso particular."""
        PermissaoService.validar_sindico(usuario_id, condominio_id)

        usuarios_mapa: dict[uuid.UUID, dict] = {}

        def _adicionar(uid: uuid.UUID, nome: str, email: str, detalhe: str):
            item = usuarios_mapa.get(uid)
            if not item:
                usuarios_mapa[uid] = {
                    "usuario_id": str(uid),
                    "nome": nome,
                    "email": email,
                    "detalhes_lista": [detalhe],
                }
            elif detalhe not in item["detalhes_lista"]:
                item["detalhes_lista"].append(detalhe)

        stmt_condo = (
            db.select(Usuario.id, Usuario.nome, Usuario.email, VinculoCondominio.papel)
            .join(VinculoCondominio, VinculoCondominio.usuario_id == Usuario.id)
            .where(
                VinculoCondominio.condominio_id == condominio_id,
                VinculoCondominio.ativo.is_(True),
            )
        )
        for uid, nome, email, papel in db.session.execute(stmt_condo).all():
            _adicionar(uid, nome, email, ROTULO_PAPEL.get(papel, papel))

        stmt_unid = (
            db.select(
                Usuario.id,
                Usuario.nome,
                Usuario.email,
                VinculoUnidade.tipo_vinculo,
                Unidade.numero,
                Bloco.nome,
            )
            .join(VinculoUnidade, VinculoUnidade.usuario_id == Usuario.id)
            .join(Unidade, Unidade.id == VinculoUnidade.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                Bloco.condominio_id == condominio_id,
                VinculoUnidade.ativo.is_(True),
            )
        )
        for uid, nome, email, tipo_vinculo, num_unid, nome_bloco in db.session.execute(stmt_unid).all():
            papel_txt = ROTULO_PAPEL.get(tipo_vinculo, tipo_vinculo)
            detalhe = f"{papel_txt} ({nome_bloco} - Apto {num_unid})"
            _adicionar(uid, nome, email, detalhe)

        resultado = [
            {
                "usuario_id": item["usuario_id"],
                "nome": item["nome"],
                "email": item["email"],
                "detalhes": " • ".join(item["detalhes_lista"]),
            }
            for item in usuarios_mapa.values()
        ]
        resultado.sort(key=lambda x: x["nome"].lower())
        return resultado

    @staticmethod
    def deletar(aviso_id: uuid.UUID, usuario_id: uuid.UUID) -> bool:
        """Exclui um aviso caso o usuário possua vínculo ativo de gestão no condomínio."""
        aviso = db.session.get(Aviso, aviso_id)
        if not aviso:
            return False

        if not PermissaoService.tem_gestao(usuario_id, aviso.condominio_id):
            raise PermissionError("Você não tem permissão para excluir este aviso.")

        db.session.delete(aviso)
        db.session.commit()
        return True

    @staticmethod
    def atualizar(aviso_id: uuid.UUID, usuario_id: uuid.UUID, titulo: str, conteudo: str, prioridade: str):
        """Atualiza um aviso caso o usuário possua vínculo ativo de gestão no condomínio."""
        aviso = db.session.get(Aviso, aviso_id)
        if not aviso:
            raise ValueError("Aviso não encontrado.")

        if not PermissaoService.tem_gestao(usuario_id, aviso.condominio_id):
            raise PermissionError("Você não tem permissão para editar este aviso.")

        if not isinstance(titulo, str) or not titulo.strip() or not isinstance(conteudo, str) or not conteudo.strip():
            raise ValueError("Título e conteúdo são obrigatórios.")

        aviso.titulo = titulo.strip()
        aviso.conteudo = conteudo.strip()
        aviso.prioridade = prioridade
        db.session.commit()
        return aviso
