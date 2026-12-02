import uuid
from datetime import datetime, date
from decimal import Decimal
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.financeiro_service import FinanceiroService

financeiro_bp = Blueprint("financeiro", __name__)


@financeiro_bp.route("/categorias", methods=["GET"])
@jwt_required()
def listar_categorias():
    tipo = request.args.get("tipo")
    categorias = FinanceiroService.listar_categorias(tipo=tipo)
    return jsonify([{
        "id": str(c.id),
        "nome": c.nome,
        "tipo": c.tipo
    } for c in categorias]), 200


@financeiro_bp.route("/categorias", methods=["POST"])
@jwt_required()
def criar_categoria():
    data = request.get_json() or {}
    nome = data.get("nome")
    tipo = data.get("tipo")

    if not nome or not tipo:
        return jsonify({"erro": "Nome e tipo ('receita' ou 'despesa') são obrigatórios."}), 400

    try:
        categoria = FinanceiroService.criar_categoria(nome=nome, tipo=tipo)
        return jsonify({
            "id": str(categoria.id),
            "nome": categoria.nome,
            "tipo": categoria.tipo
        }), 201
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400


@financeiro_bp.route("/<condominio_id>/resumo", methods=["GET"])
@jwt_required()
def obter_resumo(condominio_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        condo_uuid = uuid.UUID(condominio_id)
    except ValueError:
        return jsonify({"erro": "ID do condomínio inválido."}), 400

    mes = request.args.get("mes", type=int)
    ano = request.args.get("ano", type=int)

    try:
        resumo = FinanceiroService.obter_resumo(
            condominio_id=condo_uuid,
            mes=mes,
            ano=ano,
            usuario_id=usuario_id
        )
        return jsonify(resumo), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        status_code = 404 if "não encontrad" in str(e).lower() else 400
        return jsonify({"erro": str(e)}), status_code


@financeiro_bp.route("/<condominio_id>/despesas", methods=["GET"])
@jwt_required()
def listar_despesas(condominio_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        condo_uuid = uuid.UUID(condominio_id)
    except ValueError:
        return jsonify({"erro": "ID do condomínio inválido."}), 400

    mes = request.args.get("mes", type=int)
    ano = request.args.get("ano", type=int)
    status = request.args.get("status")

    try:
        despesas = FinanceiroService.listar_despesas(
            condominio_id=condo_uuid,
            mes=mes,
            ano=ano,
            status=status,
            usuario_id=usuario_id
        )
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403

    return jsonify([{
        "id": str(d.id),
        "condominio_id": str(d.condominio_id),
        "categoria_id": str(d.categoria_id),
        "categoria_nome": d.categoria.nome if d.categoria else "Geral",
        "descricao": d.descricao,
        "valor": float(d.valor),
        "data_vencimento": d.data_vencimento.isoformat(),
        "data_pagamento": d.data_pagamento.isoformat() if d.data_pagamento else None,
        "status": "pago" if d.data_pagamento else "pendente"
    } for d in despesas]), 200


@financeiro_bp.route("/despesas", methods=["POST"])
@jwt_required()
def cadastrar_despesa():
    usuario_id = uuid.UUID(get_jwt_identity())
    data = request.get_json() or {}
    for campo in ["condominio_id", "categoria_id", "descricao", "valor", "data_vencimento"]:
        if not data.get(campo):
            return jsonify({"erro": f"O campo '{campo}' é obrigatório."}), 400

    try:
        condo_uuid = uuid.UUID(data["condominio_id"])
        cat_uuid = uuid.UUID(data["categoria_id"])
        valor = Decimal(str(data["valor"]))
        vencimento = datetime.strptime(data["data_vencimento"], "%Y-%m-%d").date()

        pagamento = None
        if data.get("data_pagamento"):
            pagamento = datetime.strptime(data["data_pagamento"], "%Y-%m-%d").date()

        despesa = FinanceiroService.cadastrar_despesa(
            condominio_id=condo_uuid,
            categoria_id=cat_uuid,
            descricao=data["descricao"],
            valor=valor,
            data_vencimento=vencimento,
            data_pagamento=pagamento,
            usuario_id=usuario_id
        )

        return jsonify({
            "id": str(despesa.id),
            "descricao": despesa.descricao,
            "valor": float(despesa.valor),
            "data_vencimento": despesa.data_vencimento.isoformat(),
            "status": "pago" if despesa.data_pagamento else "pendente",
            "mensagem": "Despesa lançada com sucesso!"
        }), 201

    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except (ValueError, TypeError) as e:
        return jsonify({"erro": str(e)}), 400


@financeiro_bp.route("/despesas/<despesa_id>/pagar", methods=["PATCH"])
@jwt_required()
def pagar_despesa(despesa_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        despesa_uuid = uuid.UUID(despesa_id)
    except ValueError:
        return jsonify({"erro": "ID de despesa inválido."}), 400

    data = request.get_json() or {}
    data_pagamento = None
    if data.get("data_pagamento"):
        try:
            data_pagamento = datetime.strptime(data["data_pagamento"], "%Y-%m-%d").date()
        except ValueError:
            return jsonify({"erro": "Formato de data inválido. Use AAAA-MM-DD."}), 400

    try:
        despesa = FinanceiroService.registrar_pagamento_despesa(
            despesa_id=despesa_uuid,
            data_pagamento=data_pagamento,
            usuario_id=usuario_id
        )
        return jsonify({
            "id": str(despesa.id),
            "descricao": despesa.descricao,
            "data_pagamento": despesa.data_pagamento.isoformat() if despesa.data_pagamento else None,
            "status": "pago",
            "mensagem": "Pagamento da despesa registrado com sucesso."
        }), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        status_code = 404 if "não encontrad" in str(e).lower() else 400
        return jsonify({"erro": str(e)}), status_code


@financeiro_bp.route("/<condominio_id>/cobrancas", methods=["GET"])
@jwt_required()
def listar_cobrancas(condominio_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        condo_uuid = uuid.UUID(condominio_id)
    except ValueError:
        return jsonify({"erro": "ID do condomínio inválido."}), 400

    mes = request.args.get("mes", type=int)
    ano = request.args.get("ano", type=int)
    status = request.args.get("status")

    try:
        cobrancas = FinanceiroService.listar_cobrancas(
            condominio_id=condo_uuid,
            mes=mes,
            ano=ano,
            status=status,
            usuario_id=usuario_id
        )
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403

    resultado = []
    for c in cobrancas:
        unidade_nome = c.unidade.numero if c.unidade else "N/A"
        bloco_nome = c.unidade.bloco.nome if (c.unidade and c.unidade.bloco) else "N/A"

        morador_nome = "Sem morador cadastrado"
        if c.unidade and c.unidade.vinculos:
            for v in c.unidade.vinculos:
                if v.ativo and v.usuario:
                    morador_nome = v.usuario.nome
                    break

        resultado.append({
            "id": str(c.id),
            "unidade_id": str(c.unidade_id),
            "unidade": unidade_nome,
            "bloco": bloco_nome,
            "morador": morador_nome,
            "categoria_nome": c.categoria.nome if c.categoria else "Taxa Condominial",
            "valor": float(c.valor),
            "data_vencimento": c.data_vencimento.isoformat(),
            "data_pagamento": c.data_pagamento.isoformat() if c.data_pagamento else None,
            "status": c.status
        })

    return jsonify(resultado), 200


@financeiro_bp.route("/cobrancas", methods=["POST"])
@jwt_required()
def cadastrar_cobranca():
    usuario_id = uuid.UUID(get_jwt_identity())
    data = request.get_json() or {}
    for campo in ["unidade_id", "categoria_id", "valor", "data_vencimento"]:
        if not data.get(campo):
            return jsonify({"erro": f"O campo '{campo}' é obrigatório."}), 400

    try:
        unidade_uuid = uuid.UUID(data["unidade_id"])
        cat_uuid = uuid.UUID(data["categoria_id"])
        valor = Decimal(str(data["valor"]))
        vencimento = datetime.strptime(data["data_vencimento"], "%Y-%m-%d").date()

        cobranca = FinanceiroService.cadastrar_cobranca(
            unidade_id=unidade_uuid,
            categoria_id=cat_uuid,
            valor=valor,
            data_vencimento=vencimento,
            usuario_id=usuario_id
        )

        return jsonify({
            "id": str(cobranca.id),
            "valor": float(cobranca.valor),
            "data_vencimento": cobranca.data_vencimento.isoformat(),
            "status": cobranca.status,
            "mensagem": "Cobrança gerada com sucesso!"
        }), 201

    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except (ValueError, TypeError) as e:
        return jsonify({"erro": str(e)}), 400


@financeiro_bp.route("/<condominio_id>/cobrancas/lote", methods=["POST"])
@jwt_required()
def gerar_cobrancas_lote(condominio_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    data = request.get_json() or {}
    for campo in ["categoria_id", "valor", "data_vencimento"]:
        if not data.get(campo):
            return jsonify({"erro": f"O campo '{campo}' é obrigatório."}), 400

    try:
        condo_uuid = uuid.UUID(condominio_id)
        cat_uuid = uuid.UUID(data["categoria_id"])
        valor = Decimal(str(data["valor"]))
        vencimento = datetime.strptime(data["data_vencimento"], "%Y-%m-%d").date()
        escopo = data.get("escopo", "todas")
        bloco_uuid = uuid.UUID(data["bloco_id"]) if data.get("bloco_id") else None
        ignorar_duplicadas = bool(data.get("ignorar_duplicadas", True))

        resultado = FinanceiroService.gerar_cobrancas_lote(
            condominio_id=condo_uuid,
            categoria_id=cat_uuid,
            valor=valor,
            data_vencimento=vencimento,
            escopo=escopo,
            bloco_id=bloco_uuid,
            ignorar_duplicadas=ignorar_duplicadas,
            usuario_id=usuario_id
        )

        return jsonify({
            **resultado,
            "mensagem": f"{resultado['criadas']} cobrança(s) gerada(s) com sucesso!"
        }), 201

    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except (ValueError, TypeError) as e:
        return jsonify({"erro": str(e)}), 400


@financeiro_bp.route("/cobrancas/<cobranca_id>/pagar", methods=["PATCH"])
@jwt_required()
def pagar_cobranca(cobranca_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        cobranca_uuid = uuid.UUID(cobranca_id)
    except ValueError:
        return jsonify({"erro": "ID de cobrança inválido."}), 400

    data = request.get_json() or {}
    data_pagamento = None
    if data.get("data_pagamento"):
        try:
            data_pagamento = datetime.strptime(data["data_pagamento"], "%Y-%m-%d").date()
        except ValueError:
            return jsonify({"erro": "Formato de data inválido. Use AAAA-MM-DD."}), 400

    try:
        cobranca = FinanceiroService.registrar_pagamento_cobranca(
            cobranca_id=cobranca_uuid,
            data_pagamento=data_pagamento,
            usuario_id=usuario_id
        )
        return jsonify({
            "id": str(cobranca.id),
            "data_pagamento": cobranca.data_pagamento.isoformat() if cobranca.data_pagamento else None,
            "status": cobranca.status,
            "mensagem": "Pagamento da cobrança registrado com sucesso."
        }), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        status_code = 404 if "não encontrad" in str(e).lower() else 400
        return jsonify({"erro": str(e)}), status_code


@financeiro_bp.route("/receitas", methods=["POST"])
@jwt_required()
def cadastrar_receita():
    usuario_id = uuid.UUID(get_jwt_identity())
    data = request.get_json() or {}
    for campo in ["condominio_id", "descricao", "valor", "data_recebimento"]:
        if not data.get(campo):
            return jsonify({"erro": f"O campo '{campo}' é obrigatório."}), 400

    try:
        condo_uuid = uuid.UUID(data["condominio_id"])
        cat_uuid = uuid.UUID(data["categoria_id"]) if data.get("categoria_id") else None
        valor = Decimal(str(data["valor"]))
        data_rec = datetime.strptime(data["data_recebimento"], "%Y-%m-%d").date()

        receita = FinanceiroService.cadastrar_receita(
            condominio_id=condo_uuid,
            categoria_id=cat_uuid,
            descricao=data["descricao"],
            valor=valor,
            data_recebimento=data_rec,
            usuario_id=usuario_id
        )

        return jsonify({
            "id": str(receita.id),
            "descricao": receita.descricao,
            "valor": float(receita.valor),
            "data_recebimento": receita.data_recebimento.isoformat(),
            "mensagem": "Saldo adicionado ao caixa com sucesso!"
        }), 201

    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except (ValueError, TypeError) as e:
        return jsonify({"erro": str(e)}), 400


@financeiro_bp.route("/<condominio_id>/receitas", methods=["GET"])
@jwt_required()
def listar_receitas(condominio_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        condo_uuid = uuid.UUID(condominio_id)
    except ValueError:
        return jsonify({"erro": "ID do condomínio inválido."}), 400

    mes = request.args.get("mes", type=int)
    ano = request.args.get("ano", type=int)

    try:
        receitas = FinanceiroService.listar_receitas(
            condominio_id=condo_uuid,
            mes=mes,
            ano=ano,
            usuario_id=usuario_id
        )
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403

    return jsonify([{
        "id": str(r.id),
        "condominio_id": str(r.condominio_id),
        "categoria_id": str(r.categoria_id) if r.categoria_id else None,
        "categoria_nome": r.categoria.nome if r.categoria else "Entrada Geral",
        "descricao": r.descricao,
        "valor": float(r.valor),
        "data_recebimento": r.data_recebimento.isoformat()
    } for r in receitas]), 200


def _extrair_periodo_args():
    data_inicio_str = request.args.get("data_inicio")
    data_fim_str = request.args.get("data_fim")
    data_inicio = None
    data_fim = None

    try:
        if data_inicio_str:
            data_inicio = datetime.strptime(data_inicio_str, "%Y-%m-%d").date()
        if data_fim_str:
            data_fim = datetime.strptime(data_fim_str, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("Formato de data inválido. Use AAAA-MM-DD.")

    return data_inicio, data_fim


@financeiro_bp.route("/<condominio_id>/relatorios/fluxo", methods=["GET"])
@jwt_required()
def relatorio_fluxo(condominio_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        condo_uuid = uuid.UUID(condominio_id)
    except ValueError:
        return jsonify({"erro": "ID do condomínio inválido."}), 400

    try:
        data_inicio, data_fim = _extrair_periodo_args()
        resultado = FinanceiroService.obter_relatorio_fluxo(
            condominio_id=condo_uuid,
            data_inicio=data_inicio,
            data_fim=data_fim,
            usuario_id=usuario_id
        )
        return jsonify(resultado), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        status_code = 404 if "não encontrado" in str(e).lower() else 400
        return jsonify({"erro": str(e)}), status_code


@financeiro_bp.route("/<condominio_id>/relatorios/categorias", methods=["GET"])
@jwt_required()
def relatorio_categorias(condominio_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        condo_uuid = uuid.UUID(condominio_id)
    except ValueError:
        return jsonify({"erro": "ID do condomínio inválido."}), 400

    try:
        data_inicio, data_fim = _extrair_periodo_args()
        resultado = FinanceiroService.obter_relatorio_categorias(
            condominio_id=condo_uuid,
            data_inicio=data_inicio,
            data_fim=data_fim,
            usuario_id=usuario_id
        )
        return jsonify(resultado), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        status_code = 404 if "não encontrado" in str(e).lower() else 400
        return jsonify({"erro": str(e)}), status_code


@financeiro_bp.route("/<condominio_id>/relatorios/inadimplencia", methods=["GET"])
@jwt_required()
def relatorio_inadimplencia(condominio_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        condo_uuid = uuid.UUID(condominio_id)
    except ValueError:
        return jsonify({"erro": "ID do condomínio inválido."}), 400

    try:
        data_inicio, data_fim = _extrair_periodo_args()
        resultado = FinanceiroService.obter_relatorio_inadimplencia(
            condominio_id=condo_uuid,
            data_inicio=data_inicio,
            data_fim=data_fim,
            usuario_id=usuario_id
        )
        return jsonify(resultado), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        status_code = 404 if "não encontrado" in str(e).lower() else 400
        return jsonify({"erro": str(e)}), status_code

