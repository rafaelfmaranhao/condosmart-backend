import uuid
from datetime import datetime
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity


enquete_bp = Blueprint("enquetes", __name__)

@enquete_bp.route("/cadastrar", methods=['POST'])
@jwt_required()
def cadastrar():

    identidade_jwt  = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)
    dados = request.get_json()

    pergunta = dados.get('pergunta')
    condominio_id_raw = dados.get('condominio_id')
    encerra_em_raw = dados.get('encerra_em')
    opcoes = dados.get('opcoes',[])

    if not pergunta or not condominio_id_raw or not encerra_em_raw or not opcoes:
        return jsonify({'erro': 'Pergunta, condomínio, data de encerramento e opções são obrigatórios.'}), 400
    if len(opcoes):
        return jsonify({'erro': 'A enquete precisa ter pelo menos 2 opções para ser respondida.'})
    try:
        condominio_id = uuid.UUID(condominio_id_raw)
        encerra_em = datetime.fromisoformat(encerra_em_raw.replace('z', '+00:00'))

        enquete = EnqueteService.criar(
            condominio_id = condominio_id,
            usuario_id = usuario_id,
            pergunta = pergunta,
            encerra_em = encerra_em,
            opcoes_texto = opcoes
        )

        return jsonify({
            'id' : str(enquete.id),
            'pergunta': enquete.pergunta,
            'encerra_em': enquete.encerra_em.isoformat(),
            'criado_em' : enquete.criado_em.isoformat(),
            'opcoes': [{'id': str(o.id), 'texto': o.texto} for o in enquete.opcoes]
        }), 201
    except Exception as e:
        return jsonify({'erro': str(e)}), 400

@enquete_bp.route('/listar/<condominio_id>', methods=['GET'])
@jwt_required()
def listar(condominio_id):
    try: 
        condo_uuid = uuid.UUID(condominio_id)
        enquetes = EnquetesService.listar(condo_uuid)

        return jsonify([{
            'id': str(e.id),
            'pergunta': e.pergunta,
            'condominio_id': str(e.condominio_id),
            'usuario_id': str(e.usuario_id),
            'criada_em': e.criada_em.isoformat() if e.criada_em else None,
            'opcoes' : [{
                'id': str(o.id), 
                'texto': o.texto,
                'total_votos': len(o.votos)
            }for o in enquetes],
            'total_votos_enquetes' : len(e.votos)
        } for e in enquetes],),200
    except Exception as e:
        return jsonify({'erro': str(e)}), 400

@enquete_bp.route('/votar', methods=['POST'])
@jwt_required()
def votar():
    identidade_jt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jt)
    dados = request.get_json()

    enquete_id_raw = dados.get('enquete_id')
    opcao_id_raw = dados.get('opcao.id')

    if not enquete_id_raw or not opcao_id_raw:
        return jsonify({'erro': 'Enquete e opções escolhida são obrigatórias.'}), 400
    try:
        enquete_id  =  uuid.UUID(enquete_id_raw)
        opcao_id = uuid.UUID(opcao_id_raw)

        voto = EnqueteService.registrar_voto(enquete_id, opcao_id, usuario_id)
        return jsonify({
            'mensagem': 'Voto registrado com sucesso!',
            'voto': str(voto.id)
        }), 201
    except Exception as e:
        return jsonify({'erro': str(e)}), 400

@enquete_bp.route('/deletar/<uuid:enquete_id>', methods=['DELETE'])
@jwt_required()
def deletar(enquete_id):
    identidade_jwt = get_jwt_identity()
    usuario_id = uuid.UUID(identidade_jwt)

    try:
        sucesso = EnqueteService.deletar(enquete_id, usuario_id)
        if not sucesso:
            return jsonify({'erro': 'Enquete não encontrada ou sem permissão'})
        return jsonify({'mensagem': 'Enquete deletada com sucesso!'})
    except Exception as e:
        return jsonify({'erro': str(e)}), 400