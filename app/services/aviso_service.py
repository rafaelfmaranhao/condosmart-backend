import uuid
from typing import Optional
from app.models.comunicacao import Aviso
from app.extensions import db
from app.services.permissao_service import PermissaoService


class AvisoService:

    @staticmethod
    def criar(condominio_id: uuid.UUID, usuario_id: uuid.UUID, titulo: str, conteudo: str, prioridade: str = 'normal'):
        """Cria um novo aviso oficial no condomínio (apenas síndico)."""
        PermissaoService.validar_sindico(usuario_id, condominio_id)

        novo_aviso = Aviso(
            condominio_id=condominio_id,
            usuario_id=usuario_id,
            titulo=titulo.strip(),
            conteudo=conteudo.strip(),
            prioridade=prioridade
        )
        db.session.add(novo_aviso)
        db.session.commit()
        return novo_aviso

    @staticmethod
    def listar(condominio_id: uuid.UUID, usuario_id: Optional[uuid.UUID] = None):
        """Lista os avisos de um condomínio para usuários que possuem vínculo."""
        if usuario_id:
            PermissaoService.validar_acesso_condominio(usuario_id, condominio_id)

        stmt = (
            db.select(Aviso)
            .where(Aviso.condominio_id == condominio_id)
            .order_by(Aviso.criado_em.desc())
        )
        return list(db.session.scalars(stmt).all())

    @staticmethod
    def deletar(aviso_id: uuid.UUID, usuario_id: uuid.UUID) -> bool:
        """Exclui um aviso caso o usuário seja o autor ou síndico do condomínio."""
        aviso = db.session.get(Aviso, aviso_id)
        if not aviso:
            return False

        # Valida se é o autor ou síndico
        pode_excluir = (aviso.usuario_id == usuario_id) or PermissaoService.eh_sindico(usuario_id, aviso.condominio_id)
        if not pode_excluir:
            raise PermissionError("Você não tem permissão para excluir este aviso.")

        db.session.delete(aviso)
        db.session.commit()
        return True

    @staticmethod
    def atualizar(aviso_id: uuid.UUID, usuario_id: uuid.UUID, titulo: str, conteudo: str, prioridade: str):
        """Atualiza um aviso caso o usuário seja o autor ou síndico do condomínio."""
        aviso = db.session.get(Aviso, aviso_id)
        if not aviso:
            raise ValueError("Aviso não encontrado.")

        pode_editar = (aviso.usuario_id == usuario_id) or PermissaoService.eh_sindico(usuario_id, aviso.condominio_id)
        if not pode_editar:
            raise PermissionError("Você não tem permissão para editar este aviso.")

        aviso.titulo = titulo.strip()
        aviso.conteudo = conteudo.strip()
        aviso.prioridade = prioridade
        db.session.commit()
        return aviso

    # Alias para compatibilidade caso haja chamadas com typo antigo
    atalizar = atualizar
