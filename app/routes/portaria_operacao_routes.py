import uuid
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.portaria_operacao_service import PortariaOperacaoService

portaria_operacao_dp = Blueprint("portaria_operacao", __name__, url_prefix="/condominio")


@portaria_operacao_dp.route("/<condominio_id>/portaria/unidades", methods=["GET"])
@jwt_required()
def listar_unidades_portaria(condominio_id):
    try:
        unidades = PortariaOperacaoService.listar_unidades_portaria(
            uuid.UUID(condominio_id), uuid.UUID(get_jwt_identity())
        )
        return jsonify(unidades), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400


@portaria_operacao_dp.route("/<condominio_id>/acessos/recentes", methods=["GET"])
@jwt_required()
def obter_acessos_recentes(condominio_id):
    try:
        acessos = PortariaOperacaoService.listar_ultimos_acessos(
            uuid.UUID(condominio_id), uuid.UUID(get_jwt_identity())
        )
        return jsonify(acessos), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError:
        return jsonify({"erro": "ID de condomínio inválido."}), 400


@portaria_operacao_dp.route("/<condominio_id>/acessos", methods=["POST"])
@jwt_required()
def criar_acesso(condominio_id):
    try:
        res = PortariaOperacaoService.registrar_entrada(
            uuid.UUID(condominio_id),
            uuid.UUID(get_jwt_identity()),
            request.get_json() or {},
        )
        return jsonify(res), 201
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400


@portaria_operacao_dp.route("/<condominio_id>/acessos/<acesso_id>/saida", methods=["PATCH"])
@jwt_required()
def finalizar_acesso(condominio_id, acesso_id):
    try:
        res = PortariaOperacaoService.registrar_saida(
            uuid.UUID(condominio_id),
            uuid.UUID(get_jwt_identity()),
            uuid.UUID(acesso_id),
        )
        return jsonify(res), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400


@portaria_operacao_dp.route("/<condominio_id>/encomendas/pendentes", methods=["GET"])
@jwt_required()
def obter_encomendas_pendentes(condominio_id):
    try:
        encomendas = PortariaOperacaoService.listar_encomendas_pendentes(
            uuid.UUID(condominio_id), uuid.UUID(get_jwt_identity())
        )
        return jsonify(encomendas), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError:
        return jsonify({"erro": "ID de condomínio inválido."}), 400


@portaria_operacao_dp.route("/<condominio_id>/encomendas", methods=["POST"])
@jwt_required()
def criar_encomenda(condominio_id):
    try:
        res = PortariaOperacaoService.registrar_encomenda(
            uuid.UUID(condominio_id),
            uuid.UUID(get_jwt_identity()),
            request.get_json() or {},
        )
        return jsonify(res), 201
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400


@portaria_operacao_dp.route("/<condominio_id>/encomendas/<encomenda_id>/entregar", methods=["PATCH"])
@jwt_required()
def entregar_encomenda(condominio_id, encomenda_id):
    data = request.get_json(silent=True) or {}
    try:
        res = PortariaOperacaoService.registrar_entrega_encomenda(
            uuid.UUID(condominio_id),
            uuid.UUID(get_jwt_identity()),
            uuid.UUID(encomenda_id),
            retirado_por=data.get("retirado_por"),
        )
        return jsonify(res), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400

@portaria_operacao_dp.route("/<condominio_id>/minhas-encomendas", methods=["GET"])
@jwt_required()
def listar_minhas_encomendas(condominio_id):
    try:
        encomendas = PortariaOperacaoService.listar_encomendas_morador(
            uuid.UUID(condominio_id), uuid.UUID(get_jwt_identity())
        )
        return jsonify(encomendas), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400