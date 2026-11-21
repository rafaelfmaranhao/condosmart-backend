import os
import uuid
from typing import List, Dict
from google import genai
from google.genai import types
from sqlalchemy import select
from app.extensions import db
from app.models.condominio import Condominio
from app.models.ocorrencia import Ocorrencia
from app.models.usuario import Usuario
from app.services.permissao_service import PermissaoService

class AssistenteService:

    @staticmethod
    def _montar_contexto_morador(condominio_id: uuid.UUID, usuario_id: uuid.UUID) -> str:
        """Coleta informações reais do condomínio e do morador para embasar a resposta."""

        condominio = db.session.get(Condominio, condominio_id)
        usuario = db.session.get(Usuario, usuario_id)

        nome_condominio = getattr(condominio, 'nome', 'Condomínio')
        nome_morador = getattr(usuario, 'nome', 'Morador')

        stmt_ocorrencias = (
            select(Ocorrencia)
            .where(
                Ocorrencia.condominio_id == condominio_id,
                Ocorrencia.usuario_id == usuario_id,
            )
            .order_by(Ocorrencia.criado_em.desc())
            .limit(5)
        )

        ocorrencias = list(db.session.scalars(stmt_ocorrencias).all())

        if ocorrencias:
            linhas_oc = []
            for oc in ocorrencias:
                resp = f' | Resposta do síndico: {oc.resposta_sindico}' if oc.resposta_sindico else ''
                linhas_oc.append(f' - [{oc.status.upper()}] {oc.titulo} ({oc.categoria} {resp})')
            texto_ocorrencias = '\n'.join(linhas_oc)
        else:
            texto_ocorrencias = 'Nenhuma reclamação registrada pelo morador até o momento.'
        return (
            f"Condomínio: {nome_condominio}\n"
            f"Morador: {nome_morador}\n\n"
            f"Últimas reclamações/ocorrências deste morador:\n{texto_ocorrencias}\n\n"
            "Funcionalidades disponíveis no aplicativo CondoSmart para o morador:\n"
            "- Aba Início: visualizar avisos recentes, consultar reservas e solicitar nova reserva de área comum.\n"
            "- Aba Comunicação: votar em enquetes ativas e abrir ou acompanhar reclamações/ocorrências.\n"
            "- Aba Financeiro: consultar boletos e histórico de pagamentos."
        )
        
    @staticmethod
    def responder_mensagem(
        condominio_id: uuid.UUID,
        usuario_id: uuid.UUID,
        mensagem: str,
        historico: List[Dict[str, str]] | None = None,
    ) -> str:
        PermissaoService.validar_acesso_condominio(usuario_id, condominio_id)

        texto_usuario = (mensagem or "").strip()
        if not texto_usuario:
            raise ValueError("A mensagem não pode estar vazia.")

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("Chave GEMINI_API_KEY não configurada no servidor.")

        contexto = AssistenteService._montar_contexto_morador(condominio_id, usuario_id)

        instrucao_sistema = (
            "Você é o Assistente Virtual oficial do aplicativo CondoSmart. "
            "Responda sempre em português do Brasil de forma educada, objetiva e clara. "
            "Use apenas os dados fornecidos no contexto abaixo quando falar sobre o condomínio ou sobre o status das reclamações do morador. "
            "Não invente regras, valores, datas ou informações que não estejam no contexto; se não souber algo específico do regimento interno, oriente o morador a abrir uma solicitação na aba Comunicação.\n\n"
            f"=== CONTEXTO ATUAL ===\n{contexto}"
        )

        conteudos: List[types.Content] = []
        for item in (historico or [])[-8:]:
            papel = "user" if item.get("autor") == "usuario" else "model"
            texto_hist = (item.get("texto") or "").strip()
            if texto_hist:
                conteudos.append(
                    types.Content(
                        role=papel,
                        parts=[types.Part.from_text(text=texto_hist)],
                    )
                )

        conteudos.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=texto_usuario)],
            )
        )
        print("[ASSISTENTE] Chamando Gemini...", flush=True)
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=25000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=conteudos,
            config=types.GenerateContentConfig(
                system_instruction=instrucao_sistema,
                temperature=0.4,
                max_output_tokens=500,
            ),
        )
        print("[ASSISTENTE] Resposta recebida!", flush=True)
        return (response.text or "Desculpe, não consegui gerar uma resposta agora.").strip()