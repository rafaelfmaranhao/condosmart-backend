import uuid
from datetime import date
from decimal import Decimal
from typing import Optional, List
from sqlalchemy import extract, func
from app.models.financeiro import CategoriaFinanceira, Despesa, Cobranca, Receita
from app.models.condominio import Condominio, Bloco, Unidade
from app.models.vinculo import VinculoCondominio, VinculoUnidade
from app.models.usuario import Usuario
from app.extensions import db
from app.services.permissao_service import PermissaoService
from app.utils.data_hora import hoje_local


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
    def _validar_sindico(usuario_id: uuid.UUID, condominio_id: uuid.UUID):
        PermissaoService.validar_sindico(usuario_id, condominio_id)

    @staticmethod
    def _validar_gestao(usuario_id: uuid.UUID, condominio_id: uuid.UUID):
        PermissaoService.validar_gestao(usuario_id, condominio_id)

    @staticmethod
    def _validar_acesso_condominio(usuario_id: uuid.UUID, condominio_id: uuid.UUID):
        PermissaoService.validar_acesso_condominio(usuario_id, condominio_id)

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
    def obter_resumo(
        condominio_id: uuid.UUID,
        mes: Optional[int] = None,
        ano: Optional[int] = None,
        usuario_id: Optional[uuid.UUID] = None
    ):
        """Calcula o resumo financeiro (receitas, despesas, saldo e inadimplência)."""
        if usuario_id:
            FinanceiroService._validar_acesso_condominio(usuario_id, condominio_id)
        hoje = hoje_local()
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
                Cobranca.status != "cancelado",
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
        status: Optional[str] = None,
        usuario_id: Optional[uuid.UUID] = None
    ):
        if usuario_id:
            FinanceiroService._validar_acesso_condominio(usuario_id, condominio_id)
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
        data_pagamento: Optional[date] = None,
        usuario_id: Optional[uuid.UUID] = None
    ) -> Despesa:
        if usuario_id:
            FinanceiroService._validar_sindico(usuario_id, condominio_id)
        condominio = db.session.get(Condominio, condominio_id)
        if not condominio:
            raise ValueError("Condomínio não encontrado.")

        categoria = db.session.get(CategoriaFinanceira, categoria_id)
        if not categoria:
            raise ValueError("Categoria financeira não encontrada.")
        if categoria.tipo != "despesa":
            raise ValueError("A categoria selecionada não é do tipo despesa.")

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
    def registrar_pagamento_despesa(
        despesa_id: uuid.UUID,
        data_pagamento: Optional[date] = None,
        usuario_id: Optional[uuid.UUID] = None
    ) -> Despesa:
        despesa = db.session.get(Despesa, despesa_id)
        if not despesa:
            raise ValueError("Despesa não encontrada.")
        if usuario_id:
            FinanceiroService._validar_sindico(usuario_id, despesa.condominio_id)

        despesa.data_pagamento = data_pagamento or hoje_local()
        db.session.commit()
        return despesa

    @staticmethod
    def listar_cobrancas(
        condominio_id: uuid.UUID,
        mes: Optional[int] = None,
        ano: Optional[int] = None,
        status: Optional[str] = None,
        usuario_id: Optional[uuid.UUID] = None
    ):
        if usuario_id:
            FinanceiroService._validar_acesso_condominio(usuario_id, condominio_id)
        stmt = (
            db.select(Cobranca)
            .join(Unidade, Unidade.id == Cobranca.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(Bloco.condominio_id == condominio_id)
        )

        if usuario_id and not PermissaoService.tem_gestao(usuario_id, condominio_id):
            unidades_permitidas = db.select(VinculoUnidade.unidade_id).where(
                VinculoUnidade.usuario_id == usuario_id,
                VinculoUnidade.ativo.is_(True))
            stmt = stmt.where(Cobranca.unidade_id.in_(unidades_permitidas))

        if mes is not None:
            stmt = stmt.where(extract("month", Cobranca.data_vencimento) == mes)
        if ano is not None:
            stmt = stmt.where(extract("year", Cobranca.data_vencimento) == ano)

        hoje = hoje_local()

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
        data_vencimento: date,
        usuario_id: Optional[uuid.UUID] = None
    ) -> Cobranca:
        unidade = db.session.get(Unidade, unidade_id)
        if not unidade:
            raise ValueError("Unidade não encontrada.")
        if usuario_id:
            FinanceiroService._validar_sindico(usuario_id, unidade.bloco.condominio_id)

        categoria = db.session.get(CategoriaFinanceira, categoria_id)
        if not categoria:
            raise ValueError("Categoria financeira não encontrada.")
        if categoria.tipo != "receita":
            raise ValueError("A categoria selecionada não é do tipo receita.")

        if valor <= 0:
            raise ValueError("O valor da cobrança deve ser maior que zero.")

        status_inicial = "atrasado" if data_vencimento < hoje_local() else "pendente"

        cobranca = Cobranca(
            unidade_id=unidade_id,
            categoria_id=categoria_id,
            valor=valor,
            data_vencimento=data_vencimento,
            status=status_inicial
        )
        db.session.add(cobranca)
        db.session.commit()
        return cobranca

    @staticmethod
    def gerar_cobrancas_lote(
        condominio_id: uuid.UUID,
        categoria_id: uuid.UUID,
        valor: Decimal,
        data_vencimento: date,
        escopo: str = "todas",
        bloco_id: Optional[uuid.UUID] = None,
        ignorar_duplicadas: bool = True,
        usuario_id: Optional[uuid.UUID] = None
    ) -> dict:
        if usuario_id:
            FinanceiroService._validar_sindico(usuario_id, condominio_id)
        condominio = db.session.get(Condominio, condominio_id)
        if not condominio:
            raise ValueError("Condomínio não encontrado.")

        categoria = db.session.get(CategoriaFinanceira, categoria_id)
        if not categoria:
            raise ValueError("Categoria financeira não encontrada.")
        if categoria.tipo != "receita":
            raise ValueError("A categoria selecionada não é do tipo receita.")

        if valor <= 0:
            raise ValueError("O valor da cobrança deve ser maior que zero.")

        stmt_unidades = (
            db.select(Unidade)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(Bloco.condominio_id == condominio_id)
        )

        if bloco_id:
            stmt_unidades = stmt_unidades.where(Unidade.bloco_id == bloco_id)

        unidades = list(db.session.scalars(stmt_unidades).all())
        if not unidades:
            raise ValueError("Nenhuma unidade encontrada para os critérios selecionados.")

        if escopo == "ocupadas":
            unidades_filtradas = []
            for u in unidades:
                tem_vinculo_ativo = any(v.ativo for v in u.vinculos)
                if tem_vinculo_ativo:
                    unidades_filtradas.append(u)
            unidades = unidades_filtradas
            if not unidades:
                raise ValueError("Nenhuma unidade ocupada encontrada neste condomínio/bloco.")

        hoje = hoje_local()
        status_inicial = "atrasado" if data_vencimento < hoje else "pendente"

        criadas = 0
        ignoradas = 0

        for u in unidades:
            if ignorar_duplicadas:
                stmt_existente = db.select(Cobranca).where(
                    Cobranca.unidade_id == u.id,
                    Cobranca.categoria_id == categoria_id,
                    extract("month", Cobranca.data_vencimento) == data_vencimento.month,
                    extract("year", Cobranca.data_vencimento) == data_vencimento.year,
                    Cobranca.status != "cancelado"
                )
                if db.session.scalar(stmt_existente):
                    ignoradas += 1
                    continue

            nova_cobranca = Cobranca(
                unidade_id=u.id,
                categoria_id=categoria_id,
                valor=valor,
                data_vencimento=data_vencimento,
                status=status_inicial
            )
            db.session.add(nova_cobranca)
            criadas += 1

        db.session.commit()
        return {
            "criadas": criadas,
            "ignoradas": ignoradas,
            "total_unidades": len(unidades)
        }

    @staticmethod
    def registrar_pagamento_cobranca(
        cobranca_id: uuid.UUID,
        data_pagamento: Optional[date] = None,
        usuario_id: Optional[uuid.UUID] = None
    ) -> Cobranca:
        cobranca = db.session.get(Cobranca, cobranca_id)
        if not cobranca:
            raise ValueError("Cobrança não encontrada.")
        if usuario_id:
            FinanceiroService._validar_sindico(usuario_id, cobranca.unidade.bloco.condominio_id)

        if cobranca.status == "cancelado":
            raise ValueError("Não é possível registrar pagamento de uma cobrança cancelada.")
        if cobranca.status == "pago":
            raise ValueError("Esta cobrança já foi paga.")

        cobranca.status = "pago"
        cobranca.data_pagamento = data_pagamento or hoje_local()
        db.session.commit()
        return cobranca

    @staticmethod
    def cadastrar_receita(
        condominio_id: uuid.UUID,
        descricao: str,
        valor: Decimal,
        data_recebimento: date,
        categoria_id: Optional[uuid.UUID] = None,
        usuario_id: Optional[uuid.UUID] = None
    ) -> Receita:
        if usuario_id:
            FinanceiroService._validar_sindico(usuario_id, condominio_id)
        condominio = db.session.get(Condominio, condominio_id)
        if not condominio:
            raise ValueError("Condomínio não encontrado.")

        if categoria_id:
            categoria = db.session.get(CategoriaFinanceira, categoria_id)
            if not categoria:
                raise ValueError("Categoria financeira não encontrada.")
            if categoria.tipo != "receita":
                raise ValueError("A categoria selecionada não é do tipo receita.")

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
        ano: Optional[int] = None,
        usuario_id: Optional[uuid.UUID] = None
    ) -> List[Receita]:
        if usuario_id:
            FinanceiroService._validar_gestao(usuario_id, condominio_id)
        stmt = db.select(Receita).where(Receita.condominio_id == condominio_id)
        if mes is not None:
            stmt = stmt.where(extract("month", Receita.data_recebimento) == mes)
        if ano is not None:
            stmt = stmt.where(extract("year", Receita.data_recebimento) == ano)
        stmt = stmt.order_by(Receita.data_recebimento.desc())
        return list(db.session.scalars(stmt).all())

    @staticmethod
    def _validar_periodo(data_inicio: Optional[date], data_fim: Optional[date]):
        if data_inicio and data_fim and data_inicio > data_fim:
            raise ValueError("A data de início não pode ser maior que a data de fim.")

    @staticmethod
    def obter_relatorio_fluxo(
        condominio_id: uuid.UUID,
        data_inicio: Optional[date] = None,
        data_fim: Optional[date] = None,
        usuario_id: Optional[uuid.UUID] = None
    ) -> dict:
        """
        Retorna a evolução do fluxo de caixa (receitas, despesas e saldo)
        agrupada pela data completa (AAAA-MM-DD), com filtro de período opcional.
        """
        if usuario_id:
            FinanceiroService._validar_gestao(usuario_id, condominio_id)

        condominio = db.session.get(Condominio, condominio_id)
        if not condominio:
            raise ValueError("Condomínio não encontrado.")

        FinanceiroService._validar_periodo(data_inicio, data_fim)

        # 1. Cobranças pagas agrupadas por data completa
        stmt_cobrancas = (
            db.select(
                Cobranca.data_vencimento.label("data"),
                func.coalesce(func.sum(Cobranca.valor), 0).label("total")
            )
            .join(Unidade, Unidade.id == Cobranca.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                Bloco.condominio_id == condominio_id,
                Cobranca.status == "pago"
            )
        )
        if data_inicio:
            stmt_cobrancas = stmt_cobrancas.where(Cobranca.data_vencimento >= data_inicio)
        if data_fim:
            stmt_cobrancas = stmt_cobrancas.where(Cobranca.data_vencimento <= data_fim)
        stmt_cobrancas = stmt_cobrancas.group_by(Cobranca.data_vencimento)

        cobrancas_por_data = {
            row.data: Decimal(str(row.total))
            for row in db.session.execute(stmt_cobrancas).all()
        }

        # 2. Receitas avulsas agrupadas por data completa
        stmt_receitas = (
            db.select(
                Receita.data_recebimento.label("data"),
                func.coalesce(func.sum(Receita.valor), 0).label("total")
            )
            .where(Receita.condominio_id == condominio_id)
        )
        if data_inicio:
            stmt_receitas = stmt_receitas.where(Receita.data_recebimento >= data_inicio)
        if data_fim:
            stmt_receitas = stmt_receitas.where(Receita.data_recebimento <= data_fim)
        stmt_receitas = stmt_receitas.group_by(Receita.data_recebimento)

        receitas_por_data = {
            row.data: Decimal(str(row.total))
            for row in db.session.execute(stmt_receitas).all()
        }

        # 3. Despesas pagas agrupadas por data completa
        stmt_despesas_pagas = (
            db.select(
                Despesa.data_vencimento.label("data"),
                func.coalesce(func.sum(Despesa.valor), 0).label("total")
            )
            .where(
                Despesa.condominio_id == condominio_id,
                Despesa.data_pagamento.isnot(None)
            )
        )
        if data_inicio:
            stmt_despesas_pagas = stmt_despesas_pagas.where(Despesa.data_vencimento >= data_inicio)
        if data_fim:
            stmt_despesas_pagas = stmt_despesas_pagas.where(Despesa.data_vencimento <= data_fim)
        stmt_despesas_pagas = stmt_despesas_pagas.group_by(Despesa.data_vencimento)

        despesas_pagas_por_data = {
            row.data: Decimal(str(row.total))
            for row in db.session.execute(stmt_despesas_pagas).all()
        }

        # 4. Despesas pendentes agrupadas por data completa
        stmt_despesas_pendentes = (
            db.select(
                Despesa.data_vencimento.label("data"),
                func.coalesce(func.sum(Despesa.valor), 0).label("total")
            )
            .where(
                Despesa.condominio_id == condominio_id,
                Despesa.data_pagamento.is_(None)
            )
        )
        if data_inicio:
            stmt_despesas_pendentes = stmt_despesas_pendentes.where(Despesa.data_vencimento >= data_inicio)
        if data_fim:
            stmt_despesas_pendentes = stmt_despesas_pendentes.where(Despesa.data_vencimento <= data_fim)
        stmt_despesas_pendentes = stmt_despesas_pendentes.group_by(Despesa.data_vencimento)

        despesas_pendentes_por_data = {
            row.data: Decimal(str(row.total))
            for row in db.session.execute(stmt_despesas_pendentes).all()
        }

        datas_unicas = sorted(
            set(cobrancas_por_data.keys())
            | set(receitas_por_data.keys())
            | set(despesas_pagas_por_data.keys())
            | set(despesas_pendentes_por_data.keys())
        )

        itens = []
        saldo_acumulado = Decimal("0.00")
        total_receitas = Decimal("0.00")
        total_despesas_pagas = Decimal("0.00")
        total_despesas_pendentes = Decimal("0.00")

        for dt in datas_unicas:
            rec_cobrancas = cobrancas_por_data.get(dt, Decimal("0.00"))
            rec_extras = receitas_por_data.get(dt, Decimal("0.00"))
            rec_total = rec_cobrancas + rec_extras

            desp_pagas = despesas_pagas_por_data.get(dt, Decimal("0.00"))
            desp_pendentes = despesas_pendentes_por_data.get(dt, Decimal("0.00"))
            desp_total = desp_pagas + desp_pendentes

            saldo_dia = rec_total - desp_pagas
            saldo_acumulado += saldo_dia

            total_receitas += rec_total
            total_despesas_pagas += desp_pagas
            total_despesas_pendentes += desp_pendentes

            itens.append({
                "data": dt.isoformat(),
                "receitas_cobrancas": float(rec_cobrancas),
                "receitas_extras": float(rec_extras),
                "receitas": float(rec_total),
                "despesas_pagas": float(desp_pagas),
                "despesas_pendentes": float(desp_pendentes),
                "despesas_total": float(desp_total),
                "saldo": float(saldo_dia),
                "saldo_acumulado": float(saldo_acumulado)
            })

        return {
            "periodo": {
                "data_inicio": data_inicio.isoformat() if data_inicio else None,
                "data_fim": data_fim.isoformat() if data_fim else None
            },
            "itens": itens,
            "totais": {
                "receitas_total": float(total_receitas),
                "despesas_pagas": float(total_despesas_pagas),
                "despesas_pendentes": float(total_despesas_pendentes),
                "despesas_total": float(total_despesas_pagas + total_despesas_pendentes),
                "saldo_periodo": float(saldo_acumulado)
            }
        }

    @staticmethod
    def obter_relatorio_categorias(
        condominio_id: uuid.UUID,
        data_inicio: Optional[date] = None,
        data_fim: Optional[date] = None,
        usuario_id: Optional[uuid.UUID] = None
    ) -> dict:
        """
        Retorna a distribuição de receitas e despesas agrupadas por categoria financeira,
        com filtro opcional por data completa (data_inicio e data_fim).
        """
        if usuario_id:
            FinanceiroService._validar_gestao(usuario_id, condominio_id)

        condominio = db.session.get(Condominio, condominio_id)
        if not condominio:
            raise ValueError("Condomínio não encontrado.")

        FinanceiroService._validar_periodo(data_inicio, data_fim)

        # --- Despesas por categoria ---
        stmt_despesas = (
            db.select(Despesa)
            .where(Despesa.condominio_id == condominio_id)
        )
        if data_inicio:
            stmt_despesas = stmt_despesas.where(Despesa.data_vencimento >= data_inicio)
        if data_fim:
            stmt_despesas = stmt_despesas.where(Despesa.data_vencimento <= data_fim)

        despesas_lista = list(db.session.scalars(stmt_despesas).all())
        mapa_despesas = {}
        total_despesas = Decimal("0.00")

        for d in despesas_lista:
            cat_id = str(d.categoria_id)
            cat_nome = d.categoria.nome if d.categoria else "Geral"
            if cat_id not in mapa_despesas:
                mapa_despesas[cat_id] = {
                    "categoria_id": cat_id,
                    "categoria_nome": cat_nome,
                    "valor_pago": Decimal("0.00"),
                    "valor_pendente": Decimal("0.00"),
                    "valor_total": Decimal("0.00"),
                    "quantidade": 0
                }
            valor_d = Decimal(str(d.valor))
            if d.data_pagamento is not None:
                mapa_despesas[cat_id]["valor_pago"] += valor_d
            else:
                mapa_despesas[cat_id]["valor_pendente"] += valor_d
            mapa_despesas[cat_id]["valor_total"] += valor_d
            mapa_despesas[cat_id]["quantidade"] += 1
            total_despesas += valor_d

        despesas_por_categoria = []
        for item in sorted(mapa_despesas.values(), key=lambda x: x["valor_total"], reverse=True):
            perc = round(float(item["valor_total"] / total_despesas * 100), 1) if total_despesas > 0 else 0.0
            despesas_por_categoria.append({
                "categoria_id": item["categoria_id"],
                "categoria_nome": item["categoria_nome"],
                "valor_pago": float(item["valor_pago"]),
                "valor_pendente": float(item["valor_pendente"]),
                "valor_total": float(item["valor_total"]),
                "quantidade": item["quantidade"],
                "percentual": perc
            })

        # --- Receitas por categoria (Cobranças pagas + Receitas avulsas) ---
        stmt_cobrancas = (
            db.select(Cobranca)
            .join(Unidade, Unidade.id == Cobranca.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                Bloco.condominio_id == condominio_id,
                Cobranca.status == "pago"
            )
        )
        if data_inicio:
            stmt_cobrancas = stmt_cobrancas.where(Cobranca.data_vencimento >= data_inicio)
        if data_fim:
            stmt_cobrancas = stmt_cobrancas.where(Cobranca.data_vencimento <= data_fim)

        stmt_receitas = (
            db.select(Receita)
            .where(Receita.condominio_id == condominio_id)
        )
        if data_inicio:
            stmt_receitas = stmt_receitas.where(Receita.data_recebimento >= data_inicio)
        if data_fim:
            stmt_receitas = stmt_receitas.where(Receita.data_recebimento <= data_fim)

        mapa_receitas = {}
        total_receitas = Decimal("0.00")

        for c in db.session.scalars(stmt_cobrancas).all():
            cat_id = str(c.categoria_id)
            cat_nome = c.categoria.nome if c.categoria else "Taxa Condominial"
            if cat_id not in mapa_receitas:
                mapa_receitas[cat_id] = {
                    "categoria_id": cat_id,
                    "categoria_nome": cat_nome,
                    "valor_total": Decimal("0.00"),
                    "quantidade": 0
                }
            val_c = Decimal(str(c.valor))
            mapa_receitas[cat_id]["valor_total"] += val_c
            mapa_receitas[cat_id]["quantidade"] += 1
            total_receitas += val_c

        for r in db.session.scalars(stmt_receitas).all():
            cat_id = str(r.categoria_id) if r.categoria_id else "sem_categoria"
            cat_nome = r.categoria.nome if r.categoria else "Entrada Geral"
            if cat_id not in mapa_receitas:
                mapa_receitas[cat_id] = {
                    "categoria_id": str(r.categoria_id) if r.categoria_id else None,
                    "categoria_nome": cat_nome,
                    "valor_total": Decimal("0.00"),
                    "quantidade": 0
                }
            val_r = Decimal(str(r.valor))
            mapa_receitas[cat_id]["valor_total"] += val_r
            mapa_receitas[cat_id]["quantidade"] += 1
            total_receitas += val_r

        receitas_por_categoria = []
        for item in sorted(mapa_receitas.values(), key=lambda x: x["valor_total"], reverse=True):
            perc = round(float(item["valor_total"] / total_receitas * 100), 1) if total_receitas > 0 else 0.0
            receitas_por_categoria.append({
                "categoria_id": item["categoria_id"],
                "categoria_nome": item["categoria_nome"],
                "valor_total": float(item["valor_total"]),
                "quantidade": item["quantidade"],
                "percentual": perc
            })

        return {
            "periodo": {
                "data_inicio": data_inicio.isoformat() if data_inicio else None,
                "data_fim": data_fim.isoformat() if data_fim else None
            },
            "total_despesas": float(total_despesas),
            "total_receitas": float(total_receitas),
            "despesas_por_categoria": despesas_por_categoria,
            "receitas_por_categoria": receitas_por_categoria
        }

    @staticmethod
    def obter_relatorio_inadimplencia(
        condominio_id: uuid.UUID,
        data_inicio: Optional[date] = None,
        data_fim: Optional[date] = None,
        usuario_id: Optional[uuid.UUID] = None
    ) -> dict:
        """
        Retorna o detalhamento de inadimplência por unidade e por data completa (AAAA-MM-DD),
        com filtro de período opcional (data_inicio e data_fim).
        """
        if usuario_id and not PermissaoService.tem_gestao(usuario_id, condominio_id):
            raise PermissionError("Relatório restrito à gestão do condomínio.")

        condominio = db.session.get(Condominio, condominio_id)
        if not condominio:
            raise ValueError("Condomínio não encontrado.")

        FinanceiroService._validar_periodo(data_inicio, data_fim)

        hoje = hoje_local()

        stmt_total_unidades = (
            db.select(func.count(Unidade.id))
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(Bloco.condominio_id == condominio_id)
        )
        total_unidades = db.session.scalar(stmt_total_unidades) or 0

        stmt_atrasadas = (
            db.select(Cobranca)
            .join(Unidade, Unidade.id == Cobranca.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                Bloco.condominio_id == condominio_id,
                Cobranca.status.in_(["atrasado", "pendente"]),
                Cobranca.data_vencimento < hoje
            )
        )
        if data_inicio:
            stmt_atrasadas = stmt_atrasadas.where(Cobranca.data_vencimento >= data_inicio)
        if data_fim:
            stmt_atrasadas = stmt_atrasadas.where(Cobranca.data_vencimento <= data_fim)

        stmt_atrasadas = stmt_atrasadas.order_by(Cobranca.data_vencimento.asc())
        cobrancas_vencidas = list(db.session.scalars(stmt_atrasadas).all())

        # Sincroniza status pendente vencido para 'atrasado'
        atualizou = False
        for c in cobrancas_vencidas:
            if c.status == "pendente":
                c.status = "atrasado"
                atualizou = True
        if atualizou:
            db.session.commit()

        mapa_unidades = {}
        mapa_datas = {}
        valor_total_inadimplente = Decimal("0.00")

        for c in cobrancas_vencidas:
            u_id = str(c.unidade_id)
            data_iso = c.data_vencimento.isoformat()
            dias_atraso = (hoje - c.data_vencimento).days
            valor_c = Decimal(str(c.valor))
            valor_total_inadimplente += valor_c

            # Agrupamento por data completa
            if data_iso not in mapa_datas:
                mapa_datas[data_iso] = {
                    "data": data_iso,
                    "quantidade_cobrancas": 0,
                    "valor_total": Decimal("0.00")
                }
            mapa_datas[data_iso]["quantidade_cobrancas"] += 1
            mapa_datas[data_iso]["valor_total"] += valor_c

            # Agrupamento por unidade
            if u_id not in mapa_unidades:
                unidade_nome = c.unidade.numero if c.unidade else "N/A"
                bloco_nome = c.unidade.bloco.nome if (c.unidade and c.unidade.bloco) else "N/A"
                morador_nome = "Sem morador cadastrado"
                if c.unidade and c.unidade.vinculos:
                    for v in c.unidade.vinculos:
                        if v.ativo and v.usuario:
                            morador_nome = v.usuario.nome
                            break

                mapa_unidades[u_id] = {
                    "unidade_id": u_id,
                    "unidade": unidade_nome,
                    "bloco": bloco_nome,
                    "morador": morador_nome,
                    "quantidade_cobrancas": 0,
                    "valor_total_devido": Decimal("0.00"),
                    "maior_atraso_dias": 0,
                    "vencimento_mais_antigo": data_iso,
                    "cobrancas": []
                }

            entry = mapa_unidades[u_id]
            entry["quantidade_cobrancas"] += 1
            entry["valor_total_devido"] += valor_c
            if dias_atraso > entry["maior_atraso_dias"]:
                entry["maior_atraso_dias"] = dias_atraso
            if data_iso < entry["vencimento_mais_antigo"]:
                entry["vencimento_mais_antigo"] = data_iso

            entry["cobrancas"].append({
                "id": str(c.id),
                "categoria_nome": c.categoria.nome if c.categoria else "Taxa Condominial",
                "valor": float(valor_c),
                "data_vencimento": data_iso,
                "dias_atraso": dias_atraso
            })

        unidades_ordenadas = sorted(
            mapa_unidades.values(),
            key=lambda x: (x["valor_total_devido"], x["maior_atraso_dias"]),
            reverse=True
        )

        lista_unidades = [
            {
                **item,
                "valor_total_devido": float(item["valor_total_devido"])
            }
            for item in unidades_ordenadas
        ]

        por_data = [
            {
                "data": item["data"],
                "quantidade_cobrancas": item["quantidade_cobrancas"],
                "valor_total": float(item["valor_total"])
            }
            for item in sorted(mapa_datas.values(), key=lambda x: x["data"])
        ]

        qtd_unidades_inadimplentes = len(lista_unidades)
        taxa_unidades = (
            round((qtd_unidades_inadimplentes / total_unidades * 100), 1)
            if total_unidades > 0 else 0.0
        )

        return {
            "periodo": {
                "data_inicio": data_inicio.isoformat() if data_inicio else None,
                "data_fim": data_fim.isoformat() if data_fim else None
            },
            "resumo": {
                "total_unidades": total_unidades,
                "unidades_inadimplentes": qtd_unidades_inadimplentes,
                "taxa_inadimplencia_unidades": float(taxa_unidades),
                "total_cobrancas_vencidas": len(cobrancas_vencidas),
                "valor_total_inadimplente": float(valor_total_inadimplente)
            },
            "unidades": lista_unidades,
            "por_data": por_data
        }

