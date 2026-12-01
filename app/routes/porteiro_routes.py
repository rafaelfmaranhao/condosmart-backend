import uuid
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.porteiro_service import PorteiroService

porteiro_bp = Blueprint("porteiro", __name__, url_prefix="/condominio")

@porteiro_bp.route("/<condominio_id>/porteiros", methods=["GET"])
@jwt_required()
def listar_porteiros(condominio_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        cond_uuid = uuid.UUID(condominio_id)
        porteiros = PorteiroService.listar_porteiros(usuario_id, cond_uuid)
        return jsonify(porteiros), 200
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403

@porteiro_bp.route("/<condominio_id>/porteiros", methods=["POST"])
@jwt_required()
def cadastrar_porteiro(condominio_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    data = request.get_json() or {}

    nome = data.get("nome")
    email = data.get("email")

    if not nome or not email:
        return jsonify({"erro": "Nome e e-mail são obrigatórios."}), 400

    try:
        cond_uuid = uuid.UUID(condominio_id)
        vinculo = PorteiroService.cadastrar_porteiro(usuario_id, cond_uuid, email, nome)
        return jsonify({
            "mensagem": "Porteiro cadastrado com sucesso!",
            "vinculo_id": str(vinculo.id)
        }), 201
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403