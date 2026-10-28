import uuid
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.aviso_service import AvisoService
from app.services.enquete_service import EnqueteService

comunicacao_bp = Blueprint("comunicacao", __name__)


@comunicacao_bp.route("/aviso/cadastrar", methods=['POST'])
@comunicacao_bp.route("/avisos/cadastrar", methods=['POST'])
@jwt_required()
def cadastrar_aviso():
    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)
    dados = request.get_json() or {}

    titulo = dados.get('titulo')
    conteudo = dados.get('conteudo')
    condominio_id_raw = dados.get('condominio_id')
    prioridade = dados.get('prioridade', 'normal')

    if not titulo or not conteudo or not condominio_id_raw:
        return jsonify({'erro': 'Título, conteúdo e condomínio são obrigatórios.'}), 400
    try:
        condominio_id = uuid.UUID(condominio_id_raw)
        aviso = AvisoService.criar(condominio_id, usuario_id, titulo, conteudo, prioridade)
        return jsonify({
            'id': str(aviso.id),
            'titulo': aviso.titulo,
            'conteudo': aviso.conteudo,
            'prioridade': aviso.prioridade,
            'criado_em': aviso.criado_em.isoformat() if aviso.criado_em else None
        }), 201
    except PermissionError as e:
        return jsonify({'erro': str(e)}), 403
    except ValueError as e:
        return jsonify({'erro': str(e)}), 400
    except Exception as e:
        return jsonify({'erro': str(e)}), 400


@comunicacao_bp.route("/aviso/listar/<condominio_id>", methods=["GET"])
@comunicacao_bp.route("/avisos/listar/<condominio_id>", methods=["GET"])
@jwt_required()
def listar_avisos(condominio_id):
    try:
        identidade_jwt = get_jwt_identity()
        usuario_id = uuid.UUID(identidade_jwt)
        condo_uuid = uuid.UUID(condominio_id)

        avisos = AvisoService.listar(condo_uuid, usuario_id=usuario_id)
        
        return jsonify([{
            "id": str(a.id),
            "titulo": a.titulo,
            "conteudo": a.conteudo,
            "prioridade": a.prioridade,
            "condominio_id": str(a.condominio_id),
            "usuario_id": str(a.usuario_id),
            "criado_em": a.criado_em.isoformat() if a.criado_em else None
        } for a in avisos]), 200
    except PermissionError as e:
        return jsonify({'erro': str(e)}), 403
    except ValueError as e:
        return jsonify({'erro': str(e)}), 400
    except Exception as e:
        return jsonify({"erro": str(e)}), 400


@comunicacao_bp.route('/aviso/deletar/<uuid:aviso_id>', methods=["DELETE"])
@comunicacao_bp.route('/avisos/deletar/<uuid:aviso_id>', methods=["DELETE"])
@jwt_required()
def deletar_aviso(aviso_id):
    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)

    try:
        sucesso = AvisoService.deletar(aviso_id, usuario_id)
        if not sucesso:
            return jsonify({'erro': 'Aviso não encontrado.'}), 404
        return jsonify({'mensagem': 'Aviso deletado com sucesso!'}), 200
    except PermissionError as e:
        return jsonify({'erro': str(e)}), 403
    except Exception as e:
        return jsonify({'erro': str(e)}), 400


@comunicacao_bp.route('/aviso/editar/<uuid:aviso_id>', methods=['PUT'])
@comunicacao_bp.route('/avisos/editar/<uuid:aviso_id>', methods=['PUT'])
@jwt_required()
def editar_aviso(aviso_id):
    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)
    dados = request.get_json() or {}
    titulo = dados.get('titulo')
    conteudo = dados.get('conteudo')
    prioridade = dados.get('prioridade', 'normal')

    try:
        aviso_atualizado = AvisoService.atualizar(aviso_id, usuario_id, titulo, conteudo, prioridade)
        return jsonify({
            'id': str(aviso_atualizado.id),
            'titulo': aviso_atualizado.titulo,
            'conteudo': aviso_atualizado.conteudo,
            'prioridade': aviso_atualizado.prioridade
        }), 200
    except PermissionError as e:
        return jsonify({'erro': str(e)}), 403
    except ValueError as e:
        return jsonify({'erro': str(e)}), 404
    except Exception as e:
        return jsonify({'erro': str(e)}), 400


