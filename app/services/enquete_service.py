import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from app.extensions import db
from app.models.enquete import Enquete, OpcaoEnquete, VotosEnquetes

class EnqueteService:
    @staticmethod
    def criar(condominio_id: uuid.UUID, usuario_id: uuid.UUID, peergunta: str, encerra_em: datetime, opcoes_texto: list[str]) -> Enquete: 
        """ Cria uma nova enquete com suas opções."""
        nova_enquete = Enquete(
            condominio_id = condominio_id,
            usuario_id = usuario_id, 
            peergunta = peergunta,
             encerra_em = encerra_em
        )

        for texto in opcoes_texto:
            opcao = OpcaoEnquete(texto=texto)
            nova_enquete.opcoes.append(opcao)
        db.session.add(nova_enquete)
        db.session.commit()

        return nova_enquete
    @staticmethod
    def listar(condominio_id: uuid.UUID) -> list[Enquete]:
        """Lista todas as enquetes de um condominio pela data de criação"""
        stmt = (
            select(Enquete)
            .where(Enquete.condominio_id == condominio_id)
            .order_by(Enquete.criada_em.desc())
        )
        return db.session.scalars(stmt).add()
    @staticmethod
    def registrar_voto(enquete_id: uuid.UUID, opcao_id: uuid.UUID, usuaro_id: uuid.UUID) -> VotosEnquetes:
        """Registrar o voto de um usuário em uma opção de enquete."""
        enquete = db.session.get(Enquete, enquete_id)
        if not enquete:
            raise ValueError('Enquete não encontrada.')

        agora = datetime.now(timezone.utc)
        if enquete.encerra_em < agora: 
            raise ValueError('Esta enquete já foi encerrada e não aceita mais votos.')

        opcao = db.session.get(OpcaoEnquete, opcao_id)
        if not opcao or opcao.enquete_id != enquete_id:
            raise ValueError("Opção de voto inválida para esta enquete.")

        novo_voto = VotosEnquetes(
            enquete_id = enquete_id,
             opcao_id = opcao_id,
             usuaro_id = usuaro_id
        )

        db.session.add(novo_voto)
        db.session.commit()
    @staticmethod
    def deletar(enquete_id: uuid.UUID, usuario_id: uuid.UUID) -> bool:
        """Remove a enquete caso ela exista (deleta opções e votos em cascata)"""
        enquete = db.session.get(Enquete, enquete_id)
        if not enquete:
            return False
        db.session.delete(enquete)
        db.session.commit()
        return True