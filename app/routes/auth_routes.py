import uuid
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.auth_service import AuthService
from app.models.usuario import Usuario
from app.extensions import db

auth_bp = Blueprint("auth", __name__)

@auth_bp.route("/cadastrar", methods=["POST"])
def cadastrar():
    data = request.get_json() or {}
    for campo in ["nome", "email", "senha"]:
        if not data.get(campo):
            return jsonify({"erro": f"O campo '{campo}' é obrigatório."}), 400

    try:
        usuario = AuthService.registrar(
            nome=data["nome"],
            email=data["email"],
            senha=data["senha"],
            telefone=data.get("telefone")
        )
        return jsonify({
            "mensagem": "Usuário criado com sucesso.",
            "usuario_id": str(usuario.id)
        }), 201
        
    except ValueError as e:
        return jsonify({"erro": str(e)}), 409

@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    if not data.get("email") or not data.get("senha"):
        return jsonify({"erro": "Email e senha são obrigatórios."}), 400

    try:
        access_token, refresh_token, usuario = AuthService.autenticar(data["email"], data["senha"])
        return jsonify({
            "access_token": access_token,
            "refresh_token": refresh_token,
            "usuario": {
                "id": str(usuario.id),
                "nome": usuario.nome,
                "email": usuario.email
            }
        }), 200

    except ValueError as e:
        return jsonify({"erro": str(e)}), 401

@auth_bp.route("/perfil", methods=["GET"])
@jwt_required()
def perfil():
    identidade_jwt = get_jwt_identity()
    usuario_uuid = uuid.UUID(identidade_jwt)
    
    usuario = db.session.get(Usuario, usuario_uuid)
    if not usuario:
        return jsonify({"erro": "Usuário não encontrado."}), 404

    return jsonify({
        "id": str(usuario.id),
        "nome": usuario.nome,
        "email": usuario.email,
        "telefone": usuario.telefone
    }), 200
