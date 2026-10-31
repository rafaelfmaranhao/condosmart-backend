import uuid
from datetime import date, time
from decimal import Decimal
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.reserva_service import ReservaService
from app.utils.data_hora import parse_iso_para_utc

reserva_bp = Blueprint("reservas", __name__)


def _serializar_espaco(e):
    return {
        "id": str(e.id),
        "condominio_id": str(e.condominio_id),
        "nome": e.nome,
        "descricao": e.descricao,
        "capacidade": e.capacidade,
        "valor_taxa": float(e.valor_taxa) if e.valor_taxa is not None else 0.0,
        "requer_aprovacao": bool(e.requer_aprovacao),
        "horario_abertura": e.horario_abertura.strftime("%H:%M") if e.horario_abertura else "08:00",
        "horario_fechamento": e.horario_fechamento.strftime("%H:%M") if e.horario_fechamento else "22:00",
        "ativo": bool(e.ativo),
    }


def _serializar_reserva(r):
    bloco_nome = r.unidade.bloco.nome if (r.unidade and r.unidade.bloco) else "N/A"
    unidade_numero = r.unidade.numero if r.unidade else "N/A"
    return {
        "id": str(r.id),
        "espaco_id": str(r.espaco_id),
        "espaco_nome": r.espaco.nome if r.espaco else "Espaço",
        "unidade_id": str(r.unidade_id),
        "unidade": unidade_numero,
        "bloco": bloco_nome,
        "usuario_id": str(r.usuario_id),
        "morador_nome": r.usuario.nome if r.usuario else "Morador",
        "inicio": r.inicio_utc.isoformat() if r.inicio_utc else None,
        "fim": r.fim_utc.isoformat() if r.fim_utc else None,
        "status": r.status,
        "motivo_recusa": r.motivo_recusa,
        "cobranca_id": str(r.cobranca_id) if r.cobranca_id else None,
        "criado_em": r.criado_em.isoformat() if r.criado_em else None,
    }


