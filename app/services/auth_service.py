from werkzeug.security import generate_password_hash, check_password_hash
from flask_jwt_extended import create_access_token
from app.models.usuario import Usuario
from app.extensions import db

class AuthService:
    @staticmethod
    def registrar(nome: str, email: str, senha: str, telefone: str = None) -> Usuario:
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
