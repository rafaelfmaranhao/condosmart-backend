import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import select
from app.extensions import db
from app.models.comunicacao import Enquete, OpcaoEnquete, VotosEnquetes
from app.services.permissao_service import PermissaoService


class EnqueteService:

    @staticmethod
    def criar(condominio_id: uuid.UUID, usuario_id: uuid.UUID, pergunta: str, encerra_em: datetime, opcoes_texto: list[str]) -> Enquete: 
        """Cria uma nova enquete oficial com suas opções (apenas síndico)."""
        PermissaoService.validar_sindico(usuario_id, condominio_id)

        nova_enquete = Enquete(
            condominio_id=condominio_id,
            usuario_id=usuario_id, 
            pergunta=pergunta.strip(),
            encerra_em=encerra_em
        )

        for texto in opcoes_texto:
            opcao = OpcaoEnquete(texto=texto.strip())
            nova_enquete.opcoes.append(opcao)

        db.session.add(nova_enquete)
        db.session.commit()
        return nova_enquete

    @staticmethod
    def listar(condominio_id: uuid.UUID, usuario_id: Optional[uuid.UUID] = None) -> list[Enquete]:
        """Lista todas as enquetes de um condomínio para usuários vinculados."""
        if usuario_id:
            PermissaoService.validar_acesso_condominio(usuario_id, condominio_id)

        stmt = (
            select(Enquete)
            .where(Enquete.condominio_id == condominio_id)
            .order_by(Enquete.criada_em.desc())
        )
        return list(db.session.scalars(stmt).all())

    @staticmethod
    def registrar_voto(enquete_id: uuid.UUID, opcao_id: uuid.UUID, usuario_id: uuid.UUID) -> VotosEnquetes:
        """Registra o voto único de um usuário vinculado ao condomínio da enquete."""
        enquete = db.session.get(Enquete, enquete_id)
        if not enquete:
            raise ValueError('Enquete não encontrada.')

        # 1. Garante que o usuário pertence ao condomínio da enquete
        PermissaoService.validar_acesso_condominio(usuario_id, enquete.condominio_id)

        # 2. Valida expiração da enquete com suporte seguro a timezone
        agora = datetime.now(timezone.utc)
        encerra_em_dt = enquete.encerra_em
        if encerra_em_dt and encerra_em_dt.tzinfo is None:
            encerra_em_dt = encerra_em_dt.replace(tzinfo=timezone.utc)
        if encerra_em_dt and encerra_em_dt < agora: 
            raise ValueError('Esta enquete já foi encerrada e não aceita mais votos.')

        # 3. Valida se a opção pertence a esta enquete
        opcao = db.session.get(OpcaoEnquete, opcao_id)
        if not opcao or opcao.enquete_id != enquete_id:
            raise ValueError("Opção de voto inválida para esta enquete.")

        # 4. Impede voto duplicado do mesmo usuário
        stmt_ja_votou = select(VotosEnquetes).where(
            VotosEnquetes.enquete_id == enquete_id,
            VotosEnquetes.usuario_id == usuario_id
        )
        if db.session.scalar(stmt_ja_votou):
            raise ValueError("Você já votou nesta enquete.")

        novo_voto = VotosEnquetes(
            enquete_id=enquete_id,
            opcao_id=opcao_id,
            usuario_id=usuario_id
        )

        db.session.add(novo_voto)
        db.session.commit()
        return novo_voto

    @staticmethod
    def deletar(enquete_id: uuid.UUID, usuario_id: uuid.UUID) -> bool:
        """Remove a enquete caso o usuário seja o criador ou síndico do condomínio."""
        enquete = db.session.get(Enquete, enquete_id)
        if not enquete:
            return False

        pode_deletar = (enquete.usuario_id == usuario_id) or PermissaoService.eh_sindico(usuario_id, enquete.condominio_id)
        if not pode_deletar:
            raise PermissionError("Você não tem permissão para excluir esta enquete.")

        db.session.delete(enquete)
        db.session.commit()
        return True
