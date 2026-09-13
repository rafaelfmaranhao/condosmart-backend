from app.models.condominio import Condominio
from app.extensions import db

class CondominioService:
    @staticmethod
    def criar_condominio(nome: str, endereco: str, cnpj: str = None) -> Condominio:
        condominio = Condominio(nome=nome, endereco=endereco, cnpj=cnpj)
        db.session.add(condominio)
        db.session.commit()
        return condominio

    @staticmethod
    def listar_todos():
        stmt = db.select(Condominio).order_by(Condominio.nome)
        return db.session.scalars(stmt).all()
