import uuid
from flask import Blueprint, request, jsonify, current_app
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

    if len(data["senha"]) < 8:
        return jsonify({"erro": "Somente permitido senha com 8 ou mais caracteres."}), 400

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


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    identidade_jwt = get_jwt_identity()
    usuario = db.session.get(Usuario, uuid.UUID(identidade_jwt))
    novo_access_token, novo_refresh_token = AuthService.emitir_tokens(usuario)

    return jsonify({
        "access_token": novo_access_token,
        "refresh_token": novo_refresh_token
    }), 200


@auth_bp.route("/perfil", methods=["GET"])
@jwt_required()
def perfil():
    try:
        return jsonify(AuthService.obter_perfil(uuid.UUID(get_jwt_identity()))), 200
    except ValueError as e:
        return jsonify({"erro": str(e)}), 404


@auth_bp.route("/recuperar-senha", methods=["POST"])
def recuperar_senha():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("email"), str) or not data["email"].strip():
        return jsonify({"erro": "Email é obrigatório."}), 400

    try:
        AuthService.recuperacao_senha(data["email"])
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Falha ao processar recuperação de senha.")
    # Same response for unknown accounts, throttling and mail failures.
    return jsonify({
        "mensagem": "Se o e-mail estiver cadastrado, você receberá um código de recuperação."
    }), 200


@auth_bp.route("/redefinir-senha", methods=["POST"])
def redefinir_senha():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"erro": "Informe um objeto JSON válido."}), 400
    for campo in ["email", "codigo", "nova_senha"]:
        if not isinstance(data.get(campo), str) or not data[campo].strip():
            return jsonify({"erro": f"O campo '{campo}' é obrigatório."}), 400

    try:
        AuthService.redefinir_senha(
            email=data["email"],
            codigo=data["codigo"],
            nova_senha=data["nova_senha"]
        )
        return jsonify({
            "mensagem": "Senha redefinida com sucesso!"
        }), 200
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400
