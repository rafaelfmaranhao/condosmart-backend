from app.models.condominio import Condominio
from app.extensions import db

class CondominioService:
    @staticmethod
    def listar():
        stmt = db.select(Condominio).order_by(Condominio.nome)
        return db.session.scalars(stmt).all()

    @staticmethod
    def cadastrar(nome: str, endereco: str, cnpj: str = None) -> Condominio:
        condominio = Condominio(nome=nome, endereco=endereco, cnpj=cnpj)
        db.session.add(condominio)
        db.session.commit()
        return condominio