@reserva_bp.route("/condominio/<condominio_id>/espacos", methods=["GET"])
@jwt_required()
def listar_espacos(condominio_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        condo_uuid = uuid.UUID(condominio_id)
    except ValueError:
        return jsonify({"erro": "ID do condomínio inválido."}), 400

    apenas_ativos_param = request.args.get("apenas_ativos", "true").lower()
    apenas_ativos = apenas_ativos_param != "false"

    try:
        espacos = ReservaService.listar_espacos(
            condominio_id=condo_uuid,
            usuario_id=usuario_id,
            apenas_ativos=apenas_ativos,
        )
        return jsonify([_serializar_espaco(e) for e in espacos]), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400


@reserva_bp.route("/condominio/<condominio_id>/espacos", methods=["POST"])
@jwt_required()
def criar_espaco(condominio_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        condo_uuid = uuid.UUID(condominio_id)
    except ValueError:
        return jsonify({"erro": "ID do condomínio inválido."}), 400

    dados = request.get_json() or {}
    nome = dados.get("nome")
    if not nome:
        return jsonify({"erro": "O campo 'nome' é obrigatório."}), 400

    try:
        valor_taxa = Decimal(str(dados.get("valor_taxa", "0.00")))
        capacidade = int(dados["capacidade"]) if dados.get("capacidade") is not None else None
        requer_aprovacao = bool(dados.get("requer_aprovacao", True))
        abertura = time.fromisoformat(dados["horario_abertura"]) if dados.get("horario_abertura") else time(8, 0)
        fechamento = time.fromisoformat(dados["horario_fechamento"]) if dados.get("horario_fechamento") else time(22, 0)

        espaco = ReservaService.criar_espaco(
            condominio_id=condo_uuid,
            usuario_id=usuario_id,
            nome=nome,
            descricao=dados.get("descricao"),
            capacidade=capacidade,
            valor_taxa=valor_taxa,
            requer_aprovacao=requer_aprovacao,
            horario_abertura=abertura,
            horario_fechamento=fechamento,
        )
        return jsonify({
            **_serializar_espaco(espaco),
            "mensagem": "Espaço comum cadastrado com sucesso!",
        }), 201
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except (ValueError, TypeError) as e:
        return jsonify({"erro": str(e)}), 400


@reserva_bp.route("/espacos/<espaco_id>", methods=["PUT"])
@jwt_required()
def atualizar_espaco(espaco_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        espaco_uuid = uuid.UUID(espaco_id)
    except ValueError:
        return jsonify({"erro": "ID do espaço inválido."}), 400

    dados = request.get_json() or {}
    try:
        valor_taxa = Decimal(str(dados["valor_taxa"])) if "valor_taxa" in dados and dados["valor_taxa"] is not None else None
        capacidade = int(dados["capacidade"]) if "capacidade" in dados and dados["capacidade"] is not None else None
        abertura = time.fromisoformat(dados["horario_abertura"]) if dados.get("horario_abertura") else None
        fechamento = time.fromisoformat(dados["horario_fechamento"]) if dados.get("horario_fechamento") else None

        espaco = ReservaService.atualizar_espaco(
            espaco_id=espaco_uuid,
            usuario_id=usuario_id,
            nome=dados.get("nome"),
            descricao=dados.get("descricao"),
            capacidade=capacidade,
            valor_taxa=valor_taxa,
            requer_aprovacao=dados.get("requer_aprovacao"),
            horario_abertura=abertura,
            horario_fechamento=fechamento,
            ativo=dados.get("ativo"),
        )
        return jsonify({
            **_serializar_espaco(espaco),
            "mensagem": "Espaço comum atualizado com sucesso!",
        }), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except (ValueError, TypeError) as e:
        return jsonify({"erro": str(e)}), 400


@reserva_bp.route("/espacos/<espaco_id>", methods=["DELETE"])
@jwt_required()
def desativar_espaco(espaco_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        espaco_uuid = uuid.UUID(espaco_id)
    except ValueError:
        return jsonify({"erro": "ID do espaço inválido."}), 400

    try:
        espaco = ReservaService.desativar_espaco(espaco_id=espaco_uuid, usuario_id=usuario_id)
        return jsonify({
            "id": str(espaco.id),
            "ativo": espaco.ativo,
            "mensagem": "Espaço comum desativado com sucesso!",
        }), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 404


@reserva_bp.route("/condominio/<condominio_id>", methods=["GET"])
@jwt_required()
def listar_reservas(condominio_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        condo_uuid = uuid.UUID(condominio_id)
    except ValueError:
        return jsonify({"erro": "ID do condomínio inválido."}), 400

    status = request.args.get("status")
    espaco_id_raw = request.args.get("espaco_id")
    data_raw = request.args.get("data")

    try:
        espaco_uuid = uuid.UUID(espaco_id_raw) if espaco_id_raw else None
        data_filtro = date.fromisoformat(data_raw) if data_raw else None

        reservas = ReservaService.listar_reservas(
            condominio_id=condo_uuid,
            usuario_id=usuario_id,
            status=status,
            data_filtro=data_filtro,
            espaco_id=espaco_uuid,
        )
        return jsonify([_serializar_reserva(r) for r in reservas]), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400


@reserva_bp.route("", methods=["POST"])
@reserva_bp.route("/", methods=["POST"])
@jwt_required()
def criar_reserva():
    usuario_id = uuid.UUID(get_jwt_identity())
    dados = request.get_json() or {}

    for campo in ["espaco_id", "unidade_id", "inicio", "fim"]:
        if not dados.get(campo):
            return jsonify({"erro": f"O campo '{campo}' é obrigatório."}), 400

    try:
        espaco_uuid = uuid.UUID(dados["espaco_id"])
        unidade_uuid = uuid.UUID(dados["unidade_id"])
        inicio_dt = parse_iso_para_utc(dados["inicio"])
        fim_dt = parse_iso_para_utc(dados["fim"])

        reserva = ReservaService.criar_reserva(
            espaco_id=espaco_uuid,
            unidade_id=unidade_uuid,
            usuario_id=usuario_id,
            inicio=inicio_dt,
            fim=fim_dt,
        )
        return jsonify({
            **_serializar_reserva(reserva),
            "mensagem": (
                "Reserva confirmada com sucesso!"
                if reserva.status == "aprovada"
                else "Solicitação de reserva enviada para aprovação do síndico."
            ),
        }), 201
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except (ValueError, TypeError) as e:
        return jsonify({"erro": str(e)}), 400


@reserva_bp.route("/<reserva_id>/aprovar", methods=["PATCH"])
@jwt_required()
def aprovar_reserva(reserva_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        reserva_uuid = uuid.UUID(reserva_id)
    except ValueError:
        return jsonify({"erro": "ID de reserva inválido."}), 400

    try:
        reserva = ReservaService.aprovar_reserva(reserva_id=reserva_uuid, usuario_id=usuario_id)
        return jsonify({
            **_serializar_reserva(reserva),
            "mensagem": "Reserva aprovada com sucesso!",
        }), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400


@reserva_bp.route("/<reserva_id>/recusar", methods=["PATCH"])
@jwt_required()
def recusar_reserva(reserva_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        reserva_uuid = uuid.UUID(reserva_id)
    except ValueError:
        return jsonify({"erro": "ID de reserva inválido."}), 400

    dados = request.get_json(silent=True) or {}
    motivo = dados.get("motivo_recusa")

    try:
        reserva = ReservaService.recusar_reserva(
            reserva_id=reserva_uuid,
            usuario_id=usuario_id,
            motivo_recusa=motivo,
        )
        return jsonify({
            **_serializar_reserva(reserva),
            "mensagem": "Reserva recusada.",
        }), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400


@reserva_bp.route("/<reserva_id>/cancelar", methods=["PATCH"])
@jwt_required()
def cancelar_reserva(reserva_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        reserva_uuid = uuid.UUID(reserva_id)
    except ValueError:
        return jsonify({"erro": "ID de reserva inválido."}), 400

    try:
        reserva = ReservaService.cancelar_reserva(reserva_id=reserva_uuid, usuario_id=usuario_id)
        return jsonify({
            **_serializar_reserva(reserva),
            "mensagem": "Reserva cancelada com sucesso.",
        }), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400
