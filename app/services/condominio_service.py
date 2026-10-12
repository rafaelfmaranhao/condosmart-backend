from typing_extensions import Optional
import uuid
import re
from app.models.condominio import Condominio, Bloco, Unidade
from app.models.vinculo import VinculoCondominio, VinculoUnidade
from app.extensions import db

class CondominioService:
    @staticmethod
    def listar(usuario_id: uuid.UUID):
        subq_condo = (
            db.select(VinculoCondominio.condominio_id)
            .where(
                VinculoCondominio.usuario_id == usuario_id,
                VinculoCondominio.ativo.is_(True)
            )
        )

        subq_unidade = (
            db.select(Bloco.condominio_id)
            .join(Unidade, Unidade.bloco_id == Bloco.id)
            .join(VinculoUnidade, VinculoUnidade.unidade_id == Unidade.id)
            .where(
                VinculoUnidade.usuario_id == usuario_id,
                VinculoUnidade.ativo.is_(True)
            )
        )

        condominio_ids = subq_condo.union(subq_unidade)

        stmt = (
            db.select(Condominio)
            .where(Condominio.id.in_(condominio_ids))
            .order_by(Condominio.nome)
        )
        return db.session.scalars(stmt).all()

    @staticmethod
    def cadastrar(usuario_id: uuid.UUID, nome: str, endereco: str, cnpj: Optional[str] = None) -> Condominio:
        cnpj_formatado = None
        if cnpj and cnpj.strip():
            digitos_cnpj = re.sub(r"\D", "", cnpj)
            if len(digitos_cnpj) != 14:
                raise ValueError("O CNPJ deve conter exatamente 14 dígitos numéricos.")

            cnpj_formatado = (
                f"{digitos_cnpj[:2]}.{digitos_cnpj[2:5]}.{digitos_cnpj[5:8]}/"
                f"{digitos_cnpj[8:12]}-{digitos_cnpj[12:]}"
            )

            stmt = db.select(Condominio).where(Condominio.cnpj == cnpj_formatado)
            if db.session.scalar(stmt):
                raise ValueError("CNPJ já cadastrado para outro condomínio.")

        condominio = Condominio(nome=nome.strip(), endereco=endereco.strip(), cnpj=cnpj_formatado)
        db.session.add(condominio)
        db.session.flush()

        vinculo_sindico = VinculoCondominio(
            usuario_id=usuario_id,
            condominio_id=condominio.id,
            papel="sindico"
        )
        db.session.add(vinculo_sindico)
        db.session.commit()
        return condominio
