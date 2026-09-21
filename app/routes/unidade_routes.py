import uuid
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.unidade_service import UnidadeService

unidade_bp = Blueprint("unidades", __name__)


@unidade_bp.route("/<condominio_id>/estrutura", methods=["GET"])
@jwt_required()
def obter_estrutura(condominio_id):
    try:
        cond_uuid = uuid.UUID(condominio_id)
    except ValueError:
        return jsonify({"erro": "ID do condomínio inválido."}), 400

    estrutura = UnidadeService.obter_estrutura(cond_uuid)
    return jsonify(estrutura), 200


@unidade_bp.route("/<condominio_id>/blocos", methods=["POST"])
@jwt_required()
def criar_bloco(condominio_id):
    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)

    try:
        cond_uuid = uuid.UUID(condominio_id)
    except ValueError:
        return jsonify({"erro": "ID do condomínio inválido."}), 400

    data = request.get_json() or {}
    nome = data.get("nome")
    if not nome:
        return jsonify({"erro": "O nome do bloco é obrigatório."}), 400

    try:
        bloco = UnidadeService.criar_bloco(usuario_id, cond_uuid, nome)
        return jsonify({
            "id": str(bloco.id),
            "nome": bloco.nome,
        }), 201
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 409


@unidade_bp.route("/<condominio_id>/blocos/<bloco_id>/unidades", methods=["POST"])
@jwt_required()
def criar_unidade(condominio_id, bloco_id):
    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)

    try:
        cond_uuid = uuid.UUID(condominio_id)
        bloco_uuid = uuid.UUID(bloco_id)
    except ValueError:
        return jsonify({"erro": "ID inválido."}), 400

    data = request.get_json() or {}
    numero = data.get("numero")
    if not numero:
        return jsonify({"erro": "O número da unidade é obrigatório."}), 400

    try:
        unidade = UnidadeService.criar_unidade(usuario_id, cond_uuid, bloco_uuid, numero)
        return jsonify({
            "id": str(unidade.id),
            "numero": unidade.numero,
            "bloco_id": str(unidade.bloco_id),
        }), 201
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 409


@unidade_bp.route("/<condominio_id>/unidades/<unidade_id>/moradores", methods=["POST"])
@jwt_required()
def vincular_morador(condominio_id, unidade_id):
    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)

    try:
        cond_uuid = uuid.UUID(condominio_id)
        unid_uuid = uuid.UUID(unidade_id)
    except ValueError:
        return jsonify({"erro": "ID inválido."}), 400

    data = request.get_json() or {}
    email = data.get("email")
    tipo_vinculo = data.get("tipo_vinculo")

    if not email or not tipo_vinculo:
        return jsonify({"erro": "Email e tipo de vínculo são obrigatórios."}), 400

    tipos_validos = ["proprietario", "morador", "inquilino"]
    if tipo_vinculo not in tipos_validos:
        return jsonify({"erro": f"Tipo de vínculo inválido. Use: {', '.join(tipos_validos)}"}), 400

    try:
        vinculo = UnidadeService.vincular_morador(
            usuario_id=usuario_id,
            condominio_id=cond_uuid,
            unidade_id=unid_uuid,
            email=email,
            tipo_vinculo=tipo_vinculo,
            nome=data.get("nome"),
        )
        return jsonify({
            "vinculo_id": str(vinculo.id),
            "usuario_id": str(vinculo.usuario_id),
            "unidade_id": str(vinculo.unidade_id),
            "tipo_vinculo": vinculo.tipo_vinculo,
        }), 201
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400


@unidade_bp.route("/<condominio_id>/vinculos/<vinculo_id>", methods=["DELETE"])
@jwt_required()
def remover_vinculo(condominio_id, vinculo_id):
    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)

    try:
        cond_uuid = uuid.UUID(condominio_id)
        vinc_uuid = uuid.UUID(vinculo_id)
    except ValueError:
        return jsonify({"erro": "ID inválido."}), 400

    try:
        UnidadeService.remover_vinculo(usuario_id, cond_uuid, vinc_uuid)
        return jsonify({"mensagem": "Vínculo removido com sucesso."}), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 404
