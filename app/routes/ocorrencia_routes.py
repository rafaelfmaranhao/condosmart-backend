import uuid
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.ocorrencia_service import OcorrenciaService
ocorrencia_bp = Blueprint('ocorrencias',__name__)

def _serializar_ocorrencia(o):
    bloco_nome = o.unidade.bloco.nome if (o.unidade and o.unidade.bloco) else None
    unidade_numero = o.unidade.numero if o.unidade else None
    return{
        'id': str(o.id),
        "condominio_id": str(o.condominio_id),
        "unidade_id": str(o.unidade_id) if o.unidade_id else None,
        "unidade": unidade_numero,
        "bloco": bloco_nome,
        "usuario_id": str(o.usuario_id),
        "autor_nome": o.usuario.nome if o.usuario else "Morador",
        "titulo": o.titulo,
        "categoria": o.categoria,
        "descricao": o.descricao,
        "status": o.status,
        "resposta_sindico": o.resposta_sindico,
        "respondido_em": o.respondido_em_utc.isoformat() if o.respondido_em_utc else None,
        "criado_em": o.criado_em_utc.isoformat() if o.criado_em_utc else None,
    }

@ocorrencia_bp.route('/<condominio_id>/ocorrencias', methods=['GET'])
@jwt_required()
def listar_ocorrencias(condominio_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        condo_uuid = uuid.UUID(condominio_id)
    except ValueError:
        return jsonify({'error':'ID do condomínio inválido;'}),400
    apenas_minhas = request.args.get("minhas", 'false').lower() == 'true'
    status = request.args.get("status")

    try:
        ocorrencias = OcorrenciaService.listar_ocorrencias(
            condominio_id=condo_uuid,
            usuario_id=usuario_id,
            apenas_minhas=apenas_minhas,
            status=status,
        )
        return jsonify([_serializar_ocorrencia(o) for o in ocorrencias]), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400

@ocorrencia_bp.route("/<condominio_id>/ocorrencias", methods=["POST"])
@jwt_required()
def criar_ocorrencia(condominio_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        condo_uuid = uuid.UUID(condominio_id)
    except ValueError:
        return jsonify({"erro": "ID do condomínio inválido."}), 400

    dados = request.get_json() or {}
    titulo = dados.get("titulo")
    descricao = dados.get("descricao")
    if not titulo or not descricao:
        return jsonify({"erro": "Os campos 'titulo' e 'descricao' são obrigatórios."}), 400

    unidade_uuid = None
    if dados.get("unidade_id"):
        try:
            unidade_uuid = uuid.UUID(str(dados["unidade_id"]))
        except ValueError:
            return jsonify({"erro": "ID da unidade inválido."}), 400

    try:
        ocorrencia = OcorrenciaService.criar_ocorrencia(
            condominio_id=condo_uuid,
            usuario_id=usuario_id,
            titulo=titulo,
            descricao=descricao,
            categoria=dados.get("categoria", "geral"),
            unidade_id=unidade_uuid,
        )
        return jsonify({
            **_serializar_ocorrencia(ocorrencia),
            "mensagem": "Reclamação registrada com sucesso!",
        }), 201
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400


@ocorrencia_bp.route("/ocorrencias/<ocorrencia_id>/responder", methods=["PATCH"])
@jwt_required()
def responder_ocorrencia(ocorrencia_id):
    usuario_id = uuid.UUID(get_jwt_identity())
    try:
        ocorrencia_uuid = uuid.UUID(ocorrencia_id)
    except ValueError:
        return jsonify({"erro": "ID da ocorrência inválido."}), 400

    dados = request.get_json() or {}
    status = dados.get("status")
    if not status:
        return jsonify({"erro": "O campo 'status' é obrigatório."}), 400

    try:
        ocorrencia = OcorrenciaService.responder_ocorrencia(
            ocorrencia_id=ocorrencia_uuid,
            usuario_id=usuario_id,
            status=status,
            resposta_sindico=dados.get("resposta_sindico"),
        )
        return jsonify({
            **_serializar_ocorrencia(ocorrencia),
            "mensagem": "Ocorrência atualizada com sucesso!",
        }), 200
    except PermissionError as e:
        return jsonify({"erro": str(e)}), 403
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400