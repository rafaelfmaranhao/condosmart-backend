from typing_extensions import Optional
import uuid
from app.models.condominio import Condominio, Bloco, Unidade
from app.models.vinculo import VinculoCondominio, VinculoUnidade
from app.extensions import db

class CondominioService:
    @staticmethod
    def listar(usuario_id: uuid.UUID):
        # IDs de condomínios onde o usuário tem vínculo direto (síndico, porteiro, etc.)
        subq_condo = (
            db.select(VinculoCondominio.condominio_id)
            .where(
                VinculoCondominio.usuario_id == usuario_id,
                VinculoCondominio.ativo.is_(True)
            )
        )

        # IDs de condomínios onde o usuário tem vínculo através de unidade (morador, inquilino, etc.)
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
        if cnpj:
            stmt = db.select(Condominio).where(Condominio.cnpj == cnpj)
            if db.session.scalar(stmt):
                raise ValueError("CNPJ já cadastrado para outro condomínio.")

        condominio = Condominio(nome=nome, endereco=endereco, cnpj=cnpj)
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
