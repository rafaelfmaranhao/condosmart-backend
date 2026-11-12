from app.models import Bloco
from app.models import Unidade
from app.models import VinculoUnidade
from app.models import Condominio
from app.models import VinculoCondominio
import uuid
import secrets
from datetime import datetime, timezone, timedelta
from typing_extensions import Optional
from werkzeug.security import generate_password_hash, check_password_hash
from flask_jwt_extended import create_access_token, create_refresh_token
from flask_mail import Message
from app.models.usuario import Usuario
from app.extensions import db, mail
from app.utils.data_hora import garantir_utc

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

        access_token, refresh_token = AuthService.emitir_tokens(usuario)

        return access_token, refresh_token, usuario


    @staticmethod
    def emitir_tokens(usuario: Usuario):
        claims = {"auth_version": usuario.auth_version}
        return (
            create_access_token(identity=str(usuario.id), additional_claims=claims),
            create_refresh_token(identity=str(usuario.id), additional_claims=claims),
        )

    @staticmethod
    def recuperacao_senha(email: str):
        # Lock serializes sending and verification across application workers.
        stmt = db.select(Usuario).where(Usuario.email == email.strip()).with_for_update()
        usuario = db.session.scalar(stmt)
        if not usuario:
            return

        agora = datetime.now(timezone.utc)
        janela = garantir_utc(usuario.recuperacao_janela_em)
        if janela is None or agora >= janela + timedelta(hours=1):
            usuario.recuperacao_janela_em = agora
            usuario.recuperacao_envios = 0
        ultimo_envio = garantir_utc(usuario.recuperacao_enviado_em)
        if (usuario.recuperacao_envios >= 5 or
                (ultimo_envio and agora < ultimo_envio + timedelta(seconds=60))):
            db.session.rollback()
            return

        codigo = f"{secrets.randbelow(1_000_000):06d}"
        usuario.codigo_recuperacao = generate_password_hash(codigo)
        usuario.codigo_expira_em = agora + timedelta(minutes=20)
        usuario.recuperacao_tentativas = 0
        usuario.recuperacao_envios += 1
        usuario.recuperacao_enviado_em = agora
        db.session.commit()

        msg = Message(
            subject="Código de Recuperação de Senha - CondoSmart",
            recipients=[usuario.email],
            body=f"Olá, {usuario.nome}!\n\nSeu código de recuperação é: {codigo}\n"
                 "Este código é válido por 20 minutos. "
                 "Se você não solicitou a recuperação, ignore este e-mail.",
        )
        mail.send(msg)

    @staticmethod
    def redefinir_senha(email: str, codigo: str, nova_senha: str):
        if len(nova_senha) < 8:
            raise ValueError("Somente permitido senha com 8 ou mais caracteres.")

        stmt = db.select(Usuario).where(Usuario.email == email.strip()).with_for_update()
        usuario = db.session.scalar(stmt)
        erro = "Código de recuperação inválido ou expirado. Solicite um novo código."
        agora = datetime.now(timezone.utc)
        if (not usuario or not usuario.codigo_recuperacao or
                not usuario.codigo_expira_em or
                agora >= garantir_utc(usuario.codigo_expira_em) or
                usuario.recuperacao_tentativas >= 5):
            db.session.rollback()
            raise ValueError(erro)

        if not check_password_hash(usuario.codigo_recuperacao, codigo.strip()):
            usuario.recuperacao_tentativas += 1
            if usuario.recuperacao_tentativas >= 5:
                usuario.codigo_recuperacao = None
                usuario.codigo_expira_em = None
            db.session.commit()
            raise ValueError(erro)

        usuario.senha_hash = generate_password_hash(nova_senha)
        usuario.codigo_recuperacao = None
        usuario.codigo_expira_em = None
        usuario.recuperacao_tentativas = 0
        usuario.auth_version += 1
        db.session.commit()
        return True


    @staticmethod
    def obter_perfil(usuario_id: uuid.UUID) -> dict:
        usuario = db.session.get(Usuario, usuario_id)
        if not usuario:
            raise ValueError("Usuário não encontrado.")

        stmt_condo = (
            db.select(VinculoCondominio.id, VinculoCondominio.papel, Condominio.id, Condominio.nome)
            .join(Condominio, Condominio.id == VinculoCondominio.condominio_id)
            .where(VinculoCondominio.usuario_id == usuario_id,
                VinculoCondominio.ativo.is_(True))
        )

        stmt_unidade = (
            db.select(VinculoUnidade.id, VinculoUnidade.tipo_vinculo, Unidade.id, Unidade.numero,
                    Bloco.nome, Condominio.id, Condominio.nome)
            .join(Unidade, Unidade.id == VinculoUnidade.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .join(Condominio, Condominio.id == Bloco.condominio_id)
            .where(VinculoUnidade.usuario_id == usuario_id,
                VinculoUnidade.ativo.is_(True))
        )

        vinculos = [
            {
                "vinculo_id": str(vid),
                "condominio_id": str(cid), 
                "condominio_nome": cnome,
                "papel": papel, 
                "tipo": "condominio"
            }
            for vid, papel, cid, cnome in db.session.execute(stmt_condo)
        ] + [
            {
                "vinculo_id": str(vid),
                "condominio_id": str(cid), 
                "condominio_nome": cnome,
                "papel": tipo, 
                "tipo": "unidade",
                "unidade_id": str(uid), 
                "unidade": numero, 
                "bloco": bloco
            }
            for vid, tipo, uid, numero, bloco, cid, cnome in db.session.execute(stmt_unidade)
        ]

        return {
            "id": str(usuario.id),
            "nome": usuario.nome,
            "email": usuario.email,
            "telefone": usuario.telefone,
            "vinculos": vinculos,
        }
