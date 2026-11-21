import unittest
from datetime import timedelta

from flask_jwt_extended import create_access_token

from app import create_app
from app.extensions import db
from app.models import Bloco, Condominio, Unidade, Usuario, VinculoUnidade
from app.utils.data_hora import hoje_local
from config import config_by_name


class ConfigTeste:
    TESTING = True
    SECRET_KEY = "teste"
    JWT_SECRET_KEY = "chave-de-teste-com-pelo-menos-32-caracteres"
    SQLALCHEMY_DATABASE_URI = "sqlite://"


class CobrancasParticularesTest(unittest.TestCase):
    rota = "/cobrancas-particulares"

    def setUp(self):
        config_by_name["particulares_teste"] = ConfigTeste
        app = create_app("particulares_teste")
        self.ctx = app.app_context()
        self.ctx.push()
        db.create_all()
        self.client = app.test_client()
        bloco = Bloco(nome="A", condominio=Condominio(nome="Teste", endereco="Rua"))
        unidade = Unidade(numero="101", bloco=bloco)
        outra = Unidade(numero="102", bloco=bloco)

        def vincular(nome, papel, imovel):
            pessoa = Usuario(nome=nome, email=f"{nome}@example.com", senha_hash="teste")
            vinculo = VinculoUnidade(usuario=pessoa, unidade=imovel, tipo_vinculo=papel)
            db.session.add(vinculo)
            return vinculo

        self.emissor = vincular("Emissor", "proprietario", unidade)
        self.morador = vincular("Morador", "morador", unidade)
        self.terceiro = vincular("Terceiro", "morador", outra)
        db.session.commit()
        opcoes = self.client.get(
            f"{self.rota}/responsaveis/{self.emissor.id}", headers=self.auth(self.emissor)
        ).get_json()
        self.assertEqual(opcoes["moradores"], [{"id": str(self.morador.id), "nome": "Morador"}])
        self.dados = {
            "vinculo_proprietario_id": str(self.emissor.id),
            "vinculo_responsavel_id": str(self.morador.id),
            "lancamento_id": opcoes["lancamento_id"],
            "descricao": "Aluguel", "valor": "1500.05",
            "data_vencimento": (hoje_local() - timedelta(days=1)).isoformat(),
        }

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()
        config_by_name.pop("particulares_teste")

    def auth(self, vinculo):
        token = create_access_token(identity=str(vinculo.usuario_id), additional_claims={"auth_version": 0})
        return {"Authorization": f"Bearer {token}"}

    def criar(self, **alteracoes):
        return self.client.post(self.rota, headers=self.auth(self.emissor), json=self.dados | alteracoes)

    def test_proprietario_que_tambem_e_morador_da_unidade(self):
        self.morador.ativo = False
        residente = VinculoUnidade(
            usuario=self.emissor.usuario, unidade=self.emissor.unidade, tipo_vinculo="morador"
        )
        db.session.add(residente)
        db.session.commit()

        headers = self.auth(self.emissor)
        opcoes = self.client.get(
            f"{self.rota}/responsaveis/{self.emissor.id}", headers=headers
        ).get_json()
        self.assertEqual(opcoes["moradores"], [{"id": str(residente.id), "nome": "Emissor"}])
        self.assertEqual(self.criar(vinculo_responsavel_id=str(self.emissor.id)).status_code, 400)
        self.assertEqual(self.criar(vinculo_responsavel_id=str(self.morador.id)).status_code, 400)
        resposta = self.criar(
            lancamento_id=opcoes["lancamento_id"], vinculo_responsavel_id=str(residente.id)
        )
        self.assertEqual(resposta.status_code, 201)

        for vinculo, emitida in ((self.emissor, True), (residente, False)):
            with self.subTest(papel=vinculo.tipo_vinculo):
                itens = self.client.get(f"{self.rota}?vinculo_id={vinculo.id}", headers=headers).get_json()
                self.assertEqual([(i["id"], i["emitida"]) for i in itens], [(opcoes["lancamento_id"], emitida)])

    def test_historico_e_baixa_exclusivos_das_partes(self):
        self.assertEqual(self.criar().status_code, 201)
        self.assertEqual(self.criar().status_code, 409)
        self.assertEqual(self.client.get(self.rota, headers=self.auth(self.terceiro)).get_json(), [])
        self.morador.ativo = self.emissor.ativo = False
        db.session.commit()
        self.assertEqual(self.criar().status_code, 403)
        url = f"{self.rota}/{self.dados['lancamento_id']}/baixa"
        baixa = {"forma_pagamento": "pix", "data_pagamento": hoje_local().isoformat()}
        for parte in (self.morador, self.terceiro):
            self.assertEqual(self.client.post(url, json=baixa, headers=self.auth(parte)).status_code, 404)
        self.assertEqual(self.client.post(url, json=baixa, headers=self.auth(self.emissor)).status_code, 204)
        self.assertEqual(self.client.post(url, json=baixa, headers=self.auth(self.emissor)).status_code, 409)
        itens = self.client.get(self.rota, headers=self.auth(self.morador)).get_json()
        self.assertEqual([(i["status"], i["valor"]) for i in itens], [("paga", "1500.05")])

    def test_validacoes_e_cancelamento(self):
        self.assertEqual(self.criar(vinculo_responsavel_id=str(self.terceiro.id)).status_code, 400)
        for valor in ("0", "-1", "1.234", "NaN"):
            self.assertEqual(self.criar(valor=valor).status_code, 400)
        self.assertEqual(self.criar().status_code, 201)
        url = f"{self.rota}/{self.dados['lancamento_id']}/cancelamento"
        self.assertEqual(self.client.post(url, json={}, headers=self.auth(self.emissor)).status_code, 400)
        self.assertEqual(self.client.post(url, json={"motivo": "Duplicada"}, headers=self.auth(self.emissor)).status_code, 204)
        item = self.client.get(self.rota, headers=self.auth(self.emissor)).get_json()[0]
        self.assertEqual((item["status"], item["motivo_cancelamento"]), ("cancelada", "Duplicada"))
