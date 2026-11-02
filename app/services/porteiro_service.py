import uuid
import secrets
from werkzeug.security import generate_password_hash
from app.extensions import db
from app.models.usuario import Usuario
from app.models.vinculo import VinculoCondominio
from app.services.permissao_service import PermissaoService

class PorteiroService:

    @staticmethod
    def cadastrar_porteiro(usuario_logado_id: uuid.UUID, condominio_id: uuid.UUID, email: str, nome: str):
        PermissaoService.validar_sindico(usuario_logado_id, condominio_id)
        email_clean = email.strip().lower()
        nome_clean = nome.strip()

        stmt_usuario = db.select(Usuario).where(Usuario.email == email_clean)
        porteiro = db.session.scalar(stmt_usuario)

        if not porteiro:
            senha_temp = secrets.token_urlsafe(24)
            porteiro = Usuario(
                nome = nome_clean,
                email = email_clean,
                senha_hash = generate_password_hash(senha_temp)
            )
            db.session.add(porteiro)
            db.session.flush()

        stmt_vinculo = db.select(VinculoCondominio).where(
            VinculoCondominio.usuario_id == porteiro.id,
            VinculoCondominio.condominio_id == condominio_id,
            VinculoCondominio.papel == 'porteiro',
            VinculoCondominio.ativo.is_(True)
        )
        if db.session.scalar(stmt_vinculo):
            raise ValueError('Este usuário já está cadastrado como porteiro neste condomínio.')

        vinculo = VinculoCondominio(
            usuario_id = porteiro.id,
            condominio_id = condominio_id,
            papel='porteiro'
        )
        db.session.add(vinculo)
        db.session.commit()
        return vinculo
    @staticmethod
    def listar_porteiros(usuario_lodado_id: uuid.UUID, condominio_id: uuid.UUID):
        PermissaoService.validar_sindico(usuario_lodado_id, condominio_id)

        stmt = (
            db.select(VinculoCondominio)
            .where(
                VinculoCondominio.condominio_id == condominio_id,
                VinculoCondominio.papel == 'porteiro',
                VinculoCondominio.ativo.is_(True)
            )
        )
        vinculos = db.session.scalars(stmt).all()

        return[
            {
                'vinculo_id': str(v.id),
                'usuario_id': str(v.usuario_id),
                'nome': v.usuario.nome,
                'email': v.usuario.email,
                'data_inicio': v.data_inicio.isoformat() if v.data_inicio else None

            }
            for v in vinculos
        ]
    @staticmethod
    def desativar_porteiro(usuario_logado_id: uuid.UUID, condominio_id: uuid.UUID, vinculo_id: uuid.UUID):
        PermissaoService.validar_sindico(usuario_logado_id, condominio_id)

        vinculo = db.session.get(VinculoCondominio, vinculo_id)
        if not vinculo or vinculo.condominio_id != condominio_id:
            raise ValueError("Vínculo de porteiro não encontrado.")

        vinculo.ativo = False
        db.session.commit()