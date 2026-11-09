import uuid
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.portaria_operacao_service import PortariaOperacaoService

portaria_operacao_dp = Blueprint('portaria_operacao', __name__, url_prefix='/condominio')

@portaria_operacao_dp.route('/<condominio_id>/acessos/recentes', methods=['GET'])
@jwt_required()
def obter_acessos_recentes(condominio_id):
    try:
        cond_uuid = uuid.UUID(condominio_id)
        acessos = PortariaOperacaoService.listar_ultimos_acessos(cond_uuid, uuid.UUID(get_jwt_identity()))
        return jsonify(acessos), 200
    except PermissionError as e:
        return jsonify({'erro': str(e)}), 403
    except ValueError:
        return jsonify({'erro': 'ID de condomínio invalido.'}), 400

@portaria_operacao_dp.route("/<condominio_id>/encomendas/pendentes", methods=["GET"])
@jwt_required()
def obter_ecomentas_pendentes(condominio_id):
    try:
        cond_uuid = uuid.UUID(condominio_id)
        encomendas = PortariaOperacaoService.listar_encomendas_pendentes(cond_uuid, uuid.UUID(get_jwt_identity()))
        return jsonify(encomendas), 200
    except PermissionError as e:
        return jsonify({'erro': str(e)}), 403
    except ValueError:
        return jsonify({'erro': 'ID de condomínio inválido.'}), 400
