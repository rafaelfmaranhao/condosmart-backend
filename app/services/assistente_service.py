import os
import uuid
from typing import Dict, List
from google import genai
from google.genai import types
from sqlalchemy import func, select
from app.extensions import db
from app.models.comunicacao import Aviso, Enquete
from app.models.ocorrencia import Ocorrencia
from app.models.portaria import Encomenda
from app.models.reserva import EspacoComum, Reserva
from app.services.dashboard_service import DashboardService
from app.services.financeiro_service import FinanceiroService
from app.services.permissao_service import PermissaoService
from app.utils.data_hora import agora_utc, hoje_local, para_horario_local


def _formatar_moeda(valor: float) -> str:
    formatado = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatado}"


class AssistenteService:

    @staticmethod
    def _montar_contexto_sindico(condominio_id: uuid.UUID, usuario_id: uuid.UUID) -> str:
        """Coleta dados consolidados do condomínio para embasar a gestão do síndico."""
        hoje = hoje_local()
        agora = agora_utc()

        resumo_dashboard = DashboardService.obter_resumo(condominio_id, usuario_id)
        resumo_financeiro = FinanceiroService.obter_resumo(
            condominio_id=condominio_id,
            mes=hoje.month,
            ano=hoje.year,
            usuario_id=usuario_id,
        )

        # Ocorrências do condomínio (pendentes + recentes)
        qtd_ocorrencias_abertas = db.session.scalar(
            select(func.count(Ocorrencia.id)).where(
                Ocorrencia.condominio_id == condominio_id,
                Ocorrencia.status.in_(["aberta", "em_analise"]),
            )
        ) or 0

        ocorrencias_recentes = list(
            db.session.scalars(
                select(Ocorrencia)
                .where(Ocorrencia.condominio_id == condominio_id)
                .order_by(Ocorrencia.criado_em.desc())
                .limit(8)
            ).all()
        )

        if ocorrencias_recentes:
            linhas_oc = []
            for oc in ocorrencias_recentes:
                autor = oc.usuario.nome if oc.usuario else "Morador"
                unidade = f" | Unid. {oc.unidade.numero}" if oc.unidade else ""
                resp = f" | Resposta: {oc.resposta_sindico}" if oc.resposta_sindico else " | Sem resposta"
                linhas_oc.append(
                    f"- [{oc.status.upper()}] {oc.titulo} ({oc.categoria}) - {autor}{unidade}{resp}"
                )
            texto_ocorrencias = "\n".join(linhas_oc)
        else:
            texto_ocorrencias = "Nenhuma ocorrência registrada no condomínio."

        # Reservas pendentes de aprovação
        reservas_pendentes = list(
            db.session.scalars(
                select(Reserva)
                .join(EspacoComum, EspacoComum.id == Reserva.espaco_id)
                .where(
                    EspacoComum.condominio_id == condominio_id,
                    Reserva.status == "pendente",
                )
                .order_by(Reserva.inicio.asc())
                .limit(5)
            ).all()
        )

        if reservas_pendentes:
            linhas_res = []
            for r in reservas_pendentes:
                espaco = r.espaco.nome if r.espaco else "Espaço comum"
                unidade = r.unidade.numero if r.unidade else "N/A"
                data_str = para_horario_local(r.inicio).strftime("%d/%m/%Y %H:%M") if r.inicio else "Sem data"
                linhas_res.append(f"- {espaco} | Unid. {unidade} | {data_str}")
            texto_reservas = "\n".join(linhas_res)
        else:
            texto_reservas = "Nenhuma reserva pendente de aprovação."

        # Avisos recentes
        avisos_recentes = list(
            db.session.scalars(
                select(Aviso)
                .where(Aviso.condominio_id == condominio_id)
                .order_by(Aviso.criado_em.desc())
                .limit(5)
            ).all()
        )
        if avisos_recentes:
            texto_avisos = "\n".join(
                f"- [{av.prioridade.upper()}] {av.titulo}" for av in avisos_recentes
            )
        else:
            texto_avisos = "Nenhum aviso publicado."

        # Enquetes ativas
        enquetes_ativas = list(
            db.session.scalars(
                select(Enquete)
                .where(
                    Enquete.condominio_id == condominio_id,
                    Enquete.encerra_em >= agora,
                )
                .order_by(Enquete.encerra_em.asc())
                .limit(5)
            ).all()
        )
        if enquetes_ativas:
            texto_enquetes = "\n".join(
                f"- {eq.pergunta} (votos: {len(eq.votos)}, encerra em {para_horario_local(eq.encerra_em).strftime('%d/%m/%Y')})"
                for eq in enquetes_ativas
            )
        else:
            texto_enquetes = "Nenhuma enquete ativa no momento."

        # Encomendas aguardando retirada na portaria
        encomendas_pendentes = db.session.scalar(
            select(func.count(Encomenda.id)).where(
                Encomenda.condominio_id == condominio_id,
                Encomenda.status == "aguardando_retirada",
            )
        ) or 0

        condo = resumo_dashboard["condominio"]
        inad_geral = resumo_dashboard["inadimplencia"]
        inad_mes = resumo_financeiro["inadimplencia"]

        return (
            f"Condomínio: {condo['nome']}\n"
            f"Síndico/Gestor: {resumo_dashboard['sindico_nome']}\n"
            f"Data de referência: {hoje.strftime('%d/%m/%Y')}\n\n"
            "=== VISÃO GERAL E OCUPAÇÃO ===\n"
            f"- Blocos: {resumo_dashboard['total_blocos']}\n"
            f"- Unidades: {resumo_dashboard['total_unidades']} "
            f"({resumo_dashboard['unidades_ocupadas']} ocupadas, {resumo_dashboard['unidades_vagas']} vagas)\n"
            f"- Vínculos ativos de moradores/proprietários: {resumo_dashboard['total_moradores']}\n"
            f"- Encomendas aguardando retirada na portaria: {encomendas_pendentes}\n\n"
            f"=== FINANCEIRO ({hoje.month:02d}/{hoje.year}) ===\n"
            f"- Saldo do mês: {_formatar_moeda(resumo_financeiro['saldo_mes'])}\n"
            f"- Receitas pagas: {_formatar_moeda(resumo_financeiro['receitas_pagas'])}\n"
            f"- Despesas pagas: {_formatar_moeda(resumo_financeiro['despesas_pagas'])}\n"
            f"- Despesas pendentes: {_formatar_moeda(resumo_financeiro['despesas_pendentes'])}\n"
            f"- Total de despesas do mês: {_formatar_moeda(resumo_financeiro['despesas_total'])}\n"
            f"- Inadimplência no mês: {inad_mes['taxa_percentual']}% "
            f"({inad_mes['unidades_atrasadas']} de {inad_mes['total_cobrancas']} cobranças, "
            f"total atrasado {_formatar_moeda(inad_mes['valor_total_atrasado'])})\n"
            f"- Inadimplência geral acumulada: {inad_geral['taxa_percentual']}% "
            f"({inad_geral['cobrancas_atrasadas']} de {inad_geral['total_cobrancas']} cobranças)\n\n"
            "=== RESERVAS ===\n"
            f"- Reservas nos próximos 7 dias: {resumo_dashboard['reservas_semana']}\n"
            f"- Reservas pendentes de aprovação: {resumo_dashboard['reservas_pendentes']}\n"
            f"{texto_reservas}\n\n"
            f"=== OCORRÊNCIAS / RECLAMAÇÕES (em aberto/análise: {qtd_ocorrencias_abertas}) ===\n"
            f"{texto_ocorrencias}\n\n"
            "=== COMUNICAÇÃO ===\n"
            f"Últimos avisos:\n{texto_avisos}\n"
            f"Enquetes ativas:\n{texto_enquetes}\n\n"
            "=== FUNCIONALIDADES DO SÍNDICO NO CONDOSMART ===\n"
            "- Aba Início: indicadores de inadimplência, ocupação, reservas, resumo financeiro e publicação rápida de avisos.\n"
            "- Aba Financeiro: lançar despesas, gerar taxas individuais ou em lote, adicionar saldo, dar baixa em pagamentos e abrir Relatórios Financeiros & Balancete.\n"
            "- Aba Unidades: gerenciar blocos, unidades e vínculos de moradores e proprietários.\n"
            "- Aba Reservas: cadastrar espaços comuns e aprovar, recusar ou cancelar reservas.\n"
            "- Aba Comunicação: publicar/gerenciar avisos e criar/acompanhar enquetes.\n"
            "- Aba Portaria: cadastrar porteiros e acompanhar registros de acesso e encomendas.\n"
            "- Aba Menu: alternar ou cadastrar condomínios, configurar aparência (claro/escuro/automático) e acessar relatórios."
        )

    @staticmethod
    def responder_mensagem(
        condominio_id: uuid.UUID,
        usuario_id: uuid.UUID,
        mensagem: str,
        historico: List[Dict[str, str]] | None = None,
    ) -> str:
        if not PermissaoService.tem_gestao(usuario_id, condominio_id):
            raise PermissionError("O assistente de IA é exclusivo para a gestão do condomínio.")

        texto_usuario = (mensagem or "").strip()
        if not texto_usuario:
            raise ValueError("A mensagem não pode estar vazia.")

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("Chave GEMINI_API_KEY não configurada no servidor.")

        contexto = AssistenteService._montar_contexto_sindico(condominio_id, usuario_id)

        instrucao_sistema = (
            "Você é o Assistente Virtual de Gestão do aplicativo CondoSmart, exclusivo para o síndico e administradores do condomínio. "
            "Responda sempre em português do Brasil de forma profissional, objetiva, clara e útil para tomada de decisão. "
            "Use apenas os dados reais fornecidos no contexto abaixo ao informar números, valores, inadimplência, reservas, ocorrências, avisos ou enquetes. "
            "Não invente dados, regras, valores ou datas que não estejam no contexto. "
            "Você é somente consultivo e não executa alterações no sistema; quando o síndico quiser realizar uma ação (como aprovar reserva, lançar despesa ou publicar aviso), indique claramente em qual aba do CondoSmart ele deve fazê-la.\n\n"
            f"=== CONTEXTO ATUAL DO CONDOMÍNIO ===\n{contexto}"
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
                max_output_tokens=700,
            ),
        )
        return (response.text or "Desculpe, não consegui gerar uma resposta agora.").strip()
