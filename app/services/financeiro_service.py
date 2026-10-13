import uuid
from datetime import date
from decimal import Decimal
from typing import Optional, List
from sqlalchemy import extract, func
from app.models.financeiro import CategoriaFinanceira, Despesa, Cobranca, Receita
from app.models.condominio import Condominio, Bloco, Unidade
from app.models.vinculo import VinculoUnidade
from app.models.usuario import Usuario
from app.extensions import db


CATEGORIAS_PADRAO = [
    {"nome": "Taxa Condominial", "tipo": "receita"},
    {"nome": "Fundo de Reserva", "tipo": "receita"},
    {"nome": "Uso de Espaço Comum", "tipo": "receita"},
    {"nome": "Multas e Juros", "tipo": "receita"},
    {"nome": "Aporte de Caixa", "tipo": "receita"},

    {"nome": "Energia Elétrica", "tipo": "despesa"},
    {"nome": "Água e Esgoto", "tipo": "despesa"},
    {"nome": "Manutenção dos Elevadores", "tipo": "despesa"},
    {"nome": "Segurança e Portaria", "tipo": "despesa"},
    {"nome": "Serviços de Limpeza", "tipo": "despesa"},
    {"nome": "Honorários e Administração", "tipo": "despesa"},
    {"nome": "Manutenção Geral e Reparos", "tipo": "despesa"},
]


