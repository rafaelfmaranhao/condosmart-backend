import uuid
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.condominio_service import CondominioService
from app.services.dashboard_service import DashboardService

condominio_bp = Blueprint("condominios", __name__)


@condominio_bp.route("/listar", methods=["GET"])
@jwt_required()
def listar():
    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)

    condominios = CondominioService.listar(usuario_id)
    return jsonify([{
        "id": str(c.id),
        "nome": c.nome,
        "endereco": c.endereco,
        "cnpj": c.cnpj
    } for c in condominios]), 200

@condominio_bp.route("/cadastrar", methods=["POST"])
@jwt_required()
def cadastrar():
    data = request.get_json() or {}
    if not data.get("nome") or not data.get("endereco"):
        return jsonify({"erro": "Nome e endereço são obrigatórios."}), 400

    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)

    try:
        condominio = CondominioService.cadastrar(
            usuario_id=usuario_id,
            nome=data["nome"],
            endereco=data["endereco"],
            cnpj=data.get("cnpj")
        )
        return jsonify({
            "id": str(condominio.id),
            "nome": condominio.nome,
            "endereco": condominio.endereco,
            "cnpj": condominio.cnpj
        }), 201
    except ValueError as e:
        return jsonify({"erro": str(e)}), 409


@condominio_bp.route("/<condominio_id>/dashboard", methods=["GET"])
@jwt_required()
def dashboard(condominio_id):
    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)

    try:
        cond_uuid = uuid.UUID(condominio_id)
    except ValueError:
        return jsonify({"erro": "ID do condomínio inválido."}), 400

    try:
        resumo = DashboardService.obter_resumo(cond_uuid, usuario_id)
        return jsonify(resumo), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 404
