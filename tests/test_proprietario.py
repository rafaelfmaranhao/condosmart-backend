import unittest
from datetime import date, timedelta
from unittest.mock import patch
from flask_jwt_extended import create_access_token
from app import create_app
from app.extensions import db
from app.models import (
    Usuario,
    Condominio,
    Bloco,
    Unidade,
    VinculoUnidade,
    VinculoCondominio,
    CategoriaFinanceira,
    Cobranca,
)
from app.services.financeiro_service import FinanceiroService
from config import config_by_name


class ConfigTeste:
    TESTING = True
    SECRET_KEY = "test"
    JWT_SECRET_KEY = "test-key-with-at-least-thirty-two-characters"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False


class ProprietarioTest(unittest.TestCase):
    def setUp(self):
        config_by_name["test_proprietario"] = ConfigTeste
        self.app = create_app("test_proprietario")
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.usuario = Usuario(nome="Proprietario", email="owner@example.com", senha_hash="hash")
        self.outro = Usuario(nome="Outro", email="other@example.com", senha_hash="hash")
        self.condominio = Condominio(nome="A", endereco="Rua A")
        self.condominio2 = Condominio(nome="B", endereco="Rua B")
        self.categoria = CategoriaFinanceira(nome="Taxa", tipo="receita")
        db.session.add_all(
            [self.usuario, self.outro, self.condominio, self.condominio2, self.categoria]
        )
        db.session.flush()
        bloco = Bloco(nome="A", condominio_id=self.condominio.id)
        self.u1 = Unidade(numero="101", bloco=bloco)
        self.u2 = Unidade(numero="102", bloco=bloco)
        self.u3 = Unidade(numero="103", bloco=bloco)
        self.u4 = Unidade(numero="104", bloco=bloco)
        self.u5 = Unidade(
            numero="201", bloco=Bloco(nome="B", condominio_id=self.condominio2.id)
        )
        db.session.add_all([self.u1, self.u2, self.u3, self.u4, self.u5])
        db.session.flush()
        self.vinculos = [
            VinculoUnidade(
                usuario_id=self.usuario.id,
                unidade_id=u.id,
                tipo_vinculo="proprietario",
            )
            for u in (self.u1, self.u2, self.u5)
        ]
        db.session.add_all(
            self.vinculos
            + [
                VinculoUnidade(
                    usuario_id=self.usuario.id,
                    unidade_id=self.u3.id,
                    tipo_vinculo="proprietario",
                    ativo=False,
                ),
                VinculoUnidade(
                    usuario_id=self.outro.id,
                    unidade_id=self.u3.id,
                    tipo_vinculo="proprietario",
                ),
                VinculoUnidade(
                    usuario_id=self.usuario.id,
                    unidade_id=self.u4.id,
                    tipo_vinculo="morador",
                ),
            ]
        )
        db.session.commit()
        self.client = self.app.test_client()
        self.headers = {
            "Authorization": "Bearer "
            + create_access_token(
                identity=str(self.usuario.id), additional_claims={"auth_version": 0}
            )
        }
        self.url = f"/proprietario/{self.condominio.id}/painel"
        self.hoje = date(2026, 11, 12)
        self.patch = patch(
            "app.services.proprietario_service.hoje_local", return_value=self.hoje
        )
        self.patch.start()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.patch.stop()
        self.ctx.pop()
        config_by_name.pop("test_proprietario", None)

    def cobrar(self, unidade, valor=100, dias=-1, status="pendente"):
        cobranca = Cobranca(
            unidade_id=unidade.id,
            categoria_id=self.categoria.id,
            valor=valor,
            data_vencimento=self.hoje + timedelta(days=dias),
            status=status,
        )
        db.session.add(cobranca)
        db.session.commit()
        return cobranca

    def test_painel_isola_propriedades_ativas_e_condominio(self):
        for unidade in (self.u1, self.u2, self.u3, self.u4, self.u5):
            self.cobrar(unidade)
        resposta = self.client.get(self.url, headers=self.headers)
        self.assertEqual(resposta.status_code, 200)
        dados = resposta.get_json()
        self.assertEqual(
            {u["id"] for u in dados["unidades"]}, {str(self.u1.id), str(self.u2.id)}
        )
        self.assertEqual(
            {c["unidade_id"] for c in dados["itens"]}, {str(self.u1.id), str(self.u2.id)}
        )
        self.assertEqual(dados["resumo"]["atrasado"]["valor"], 200)
        self.assertNotIn("morador", dados["itens"][0])

    def test_filtro_unidade_nao_contorna_autorizacao(self):
        for unidade in (self.u3, self.u4, self.u5):
            self.assertEqual(
                self.client.get(
                    self.url,
                    query_string={"unidade_id": str(unidade.id)},
                    headers=self.headers,
                ).status_code,
                403,
            )
        self.cobrar(self.u1, 100)
        self.cobrar(self.u2, 200)
        dados = self.client.get(
            self.url,
            query_string={"unidade_id": str(self.u2.id)},
            headers=self.headers,
        ).get_json()
        self.assertEqual(dados["resumo"]["atrasado"]["valor"], 200)
        self.assertEqual(dados["total"], 1)

    def test_status_e_totais_sem_escrever_durante_consulta(self):
        atraso = self.cobrar(self.u1, 100, -2)
        self.cobrar(self.u1, 200, 2)
        self.cobrar(self.u1, 300, -2, "pago")
        self.cobrar(self.u1, 400, -2, "cancelado")
        dados = self.client.get(self.url, headers=self.headers).get_json()
        for status, valor in (
            ("atrasado", 100),
            ("pendente", 200),
            ("pago", 300),
            ("cancelado", 400),
        ):
            self.assertEqual(dados["resumo"][status]["valor"], valor)
        self.assertEqual(dados["unidades"][0]["em_aberto"], 300)
        self.assertEqual(len(dados["proximas"]), 2)
        db.session.refresh(atraso)
        self.assertEqual(atraso.status, "pendente")

    def test_paginacao_status_e_periodo(self):
        for _ in range(23):
            self.cobrar(self.u1, 10, 0, "pago")
        self.cobrar(self.u1, 50, -100, "pago")
        filtros = {"mes": 11, "ano": 2026, "status": "pago", "pagina": 2}
        dados = self.client.get(
            self.url, query_string=filtros, headers=self.headers
        ).get_json()
        self.assertEqual(dados["total"], 23)
        self.assertEqual(len(dados["itens"]), 3)
        self.assertEqual(dados["paginas"], 2)
        self.assertEqual(dados["resumo"]["pago"]["valor"], 230)

    def test_autenticacao_filtros_e_vinculo_removido(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)
        for filtro in (
            {"mes": 13},
            {"mes": "abc"},
            {"ano": 0},
            {"pagina": 0},
            {"unidade_id": "invalido"},
            {"status": "invalido"},
        ):
            self.assertEqual(
                self.client.get(
                    self.url, query_string=filtro, headers=self.headers
                ).status_code,
                400,
            )
        for v in self.vinculos:
            v.ativo = False
        db.session.commit()
        self.assertEqual(
            self.client.get(self.url, headers=self.headers).status_code, 403
        )

    def test_listagem_financeira_antiga_nao_expoe_outras_unidades(self):
        self.cobrar(self.u1)
        self.cobrar(self.u2)
        self.cobrar(self.u3)
        dados = FinanceiroService.listar_cobrancas(
            self.condominio.id, usuario_id=self.usuario.id
        )
        self.assertEqual({c.unidade_id for c in dados}, {self.u1.id, self.u2.id})
        with self.assertRaises(PermissionError):
            FinanceiroService.obter_relatorio_inadimplencia(
                self.condominio.id, usuario_id=self.usuario.id
            )

    def test_vinculos_duplicados_nao_duplicam_cobrancas(self):
        db.session.add(
            VinculoUnidade(
                usuario_id=self.usuario.id,
                unidade_id=self.u1.id,
                tipo_vinculo="proprietario",
            )
        )
        db.session.commit()
        self.cobrar(self.u1)
        dados = self.client.get(self.url, headers=self.headers).get_json()
        self.assertEqual(dados["total"], 1)
        self.assertEqual(len(dados["unidades"]), 2)


if __name__ == "__main__":
    unittest.main()
