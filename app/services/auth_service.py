from app.models import Bloco
from app.models import Unidade
from app.models import VinculoUnidade
from app.models import Condominio
from app.models import VinculoCondominio
import uuid
from random import randint
from datetime import datetime, timezone, timedelta
from typing_extensions import Optional
from werkzeug.security import generate_password_hash, check_password_hash
from flask_jwt_extended import create_access_token, create_refresh_token
from flask_mail import Message
from app.models.usuario import Usuario
from app.extensions import db, mail

class AuthService:
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    @staticmethod
    def registrar(nome: str, email: str, senha: str, telefone: Optional[str] = None) -> Usuario:
        stmt = db.select(Usuario).where(Usuario.email == email)

        if db.session.scalar(stmt):
            raise ValueError("Email já cadastrado.")

        novo_usuario = Usuario(
            nome=nome,
            email=email,
            senha_hash=generate_password_hash(senha),
            telefone=telefone
        )
        db.session.add(novo_usuario)
        db.session.commit()
        return novo_usuario


    @staticmethod
    def autenticar(email: str, senha: str):
        stmt = db.select(Usuario).where(Usuario.email == email)
        usuario = db.session.scalar(stmt)

        if not usuario or not check_password_hash(usuario.senha_hash, senha):
            raise ValueError("Credenciais inválidas.")

        access_token = create_access_token(identity=str(usuario.id))
        refresh_token = create_refresh_token(identity=str(usuario.id))

        return access_token, refresh_token, usuario


    @staticmethod
    def recuperacao_senha(email: str):
        stmt = db.select(Usuario).where(Usuario.email == email)
        usuario = db.session.scalar(stmt)
        if not usuario:
            raise ValueError("Usuário com este e-mail não foi encontrado.")

        codigo = f"{randint(100000, 999999)}"
        usuario.codigo_recuperacao = codigo
        usuario.codigo_expira_em = datetime.now(timezone.utc) + timedelta(minutes=20)
        db.session.commit()

        msg = Message(
            subject="Código de Recuperação de Senha - CondoSmart",
            recipients=[usuario.email],
            body=f"""Olá, {usuario.nome}!

Você solicitou a recuperação da sua senha no CondoSmart.
Seu código de verificação é:

{codigo}

Este código é válido por 20 minutos.
Se você não solicitou essa recuperação, por favor ignore este e-mail.
"""
        )
        mail.send(msg)
        return True


    @staticmethod
    def redefinir_senha(email: str, codigo: str, nova_senha: str):
        if len(nova_senha) < 8:
            raise ValueError("Somente permitido senha com 8 ou mais caracteres.")

        stmt = db.select(Usuario).where(Usuario.email == email)
        usuario = db.session.scalar(stmt)

        if not usuario:
            raise ValueError("Usuário não encontrado.")

        if not usuario.codigo_recuperacao or usuario.codigo_recuperacao != codigo.strip():
            raise ValueError("Código de recuperação inválido.")

        agora = datetime.now(timezone.utc)
        expira_em = usuario.codigo_expira_em
        if expira_em:
            if expira_em.tzinfo is None:
                expira_em = expira_em.replace(tzinfo=timezone.utc)
            if agora > expira_em:
                raise ValueError("O código de recuperação expirou. Solicite um novo código.")
        else:
            raise ValueError("Nenhuma solicitação de recuperação pendente para este usuário.")

        usuario.senha_hash = generate_password_hash(nova_senha)
        usuario.codigo_recuperacao = None
        usuario.codigo_expira_em = None
        db.session.commit()
        return True


    @staticmethod
    def obter_perfil(usuario_id: uuid.UUID) -> dict:
        usuario = db.session.get(Usuario, usuario_id)
        if not usuario:
            raise ValueError("Usuário não encontrado.")

        stmt_condo = (
            db.select(VinculoCondominio.papel, Condominio.id, Condominio.nome)
            .join(Condominio, Condominio.id == VinculoCondominio.condominio_id)
            .where(VinculoCondominio.usuario_id == usuario_id,
                VinculoCondominio.ativo.is_(True))
        )

        stmt_unidade = (
            db.select(VinculoUnidade.tipo_vinculo, Unidade.id, Unidade.numero,
                    Bloco.nome, Condominio.id, Condominio.nome)
            .join(Unidade, Unidade.id == VinculoUnidade.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .join(Condominio, Condominio.id == Bloco.condominio_id)
            .where(VinculoUnidade.usuario_id == usuario_id,
                VinculoUnidade.ativo.is_(True))
        )

        vinculos = [
            {
                "condominio_id": str(cid), 
                "condominio_nome": cnome,
                "papel": papel, 
                "tipo": "condominio"
            }
            for papel, cid, cnome in db.session.execute(stmt_condo)
        ] + [
            {
                "condominio_id": str(cid), 
                "condominio_nome": cnome,
                "papel": tipo, 
                "tipo": "unidade",
                "unidade_id": str(uid), 
                "unidade": numero, 
                "bloco": bloco
            }
            for tipo, uid, numero, bloco, cid, cnome in db.session.execute(stmt_unidade)
        ]

        return {
            "id": str(usuario.id),
            "nome": usuario.nome,
            "email": usuario.email,
            "telefone": usuario.telefone,
            "vinculos": vinculos,
        }
