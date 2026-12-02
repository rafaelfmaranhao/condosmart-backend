import uuid
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.assistente_service import AssistenteService

assistente_dp = Blueprint('assistente', __name__)

@assistente_dp.route('/<condominio_id>/assistente/chat', methods=['POST'])
@jwt_required()
def conversar_assistente(condominio_id:str):
    try:
        cond_uuid = uuid.UUID(condominio_id)
        user_uuid = uuid.UUID(get_jwt_identity())
    except ValueError:
        return jsonify({'erro': 'Identificador inválido.'}), 400
    dados = request.get_json(silent=True) or {}
    mensagem = dados.get('mensagem', '')
    historico = dados.get('historico', [])

    try:
        resposta = AssistenteService.responder_mensagem(
            condominio_id=cond_uuid,
            usuario_id=user_uuid,
            mensagem=mensagem,
            historico=historico
        )
        return jsonify({'resposta': resposta}), 200
    except PermissionError as e:
        return jsonify({'erro': str(e)}), 403
    except ValueError as e:
        return jsonify({'erro': str(e)}), 400
    except Exception:
        return jsonify({"erro": "Não foi possível consultar o assistente no momento. Tente novamente."}), 500
