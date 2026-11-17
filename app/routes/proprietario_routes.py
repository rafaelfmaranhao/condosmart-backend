import uuid
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.proprietario_service import ProprietarioService

proprietario_bp = Blueprint("proprietario", __name__, url_prefix="/proprietario")


@proprietario_bp.route("/<uuid:condominio_id>/painel", methods=["GET"])
@jwt_required()
def painel(condominio_id):
    try:
        unidade = request.args.get("unidade_id")
        unidade_id = uuid.UUID(unidade) if unidade else None

        def inteiro(nome, minimo, maximo):
            raw = request.args.get(nome)
            if raw is None:
                return None
            valor = int(raw)
            if not minimo <= valor <= maximo:
                raise ValueError(f"{nome} fora do intervalo permitido.")
            return valor

        mes, ano = inteiro("mes", 1, 12), inteiro("ano", 1900, 9999)
        pagina = inteiro("pagina", 1, 100000) or 1

        status = request.args.get("status", "todos")
        if status not in ("todos", "pendente", "atrasado", "pago", "cancelado"):
            raise ValueError("Situação de cobrança inválida.")

        return jsonify(
            ProprietarioService.consultar(
                uuid.UUID(get_jwt_identity()),
                condominio_id,
                unidade_id,
                mes,
                ano,
                status,
                pagina,
            )
        ), 200
    except PermissionError as exc:
        return jsonify({"erro": str(exc)}), 403
    except (ValueError, TypeError):
        return jsonify(
            {"erro": "Filtros inválidos. Confira unidade, mês, ano, situação e página."}
        ), 400
