from uuid import UUID
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from app.services.cobranca_particular_service import CobrancaParticularService, ConflitoCobrancaError

particulares_bp = Blueprint("cobrancas_particulares", __name__, url_prefix="/cobrancas-particulares")

def _dados_cobranca():
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        raise ValueError("Envie os dados da cobrança.")
    return dados


@particulares_bp.route("/responsaveis/<uuid:vinculo_id>", methods=["GET"])
@jwt_required()
def responsaveis(vinculo_id):
    usuario_id = UUID(get_jwt_identity())
    try:
        opcoes = CobrancaParticularService.listar_responsaveis(usuario_id, vinculo_id)
        return jsonify(opcoes), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403


@particulares_bp.route("", methods=["GET"])
@jwt_required()
def listar():
    usuario_id = UUID(get_jwt_identity())
    try:
        cobrancas = CobrancaParticularService.listar(usuario_id, request.args.get("vinculo_id"))
        return jsonify(cobrancas), 200
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400


@particulares_bp.route("", methods=["POST"])
@jwt_required()
def criar():
    usuario_id = UUID(get_jwt_identity())
    try:
        cobranca = CobrancaParticularService.criar(usuario_id, _dados_cobranca())
        return jsonify(cobranca), 201
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ConflitoCobrancaError as e:
        return jsonify({"erro": str(e)}), 409


@particulares_bp.route("/<uuid:cobranca_id>/baixa", methods=["POST"])
@jwt_required()
def baixar(cobranca_id):
    usuario_id = UUID(get_jwt_identity())
    try:
        CobrancaParticularService.finalizar(usuario_id, cobranca_id, _dados_cobranca())
        return "", 204
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400
    except LookupError as e:
        return jsonify({"erro": str(e)}), 404
    except ConflitoCobrancaError as e:
        return jsonify({"erro": str(e)}), 409


@particulares_bp.route("/<uuid:cobranca_id>/cancelamento", methods=["POST"])
@jwt_required()
def cancelar(cobranca_id):
    usuario_id = UUID(get_jwt_identity())
    try:
        CobrancaParticularService.finalizar(usuario_id, cobranca_id, _dados_cobranca(), cancelar=True)
        return "", 204
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400
    except LookupError as e:
        return jsonify({"erro": str(e)}), 404
    except ConflitoCobrancaError as e:
        return jsonify({"erro": str(e)}), 409
