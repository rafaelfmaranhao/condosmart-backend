import unittest
from app import create_app
from app.extensions import db
from app.models import Usuario, Condominio, Bloco, Unidade, VinculoCondominio, VinculoUnidade
from app.services.auth_service import AuthService
from config import config_by_name


class ConfigTeste:
    TESTING = True
    SECRET_KEY = "test"
    JWT_SECRET_KEY = "test-only-secret-with-at-least-32-characters"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False


class PerfilContextoTest(unittest.TestCase):
    def setUp(self):
        config_by_name["test_contexto"] = ConfigTeste
        self.app = create_app("test_contexto")
        self.contexto = self.app.app_context()
        self.contexto.push()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.contexto.pop()
        config_by_name.pop("test_contexto", None)

    def test_perfil_identifica_cada_vinculo_e_exclui_inativos_e_outros_usuarios(self):
        usuario = Usuario(nome="Teste", email="test@example.com", senha_hash="hash")
        outro = Usuario(nome="Outro", email="other@example.com", senha_hash="hash")
        condo = Condominio(nome="Condo", endereco="Rua")
        db.session.add_all([usuario, outro, condo])
        db.session.flush()
        bloco = Bloco(nome="A", condominio_id=condo.id)
        unidade1 = Unidade(numero="101", bloco=bloco)
        unidade2 = Unidade(numero="302", bloco=bloco)
        db.session.add_all([unidade1, unidade2])
        db.session.flush()
        ativos = [VinculoCondominio(usuario_id=usuario.id, condominio_id=condo.id, papel="sindico"),
                  VinculoUnidade(usuario_id=usuario.id, unidade_id=unidade1.id, tipo_vinculo="proprietario"),
                  VinculoUnidade(usuario_id=usuario.id, unidade_id=unidade2.id, tipo_vinculo="proprietario"),
                  VinculoUnidade(usuario_id=usuario.id, unidade_id=unidade1.id, tipo_vinculo="morador")]
        db.session.add_all(ativos + [VinculoUnidade(usuario_id=usuario.id, unidade_id=unidade2.id, tipo_vinculo="morador", ativo=False),
            VinculoUnidade(usuario_id=outro.id, unidade_id=unidade2.id, tipo_vinculo="morador")])
        db.session.commit()
        vinculos = AuthService.obter_perfil(usuario.id)["vinculos"]
        self.assertEqual({v["vinculo_id"] for v in vinculos}, {str(v.id) for v in ativos})
        self.assertEqual(len(vinculos), 4)
        proprietarios = [v for v in vinculos if v["papel"] == "proprietario"]
        self.assertEqual({v["unidade_id"] for v in proprietarios}, {str(unidade1.id), str(unidade2.id)})
        self.assertTrue(all(v["bloco"] == "A" for v in proprietarios))


if __name__ == "__main__":
    unittest.main()
