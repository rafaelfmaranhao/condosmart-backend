import uuid
from app.models.comunicacao import Aviso
from app.extensions import db

class AvisoService:
    @staticmethod
    def criar(condominio_id: uuid.UUID, usuario_id: uuid.UUID, titulo: str, conteudo: str, prioridade: str = 'normal'):
        novo_aviso = Aviso(
            condominio_id = condominio_id,
            usuario_id = usuario_id,
            titulo = titulo,
            conteudo = conteudo,
            prioridade = prioridade
        )
        db.session.add(novo_aviso)
        db.session.commit()
        return novo_aviso
    @staticmethod
    def listar(condominio_id: uuid.UUID):
        stmt = (
            db.select(Aviso)
            .where(Aviso.condominio_id == condominio_id)
            .order_by(Aviso.criado_em.desc())
        )
        return db.session.scalars(stmt).all()
    @staticmethod
    def deletar(aviso_id, usuario_id):
        aviso = Aviso.query.get(aviso_id)
        if not aviso:
            return False
        db.session.delete(aviso)
        db.session.commit()
        return True
    @staticmethod
    def atalizar(aviso_id, titulo, conteudo, prioridade):
        aviso = Aviso.query.get(aviso_id)
        if not aviso:
            raise Exception('Aviso não encontrado.')
        aviso.titulo = titulo
        aviso.conteudo = conteudo
        aviso.prioridade = prioridade
        db.session.commit()
        return aviso