class FinanceiroService:

    @staticmethod
    def inicializar_categorias_se_vazio():
        """Garante que existam categorias financeiras padrão no banco."""
        stmt = db.select(func.count(CategoriaFinanceira.id))
        qtd = db.session.scalar(stmt) or 0
        if qtd == 0:
            for item in CATEGORIAS_PADRAO:
                cat = CategoriaFinanceira(nome=item["nome"], tipo=item["tipo"])
                db.session.add(cat)
            db.session.commit()

    @staticmethod
    def listar_categorias(tipo: Optional[str] = None) -> List[CategoriaFinanceira]:
        FinanceiroService.inicializar_categorias_se_vazio()
        stmt = db.select(CategoriaFinanceira)
        if tipo:
            stmt = stmt.where(CategoriaFinanceira.tipo == tipo)
        stmt = stmt.order_by(CategoriaFinanceira.nome.asc())
        return list(db.session.scalars(stmt).all())

    @staticmethod
    def criar_categoria(nome: str, tipo: str) -> CategoriaFinanceira:
        tipo_limpo = tipo.lower().strip()
        if tipo_limpo not in ["receita", "despesa"]:
            raise ValueError("O tipo deve ser 'receita' ou 'despesa'.")

        stmt = db.select(CategoriaFinanceira).where(
            func.lower(CategoriaFinanceira.nome) == nome.lower().strip(),
            CategoriaFinanceira.tipo == tipo_limpo
        )
        if db.session.scalar(stmt):
            raise ValueError("Já existe uma categoria com este nome e tipo.")

        categoria = CategoriaFinanceira(nome=nome.strip(), tipo=tipo_limpo)
        db.session.add(categoria)
        db.session.commit()
        return categoria

    @staticmethod
    def obter_resumo(condominio_id: uuid.UUID, mes: Optional[int] = None, ano: Optional[int] = None):
        """Calcula o resumo financeiro (receitas, despesas, saldo e inadimplência)."""
        hoje = date.today()
        mes_atual = mes if mes is not None else hoje.month
        ano_atual = ano if ano is not None else hoje.year

        # 1. Total de Receitas Pagas no Mês (Cobranças com status='pago' + Aportes/Receitas de Caixa)
        stmt_cobrancas = (
            db.select(func.coalesce(func.sum(Cobranca.valor), 0))
            .join(Unidade, Unidade.id == Cobranca.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                Bloco.condominio_id == condominio_id,
                Cobranca.status == "pago",
                extract("month", Cobranca.data_vencimento) == mes_atual,
                extract("year", Cobranca.data_vencimento) == ano_atual
            )
        )
        total_cobrancas_pagas = Decimal(str(db.session.scalar(stmt_cobrancas) or 0))

        stmt_receitas_caixa = (
            db.select(func.coalesce(func.sum(Receita.valor), 0))
            .where(
                Receita.condominio_id == condominio_id,
                extract("month", Receita.data_recebimento) == mes_atual,
                extract("year", Receita.data_recebimento) == ano_atual
            )
        )
        total_receitas_caixa = Decimal(str(db.session.scalar(stmt_receitas_caixa) or 0))

        total_receitas_pagas = total_cobrancas_pagas + total_receitas_caixa

        # 2. Total de Despesas Pagas no Mês
        stmt_despesas_pagas = (
            db.select(func.coalesce(func.sum(Despesa.valor), 0))
            .where(
                Despesa.condominio_id == condominio_id,
                Despesa.data_pagamento.isnot(None),
                extract("month", Despesa.data_vencimento) == mes_atual,
                extract("year", Despesa.data_vencimento) == ano_atual
            )
        )
        total_despesas_pagas = Decimal(str(db.session.scalar(stmt_despesas_pagas) or 0))

        # 3. Total de Despesas Pendentes (A Pagar) no Mês
        stmt_despesas_pendentes = (
            db.select(func.coalesce(func.sum(Despesa.valor), 0))
            .where(
                Despesa.condominio_id == condominio_id,
                Despesa.data_pagamento.is_(None),
                extract("month", Despesa.data_vencimento) == mes_atual,
                extract("year", Despesa.data_vencimento) == ano_atual
            )
        )
        total_despesas_pendentes = Decimal(str(db.session.scalar(stmt_despesas_pendentes) or 0))

        # 4. Total de Despesas do Mês
        total_despesas_mes = total_despesas_pagas + total_despesas_pendentes

        # 5. Saldo do Mês (Entradas pagas - Saídas pagas)
        saldo_mes = total_receitas_pagas - total_despesas_pagas

        # 6. Inadimplência do Condomínio no Mês
        stmt_cobrancas_total = (
            db.select(func.count(Cobranca.id))
            .join(Unidade, Unidade.id == Cobranca.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                Bloco.condominio_id == condominio_id,
                extract("month", Cobranca.data_vencimento) == mes_atual,
                extract("year", Cobranca.data_vencimento) == ano_atual
            )
        )
        total_cobrancas = db.session.scalar(stmt_cobrancas_total) or 0

        stmt_cobrancas_atrasadas = (
            db.select(
                func.count(Cobranca.id),
                func.coalesce(func.sum(Cobranca.valor), 0)
            )
            .join(Unidade, Unidade.id == Cobranca.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                Bloco.condominio_id == condominio_id,
                Cobranca.status.in_(["atrasado", "pendente"]),
                Cobranca.data_vencimento < hoje,
                extract("month", Cobranca.data_vencimento) == mes_atual,
                extract("year", Cobranca.data_vencimento) == ano_atual
            )
        )
        qtd_atrasadas, valor_atrasado = db.session.execute(stmt_cobrancas_atrasadas).one()
        qtd_atrasadas = qtd_atrasadas or 0
        valor_atrasado = Decimal(str(valor_atrasado or 0))

        taxa_inadimplencia = round((qtd_atrasadas / total_cobrancas * 100), 1) if total_cobrancas > 0 else 0.0

        return {
            "mes": mes_atual,
            "ano": ano_atual,
            "saldo_mes": float(saldo_mes),
            "receitas_pagas": float(total_receitas_pagas),
            "despesas_pagas": float(total_despesas_pagas),
            "despesas_pendentes": float(total_despesas_pendentes),
            "despesas_total": float(total_despesas_mes),
            "inadimplencia": {
                "taxa_percentual": float(taxa_inadimplencia),
                "unidades_atrasadas": qtd_atrasadas,
                "total_cobrancas": total_cobrancas,
                "valor_total_atrasado": float(valor_atrasado)
            }
        }

    @staticmethod
    def listar_despesas(
        condominio_id: uuid.UUID,
        mes: Optional[int] = None,
        ano: Optional[int] = None,
        status: Optional[str] = None
    ):
        stmt = (
            db.select(Despesa)
            .where(Despesa.condominio_id == condominio_id)
        )

        if mes is not None:
            stmt = stmt.where(extract("month", Despesa.data_vencimento) == mes)
        if ano is not None:
            stmt = stmt.where(extract("year", Despesa.data_vencimento) == ano)

        if status == "pago":
            stmt = stmt.where(Despesa.data_pagamento.isnot(None))
        elif status == "pendente":
            stmt = stmt.where(Despesa.data_pagamento.is_(None))

        stmt = stmt.order_by(Despesa.data_vencimento.asc())
        return list(db.session.scalars(stmt).all())

    @staticmethod
    def cadastrar_despesa(
        condominio_id: uuid.UUID,
        categoria_id: uuid.UUID,
        descricao: str,
        valor: Decimal,
        data_vencimento: date,
        data_pagamento: Optional[date] = None
    ) -> Despesa:
        condominio = db.session.get(Condominio, condominio_id)
        if not condominio:
            raise ValueError("Condomínio não encontrado.")

        categoria = db.session.get(CategoriaFinanceira, categoria_id)
        if not categoria:
            raise ValueError("Categoria financeira não encontrada.")

        if valor <= 0:
            raise ValueError("O valor da despesa deve ser maior que zero.")

        despesa = Despesa(
            condominio_id=condominio_id,
            categoria_id=categoria_id,
            descricao=descricao.strip(),
            valor=valor,
            data_vencimento=data_vencimento,
            data_pagamento=data_pagamento
        )
        db.session.add(despesa)
        db.session.commit()
        return despesa

    @staticmethod
    def registrar_pagamento_despesa(despesa_id: uuid.UUID, data_pagamento: Optional[date] = None) -> Despesa:
        despesa = db.session.get(Despesa, despesa_id)
        if not despesa:
            raise ValueError("Despesa não encontrada.")

        despesa.data_pagamento = data_pagamento or date.today()
        db.session.commit()
        return despesa

    @staticmethod
    def listar_cobrancas(
        condominio_id: uuid.UUID,
        mes: Optional[int] = None,
        ano: Optional[int] = None,
        status: Optional[str] = None
    ):
        stmt = (
            db.select(Cobranca)
            .join(Unidade, Unidade.id == Cobranca.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(Bloco.condominio_id == condominio_id)
        )

        if mes is not None:
            stmt = stmt.where(extract("month", Cobranca.data_vencimento) == mes)
        if ano is not None:
            stmt = stmt.where(extract("year", Cobranca.data_vencimento) == ano)

        hoje = date.today()

        if status:
            if status == "pago":
                stmt = stmt.where(Cobranca.status == "pago")
            elif status == "atrasado":
                stmt = stmt.where(
                    Cobranca.status.in_(["atrasado", "pendente"]),
                    Cobranca.data_vencimento < hoje
                )
            elif status == "pendente":
                stmt = stmt.where(
                    Cobranca.status == "pendente",
                    Cobranca.data_vencimento >= hoje
                )

        stmt = stmt.order_by(Cobranca.data_vencimento.asc())
        cobrancas = list(db.session.scalars(stmt).all())

        # Atualiza automaticamente o status de pendente para atrasado se passou da data
        atualizou = False
        for c in cobrancas:
            if c.status == "pendente" and c.data_vencimento < hoje:
                c.status = "atrasado"
                atualizou = True
        if atualizou:
            db.session.commit()

        return cobrancas

    @staticmethod
    def cadastrar_cobranca(
        unidade_id: uuid.UUID,
        categoria_id: uuid.UUID,
        valor: Decimal,
        data_vencimento: date
    ) -> Cobranca:
        unidade = db.session.get(Unidade, unidade_id)
        if not unidade:
            raise ValueError("Unidade não encontrada.")

        categoria = db.session.get(CategoriaFinanceira, categoria_id)
        if not categoria:
            raise ValueError("Categoria financeira não encontrada.")

        if valor <= 0:
            raise ValueError("O valor da cobrança deve ser maior que zero.")

        cobranca = Cobranca(
            unidade_id=unidade_id,
            categoria_id=categoria_id,
            valor=valor,
            data_vencimento=data_vencimento,
            status="pendente"
        )
        db.session.add(cobranca)
        db.session.commit()
        return cobranca

    @staticmethod
    def registrar_pagamento_cobranca(cobranca_id: uuid.UUID, data_pagamento: Optional[date] = None) -> Cobranca:
        cobranca = db.session.get(Cobranca, cobranca_id)
        if not cobranca:
            raise ValueError("Cobrança não encontrada.")

        cobranca.status = "pago"
        cobranca.data_pagamento = data_pagamento or date.today()
        db.session.commit()
        return cobranca

    @staticmethod
    def cadastrar_receita(
        condominio_id: uuid.UUID,
        descricao: str,
        valor: Decimal,
        data_recebimento: date,
        categoria_id: Optional[uuid.UUID] = None
    ) -> Receita:
        condominio = db.session.get(Condominio, condominio_id)
        if not condominio:
            raise ValueError("Condomínio não encontrado.")

        if categoria_id:
            categoria = db.session.get(CategoriaFinanceira, categoria_id)
            if not categoria:
                raise ValueError("Categoria financeira não encontrada.")

        if valor <= 0:
            raise ValueError("O valor deve ser maior que zero.")

        receita = Receita(
            condominio_id=condominio_id,
            categoria_id=categoria_id,
            descricao=descricao.strip(),
            valor=valor,
            data_recebimento=data_recebimento
        )
        db.session.add(receita)
        db.session.commit()
        return receita

    @staticmethod
    def listar_receitas(
        condominio_id: uuid.UUID,
        mes: Optional[int] = None,
        ano: Optional[int] = None
    ) -> List[Receita]:
        stmt = db.select(Receita).where(Receita.condominio_id == condominio_id)
        if mes is not None:
            stmt = stmt.where(extract("month", Receita.data_recebimento) == mes)
        if ano is not None:
            stmt = stmt.where(extract("year", Receita.data_recebimento) == ano)
        stmt = stmt.order_by(Receita.data_recebimento.desc())
        return list(db.session.scalars(stmt).all())
