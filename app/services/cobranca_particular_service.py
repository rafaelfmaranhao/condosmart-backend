import re
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models import CobrancaParticular, VinculoUnidade
from app.utils.data_hora import agora_utc, hoje_local


class ConflitoCobrancaError(Exception):
    pass


class CobrancaParticularService:
    @staticmethod
    def _identificador(valor):
        try:
            return UUID(str(valor))
        except ValueError:
            raise ValueError("Identificador inválido.") from None

    @staticmethod
    def _texto(dados, campo, limite, obrigatorio=True):
        valor = dados.get(campo, "")
        if not isinstance(valor, str) or len(valor.strip()) > limite:
            raise ValueError(f"Confira o campo {campo} (até {limite} caracteres).")
        if obrigatorio and not valor.strip():
            raise ValueError(f"Preencha o campo {campo}.")
        return valor.strip() or None

    @staticmethod
    def _data(dados, campo):
        valor = CobrancaParticularService._texto(dados, campo, 10)
        try:
            return date.fromisoformat(valor)
        except ValueError:
            raise ValueError(f"Data inválida em {campo}.") from None

    @staticmethod
    def _vinculo_emissor(usuario_id, vinculo_id, bloquear=False):
        consulta = select(VinculoUnidade).where(
            VinculoUnidade.id == vinculo_id,
            VinculoUnidade.usuario_id == usuario_id,
            VinculoUnidade.tipo_vinculo == "proprietario",
            VinculoUnidade.ativo.is_(True),
        )
        if bloquear:
            consulta = consulta.with_for_update()
        vinculo = db.session.scalar(consulta)
        if not vinculo:
            raise PermissionError("Selecione uma unidade em que você seja proprietário ativo.")
        return vinculo

    @staticmethod
    def _moradores_aptos(emissor):
        return select(VinculoUnidade).where(
            VinculoUnidade.unidade_id == emissor.unidade_id,
            VinculoUnidade.tipo_vinculo == "morador",
            VinculoUnidade.ativo.is_(True),
        )

    @staticmethod
    def listar_responsaveis(usuario_id, vinculo_id):
        emissor = CobrancaParticularService._vinculo_emissor(usuario_id, vinculo_id)
        return {
            "lancamento_id": str(uuid4()),
            "moradores": [
                {"id": str(v.id), "nome": v.usuario.nome}
                for v in db.session.scalars(CobrancaParticularService._moradores_aptos(emissor))
            ],
        }

    @staticmethod
    def criar(usuario_id, dados):
        proprietario_id = CobrancaParticularService._identificador(dados.get("vinculo_proprietario_id"))
        emissor = CobrancaParticularService._vinculo_emissor(usuario_id, proprietario_id, bloquear=True)
        responsavel_id = CobrancaParticularService._identificador(dados.get("vinculo_responsavel_id"))
        responsavel = db.session.scalar(
            CobrancaParticularService._moradores_aptos(emissor)
            .where(VinculoUnidade.id == responsavel_id)
            .with_for_update()
        )
        if not responsavel:
            raise ValueError("Selecione um morador ativo desta unidade.")

        bruto = str(dados.get("valor", ""))
        if not re.fullmatch(r"[0-9]{1,8}(\.[0-9]{1,2})?", bruto) or Decimal(bruto) <= 0:
            raise ValueError("Informe um valor positivo com até duas casas decimais.")

        cobranca = CobrancaParticular(
            id=CobrancaParticularService._identificador(dados.get("lancamento_id")),
            vinculo_proprietario_id=emissor.id,
            vinculo_responsavel_id=responsavel.id,
            descricao=CobrancaParticularService._texto(dados, "descricao", 200),
            valor=Decimal(bruto),
            data_vencimento=CobrancaParticularService._data(dados, "data_vencimento"),
            referencia=CobrancaParticularService._texto(dados, "referencia", 80, False),
            observacao=CobrancaParticularService._texto(dados, "observacao", 500, False),
        )
        db.session.add(cobranca)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            raise ConflitoCobrancaError(
                "Não foi possível lançar. Atualize a lista antes de tentar novamente."
            ) from None
        return {"id": str(cobranca.id)}

    @staticmethod
    def listar(usuario_id, vinculo_id=None):
        meus = select(VinculoUnidade.id).where(VinculoUnidade.usuario_id == usuario_id)
        if vinculo_id:
            vinculo_id = CobrancaParticularService._identificador(vinculo_id)
            meus = meus.where(VinculoUnidade.id == vinculo_id)

        consulta = (
            select(CobrancaParticular)
            .where(or_(
                CobrancaParticular.vinculo_proprietario_id.in_(meus),
                CobrancaParticular.vinculo_responsavel_id.in_(meus),
            ))
            .order_by(CobrancaParticular.data_vencimento.desc(), CobrancaParticular.id)
        )

        resultado = []
        for cobranca in db.session.scalars(consulta):
            unidade = cobranca.proprietario.unidade
            status = cobranca.status
            if status == "pendente" and cobranca.data_vencimento < hoje_local():
                status = "atrasada"

            resultado.append({
                "id": str(cobranca.id),
                "descricao": cobranca.descricao,
                "valor": str(cobranca.valor),
                "referencia": cobranca.referencia,
                "observacao": cobranca.observacao,
                "data_vencimento": cobranca.data_vencimento.isoformat(),
                "status": status,
                "emissor": cobranca.proprietario.usuario.nome,
                "responsavel": cobranca.responsavel.usuario.nome,
                "emitida": (
                    cobranca.vinculo_proprietario_id == vinculo_id
                    if vinculo_id else cobranca.proprietario.usuario_id == usuario_id
                ),
                "unidade": f"{unidade.bloco.condominio.nome} · Bloco {unidade.bloco.nome} · {unidade.numero}",
                "data_pagamento": cobranca.data_pagamento.isoformat() if cobranca.data_pagamento else None,
                "forma_pagamento": cobranca.forma_pagamento,
                "motivo_cancelamento": cobranca.motivo_cancelamento,
            })
        return resultado

    @staticmethod
    def finalizar(usuario_id, cobranca_id, dados, cancelar=False):
        consulta = (
            select(CobrancaParticular)
            .where(
                CobrancaParticular.id == cobranca_id,
                CobrancaParticular.proprietario.has(usuario_id=usuario_id),
            )
            .with_for_update()
        )
        cobranca = db.session.scalar(consulta)
        if not cobranca:
            raise LookupError("Cobrança não encontrada.")
        if cobranca.status != "pendente":
            raise ConflitoCobrancaError("Esta cobrança já foi finalizada.")

        if cancelar:
            cobranca.motivo_cancelamento = CobrancaParticularService._texto(dados, "motivo", 250)
            cobranca.cancelada_em = agora_utc()
            cobranca.status = "cancelada"
        else:
            pagamento = CobrancaParticularService._data(dados, "data_pagamento")
            forma = CobrancaParticularService._texto(dados, "forma_pagamento", 20)
            if pagamento > hoje_local() or forma not in ("pix", "transferencia", "dinheiro", "outro"):
                raise ValueError("Confira a data e a forma de pagamento.")
            cobranca.data_pagamento = pagamento
            cobranca.forma_pagamento = forma
            cobranca.baixada_em = agora_utc()
            cobranca.baixada_por_id = usuario_id
            cobranca.status = "paga"

        db.session.commit()
