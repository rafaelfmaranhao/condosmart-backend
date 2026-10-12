import uuid
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.aviso_service import AvisoService

aviso_bp = Blueprint("avisos", __name__)

@aviso_bp.route("/cadastrar", methods=['POST'])
@jwt_required()
def cadastrar():
    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)
    dados = request.get_json()

    titulo = dados.get('titulo')
    conteudo = dados.get('conteudo')
    condominio_id_raw = dados.get('condominio_id')
    prioridade = dados.get('prioridade', 'normal')

    if not titulo or not conteudo or not condominio_id_raw:
        return jsonify({'erro': 'Título, conteúdo e condominio são obrigatórios.'})
    try:
        condominio_id = uuid.UUID(condominio_id_raw)
        aviso = AvisoService.criar(condominio_id, usuario_id, titulo, conteudo, prioridade)
        return jsonify({
            'id': str(aviso.id),
            'titulo': aviso.titulo,
            'conteudo': aviso.conteudo,
            'prioridade': aviso.prioridade,
            'criado_em': aviso.criado_em.isoformat()
        }), 201
    except Exception as e:
        return jsonify({'erro': str(e)}), 400

@aviso_bp.route("/listar/<condominio_id>", methods=["GET"])
@jwt_required()
def listar(condominio_id):
    try:
        condo_uuid = uuid.UUID(condominio_id)
        avisos = AvisoService.listar(condo_uuid)
        
        return jsonify([{
            "id": str(a.id),
            "titulo": a.titulo,
            "conteudo": a.conteudo,
            "prioridade": a.prioridade,
            "condominio_id": str(a.condominio_id),
            "usuario_id": str(a.usuario_id),
            "criado_em": a.criado_em.isoformat() if a.criado_em else None
        } for a in avisos]), 200
    except Exception as e:
        return jsonify({"erro": str(e)}), 400

@aviso_bp.route('/deletar/<uuid:aviso_id>', methods=["DELETE"])
@jwt_required()
def deletar_aviso(aviso_id):
    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)

    try:
        sucesso = AvisoService.deletar(aviso_id, usuario_id)
        if not sucesso:
            return jsonify({'erro': 'Aviso não encontrado.'}), 404
        return jsonify({'mensagem': 'Aviso deletado com sucesso!'}), 200
    except Exception as e:
        return jsonify({'erro': str(e)}),400

@aviso_bp.route('/editar/<uuid:aviso_id>', methods=['PUT'])
@jwt_required
def editar_aviso(aviso_id):
    dados = request.get_json()
    titulo = dados.get('titulo')
    conteudo = dados.get('conteudo')
    prioridade = dados.get('prioridade', 'normal')

    try:
        aviso_atualizado = AvisoService.atalizar(aviso_id, titulo, conteudo, prioridade)
        return jsonify({
            'id': str(aviso_atualizado.id),
            'titulo': aviso_atualizado.titulo,
            'conteudo': aviso_atualizado.conteudo,
            'prioridade': aviso_atualizado.prioridade
        }), 200
    except Exception as e:
        return jsonify({'erro': str(e)}), 400