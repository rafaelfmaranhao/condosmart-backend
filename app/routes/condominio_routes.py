from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from app.services.condominio_service import CondominioService

condominio_bp = Blueprint("condominios", __name__)

@condominio_bp.route("/listar", methods=["GET"])
@jwt_required()
def listar():
    condominios = CondominioService.listar()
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

    condominio = CondominioService.cadastrar(
        nome=data["nome"],
        endereco=data["endereco"],
        cnpj=data.get("cnpj")
    )
    return jsonify({
        "id": str(condominio.id),
        "nome": condominio.nome,
        "endereco": condominio.endereco
    }), 201
