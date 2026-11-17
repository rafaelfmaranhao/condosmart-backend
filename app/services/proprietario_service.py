import uuid
from decimal import Decimal
from sqlalchemy import String, case, cast, func
from sqlalchemy.orm import joinedload
from app.extensions import db
from app.models import Unidade, Bloco, VinculoUnidade, Cobranca
from app.utils.data_hora import hoje_local


class ProprietarioService:
    @staticmethod
    def unidades(usuario_id, condominio_id):
        stmt = (
            db.select(Unidade)
            .join(Bloco)
            .join(VinculoUnidade)
            .where(
                Bloco.condominio_id == condominio_id,
                VinculoUnidade.usuario_id == usuario_id,
                VinculoUnidade.tipo_vinculo == "proprietario",
                VinculoUnidade.ativo.is_(True),
            )
            .options(joinedload(Unidade.bloco))
            .order_by(Bloco.nome, Unidade.numero)
        )
        unidades = list(db.session.scalars(stmt).unique())
        if not unidades:
            raise PermissionError(
                "Você não possui vínculo ativo de proprietário neste condomínio."
            )
        return unidades

    @staticmethod
    def status_expressao():
        return case(
            (
                Cobranca.status.in_(["pendente", "atrasado"]),
                case(
                    (Cobranca.data_vencimento < hoje_local(), "atrasado"),
                    else_="pendente",
                ),
            ),
            # O CASE interno retorna texto; o ENUM precisa do mesmo tipo no PostgreSQL.
            else_=cast(Cobranca.status, String),
        )

    @staticmethod
    def serializar(cobranca):
        status = cobranca.status
        if status in ("pendente", "atrasado"):
            status = "atrasado" if cobranca.data_vencimento < hoje_local() else "pendente"
        return {
            "id": str(cobranca.id),
            "unidade_id": str(cobranca.unidade_id),
            "unidade": cobranca.unidade.numero,
            "bloco": cobranca.unidade.bloco.nome,
            "categoria": cobranca.categoria.nome,
            "valor": float(cobranca.valor),
            "data_vencimento": cobranca.data_vencimento.isoformat(),
            "data_pagamento": (
                cobranca.data_pagamento.isoformat() if cobranca.data_pagamento else None
            ),
            "status": status,
        }

    @staticmethod
    def consultar(
        usuario_id,
        condominio_id,
        unidade_id=None,
        mes=None,
        ano=None,
        status=None,
        pagina=1,
    ):
        unidades = ProprietarioService.unidades(usuario_id, condominio_id)
        ids = [u.id for u in unidades]
        if unidade_id and unidade_id not in ids:
            raise PermissionError(
                "A unidade não pertence aos seus vínculos ativos neste condomínio."
            )
        ids_consulta = [unidade_id] if unidade_id else ids
        condicoes = [Cobranca.unidade_id.in_(ids_consulta)]
        if mes:
            condicoes.append(db.extract("month", Cobranca.data_vencimento) == mes)
        if ano:
            condicoes.append(db.extract("year", Cobranca.data_vencimento) == ano)
        efetivo = ProprietarioService.status_expressao()
        resumo = {
            s: {"valor": 0.0, "quantidade": 0}
            for s in ("pendente", "atrasado", "pago", "cancelado")
        }
        for situacao, quantidade, valor in db.session.execute(
            db.select(efetivo, func.count(Cobranca.id), func.sum(Cobranca.valor))
            .where(*condicoes)
            .group_by(efetivo)
        ):
            resumo[situacao] = {"valor": float(valor), "quantidade": quantidade}
        condicoes_itens = condicoes + (
            [efetivo == status] if status and status != "todos" else []
        )
        total = (
            db.session.scalar(
                db.select(func.count(Cobranca.id)).where(*condicoes_itens)
            )
            or 0
        )
        stmt = (
            db.select(Cobranca)
            .where(*condicoes_itens)
            .options(
                joinedload(Cobranca.categoria),
                joinedload(Cobranca.unidade).joinedload(Unidade.bloco),
            )
            .order_by(Cobranca.data_vencimento.desc(), Cobranca.id)
            .offset((pagina - 1) * 20)
            .limit(20)
        )
        itens = [ProprietarioService.serializar(c) for c in db.session.scalars(stmt)]
        aberto = {u.id: {"valor": Decimal(0), "quantidade": 0} for u in unidades}
        for uid, quantidade, valor in db.session.execute(
            db.select(
                Cobranca.unidade_id,
                func.count(Cobranca.id),
                func.sum(Cobranca.valor),
            )
            .where(
                Cobranca.unidade_id.in_(ids),
                Cobranca.status.in_(["pendente", "atrasado"]),
            )
            .group_by(Cobranca.unidade_id)
        ):
            aberto[uid] = {"valor": valor, "quantidade": quantidade}
        proximas = db.session.scalars(
            db.select(Cobranca)
            .where(
                Cobranca.unidade_id.in_(ids_consulta),
                Cobranca.status.in_(["pendente", "atrasado"]),
            )
            .options(
                joinedload(Cobranca.categoria),
                joinedload(Cobranca.unidade).joinedload(Unidade.bloco),
            )
            .order_by(Cobranca.data_vencimento, Cobranca.id)
            .limit(3)
        )
        return {
            "unidades": [
                {
                    "id": str(u.id),
                    "numero": u.numero,
                    "bloco": u.bloco.nome,
                    "condominio_id": str(condominio_id),
                    "em_aberto": float(aberto[u.id]["valor"]),
                    "quantidade_abertas": aberto[u.id]["quantidade"],
                }
                for u in unidades
            ],
            "resumo": resumo,
            "itens": itens,
            "total": total,
            "pagina": pagina,
            "paginas": (total + 19) // 20,
            "proximas": [ProprietarioService.serializar(c) for c in proximas],
            "unidade_id": str(unidade_id) if unidade_id else None,
        }