@comunicacao_bp.route("/enquete/cadastrar", methods=['POST'])
@comunicacao_bp.route("/enquetes/cadastrar", methods=['POST'])
@jwt_required()
def cadastrar_enquete():
    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)
    dados = request.get_json() or {}

    pergunta = dados.get('pergunta')
    condominio_id_raw = dados.get('condominio_id')
    encerra_em_raw = dados.get('encerra_em')
    opcoes = dados.get('opcoes', [])

    if not pergunta or not condominio_id_raw or not encerra_em_raw or not opcoes:
        return jsonify({'erro': 'Pergunta, condomínio, data de encerramento e opções são obrigatórios.'}), 400
    if len(opcoes) < 2:
        return jsonify({'erro': 'A enquete precisa ter pelo menos 2 opções para ser respondida.'}), 400
    try:
        condominio_id = uuid.UUID(condominio_id_raw)
        encerra_em = datetime.fromisoformat(encerra_em_raw.replace('z', '+00:00').replace('Z', '+00:00'))

        enquete = EnqueteService.criar(
            condominio_id=condominio_id,
            usuario_id=usuario_id,
            pergunta=pergunta,
            encerra_em=encerra_em,
            opcoes_texto=opcoes
        )

        return jsonify({
            'id': str(enquete.id),
            'pergunta': enquete.pergunta,
            'encerra_em': enquete.encerra_em.isoformat(),
            'criado_em': enquete.criada_em.isoformat() if enquete.criada_em else None,
            'opcoes': [{'id': str(o.id), 'texto': o.texto} for o in enquete.opcoes]
        }), 201
    except PermissionError as e:
        return jsonify({'erro': str(e)}), 403
    except ValueError as e:
        return jsonify({'erro': str(e)}), 400
    except Exception as e:
        return jsonify({'erro': str(e)}), 400


@comunicacao_bp.route('/enquete/listar/<condominio_id>', methods=['GET'])
@comunicacao_bp.route('/enquetes/listar/<condominio_id>', methods=['GET'])
@jwt_required()
def listar_enquetes(condominio_id):
    try: 
        identidade_jwt = get_jwt_identity()
        usuario_id = uuid.UUID(identidade_jwt)
        condo_uuid = uuid.UUID(condominio_id)
        enquetes = EnqueteService.listar(condo_uuid, usuario_id=usuario_id)
        agora = datetime.now(timezone.utc)

        resultado = []
        for e in enquetes:
            meu_voto = next((str(v.opcao_id) for v in e.votos if v.usuario_id == usuario_id), None)
            total_votos = len(e.votos)
            encerra_em_dt = e.encerra_em
            if encerra_em_dt and encerra_em_dt.tzinfo is None:
                encerra_em_dt = encerra_em_dt.replace(tzinfo=timezone.utc)
            esta_encerrada = encerra_em_dt < agora if encerra_em_dt else False

            resultado.append({
                'id': str(e.id),
                'pergunta': e.pergunta,
                'condominio_id': str(e.condominio_id),
                'usuario_id': str(e.usuario_id),
                'criada_em': e.criada_em.isoformat() if e.criada_em else None,
                'encerra_em': e.encerra_em.isoformat() if e.encerra_em else None,
                'encerrada': esta_encerrada,
                'meu_voto_opcao_id': meu_voto,
                'ja_votei': meu_voto is not None,
                'total_votos_enquetes': total_votos,
                'opcoes': [{
                    'id': str(o.id), 
                    'texto': o.texto,
                    'total_votos': len(o.votos),
                    'percentual': round((len(o.votos) / total_votos * 100), 1) if total_votos > 0 else 0
                } for o in e.opcoes]
            })

        return jsonify(resultado), 200
    except PermissionError as e:
        return jsonify({'erro': str(e)}), 403
    except ValueError as e:
        return jsonify({'erro': str(e)}), 400
    except Exception as e:
        return jsonify({'erro': str(e)}), 400


@comunicacao_bp.route('/enquete/votar', methods=['POST'])
@comunicacao_bp.route('/enquetes/votar', methods=['POST'])
@jwt_required()
def votar_enquete():
    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)
    dados = request.get_json() or {}

    enquete_id_raw = dados.get('enquete_id')
    opcao_id_raw = dados.get('opcao_id') or dados.get('opcao.id')

    if not enquete_id_raw or not opcao_id_raw:
        return jsonify({'erro': 'Enquete e opção escolhida são obrigatórias.'}), 400
    try:
        enquete_id = uuid.UUID(enquete_id_raw)
        opcao_id = uuid.UUID(opcao_id_raw)

        voto = EnqueteService.registrar_voto(enquete_id, opcao_id, usuario_id)
        return jsonify({
            'mensagem': 'Voto registrado com sucesso!',
            'voto': str(voto.id)
        }), 201
    except PermissionError as e:
        return jsonify({'erro': str(e)}), 403
    except ValueError as e:
        return jsonify({'erro': str(e)}), 400
    except Exception as e:
        return jsonify({'erro': str(e)}), 400


@comunicacao_bp.route('/enquete/deletar/<uuid:enquete_id>', methods=['DELETE'])
@comunicacao_bp.route('/enquetes/deletar/<uuid:enquete_id>', methods=['DELETE'])
@jwt_required()
def deletar_enquete(enquete_id):
    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)

    try:
        sucesso = EnqueteService.deletar(enquete_id, usuario_id)
        if not sucesso:
            return jsonify({'erro': 'Enquete não encontrada ou sem permissão.'}), 404
        return jsonify({'mensagem': 'Enquete deletada com sucesso!'}), 200
    except PermissionError as e:
        return jsonify({'erro': str(e)}), 403
    except ValueError as e:
        return jsonify({'erro': str(e)}), 404
    except Exception as e:
        return jsonify({'erro': str(e)}), 400
