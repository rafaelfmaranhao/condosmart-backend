import uuid
from app.models.condominio import Condominio, Bloco, Unidade
from app.models.vinculo import VinculoCondominio, VinculoUnidade
from app.models.usuario import Usuario
from app.extensions import db


class UnidadeService:

    @staticmethod
    def _validar_sindico(usuario_id: uuid.UUID, condominio_id: uuid.UUID):
        """Garante que o usuário é síndico ativo do condomínio."""
        stmt = db.select(VinculoCondominio).where(
            VinculoCondominio.usuario_id == usuario_id,
            VinculoCondominio.condominio_id == condominio_id,
            VinculoCondominio.papel == "sindico",
            VinculoCondominio.ativo.is_(True),
        )
        vinculo = db.session.scalar(stmt)
        if not vinculo:
            raise PermissionError("Apenas o síndico pode gerenciar este condomínio.")


    @staticmethod
    def listar_blocos(condominio_id: uuid.UUID):
        """Retorna todos os blocos do condomínio com suas unidades."""
        stmt = (
            db.select(Bloco)
            .where(Bloco.condominio_id == condominio_id)
            .order_by(Bloco.nome)
        )
        return db.session.scalars(stmt).all()

    @staticmethod
    def criar_bloco(usuario_id: uuid.UUID, condominio_id: uuid.UUID, nome: str) -> Bloco:
        UnidadeService._validar_sindico(usuario_id, condominio_id)

        # Verifica duplicata
        stmt = db.select(Bloco).where(
            Bloco.condominio_id == condominio_id,
            Bloco.nome == nome,
        )
        if db.session.scalar(stmt):
            raise ValueError(f"Já existe um bloco '{nome}' neste condomínio.")

        bloco = Bloco(nome=nome, condominio_id=condominio_id)
        db.session.add(bloco)
        db.session.commit()
        return bloco


    @staticmethod
    def criar_unidade(usuario_id: uuid.UUID, condominio_id: uuid.UUID,
                      bloco_id: uuid.UUID, numero: str) -> Unidade:
        UnidadeService._validar_sindico(usuario_id, condominio_id)

        # Verifica se o bloco pertence ao condomínio
        bloco = db.session.get(Bloco, bloco_id)
        if not bloco or bloco.condominio_id != condominio_id:
            raise ValueError("Bloco não encontrado neste condomínio.")

        # Verifica duplicata de número no mesmo bloco
        stmt = db.select(Unidade).where(
            Unidade.bloco_id == bloco_id,
            Unidade.numero == numero,
        )
        if db.session.scalar(stmt):
            raise ValueError(f"Já existe a unidade '{numero}' no bloco '{bloco.nome}'.")

        unidade = Unidade(numero=numero, bloco_id=bloco_id)
        db.session.add(unidade)
        db.session.commit()
        return unidade


    @staticmethod
    def vincular_morador(usuario_id: uuid.UUID, condominio_id: uuid.UUID,
                         unidade_id: uuid.UUID, email: str,
                         tipo_vinculo: str, nome: str = None) -> VinculoUnidade:
        UnidadeService._validar_sindico(usuario_id, condominio_id)

        # Verifica se a unidade pertence ao condomínio
        stmt = (
            db.select(Unidade)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                Unidade.id == unidade_id,
                Bloco.condominio_id == condominio_id,
            )
        )
        unidade = db.session.scalar(stmt)
        if not unidade:
            raise ValueError("Unidade não encontrada neste condomínio.")

        # Busca ou cria o usuário pelo e-mail
        stmt_usuario = db.select(Usuario).where(Usuario.email == email)
        morador = db.session.scalar(stmt_usuario)

        if not morador:
            if not nome:
                raise ValueError("Usuário não cadastrado. Informe o nome para criar o convite.")
            from werkzeug.security import generate_password_hash
            morador = Usuario(
                nome=nome,
                email=email,
                senha_hash=generate_password_hash("convite_temp"),
            )
            db.session.add(morador)
            db.session.flush()

        # Verifica se já existe vínculo ativo nesta unidade
        stmt_vinculo = db.select(VinculoUnidade).where(
            VinculoUnidade.usuario_id == morador.id,
            VinculoUnidade.unidade_id == unidade_id,
            VinculoUnidade.ativo.is_(True),
        )
        if db.session.scalar(stmt_vinculo):
            raise ValueError("Este morador já está vinculado a esta unidade.")

        vinculo = VinculoUnidade(
            usuario_id=morador.id,
            unidade_id=unidade_id,
            tipo_vinculo=tipo_vinculo,
        )
        db.session.add(vinculo)
        db.session.commit()
        return vinculo

    @staticmethod
    def remover_vinculo(usuario_id: uuid.UUID, condominio_id: uuid.UUID,
                        vinculo_id: uuid.UUID):
        UnidadeService._validar_sindico(usuario_id, condominio_id)

        vinculo = db.session.get(VinculoUnidade, vinculo_id)
        if not vinculo:
            raise ValueError("Vínculo não encontrado.")

        # Verifica se o vínculo pertence a uma unidade do condomínio
        stmt = (
            db.select(Unidade)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                Unidade.id == vinculo.unidade_id,
                Bloco.condominio_id == condominio_id,
            )
        )
        if not db.session.scalar(stmt):
            raise ValueError("Vínculo não pertence a este condomínio.")

        vinculo.ativo = False
        db.session.commit()


    @staticmethod
    def obter_estrutura(condominio_id: uuid.UUID):
        """Retorna blocos → unidades → moradores ativos do condomínio."""
        stmt = (
            db.select(Bloco)
            .where(Bloco.condominio_id == condominio_id)
            .order_by(Bloco.nome)
        )
        blocos = db.session.scalars(stmt).all()

        resultado = []
        for bloco in blocos:
            unidades_json = []
            for unidade in sorted(bloco.unidades, key=lambda u: u.numero):
                # Moradores ativos da unidade
                stmt_moradores = (
                    db.select(VinculoUnidade)
                    .where(
                        VinculoUnidade.unidade_id == unidade.id,
                        VinculoUnidade.ativo.is_(True),
                    )
                )
                vinculos = db.session.scalars(stmt_moradores).all()

                moradores_json = [{
                    "vinculo_id": str(v.id),
                    "usuario_id": str(v.usuario_id),
                    "nome": v.usuario.nome,
                    "email": v.usuario.email,
                    "telefone": v.usuario.telefone,
                    "tipo_vinculo": v.tipo_vinculo,
                } for v in vinculos]

                unidades_json.append({
                    "id": str(unidade.id),
                    "numero": unidade.numero,
                    "moradores": moradores_json,
                    "ocupada": len(moradores_json) > 0,
                })

            resultado.append({
                "id": str(bloco.id),
                "nome": bloco.nome,
                "unidades": unidades_json,
                "total_unidades": len(unidades_json),
            })

        return resultado
