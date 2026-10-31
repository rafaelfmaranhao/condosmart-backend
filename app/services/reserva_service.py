import uuid
from datetime import datetime, date, time
from decimal import Decimal
from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from app.extensions import db
from app.models.reserva import EspacoComum, Reserva
from app.models.condominio import Condominio, Bloco, Unidade
from app.models.vinculo import VinculoUnidade
from app.models.financeiro import CategoriaFinanceira, Cobranca
from app.services.permissao_service import PermissaoService
from app.services.financeiro_service import FinanceiroService
from app.utils.data_hora import (
    agora_utc,
    normalizar_entrada_para_utc,
    para_horario_local,
)


class ReservaService:

    # =========================================================================
    # GESTÃO DE ESPAÇOS COMUNS
    # =========================================================================

    @staticmethod
    def criar_espaco(
        condominio_id: uuid.UUID,
        usuario_id: uuid.UUID,
        nome: str,
        descricao: Optional[str] = None,
        capacidade: Optional[int] = None,
        valor_taxa: Decimal = Decimal("0.00"),
        requer_aprovacao: bool = True,
        horario_abertura: time = time(8, 0),
        horario_fechamento: time = time(22, 0),
    ) -> EspacoComum:
        """Cadastra um novo espaço comum no condomínio (apenas síndico)."""
        PermissaoService.validar_sindico(usuario_id, condominio_id)

        condominio = db.session.get(Condominio, condominio_id)
        if not condominio:
            raise ValueError("Condomínio não encontrado.")

        nome_limpo = (nome or "").strip()
        if not nome_limpo:
            raise ValueError("O nome do espaço comum é obrigatório.")

        if valor_taxa < 0:
            raise ValueError("O valor da taxa não pode ser negativo.")

        if capacidade is not None and capacidade <= 0:
            raise ValueError("A capacidade deve ser maior que zero.")

        if horario_fechamento <= horario_abertura:
            raise ValueError("O horário de fechamento deve ser posterior ao horário de abertura.")

        # Impede nomes duplicados ativos no mesmo condomínio
        stmt_dup = select(EspacoComum).where(
            EspacoComum.condominio_id == condominio_id,
            db.func.lower(EspacoComum.nome) == nome_limpo.lower(),
            EspacoComum.ativo.is_(True),
        )
        if db.session.scalar(stmt_dup):
            raise ValueError(f"Já existe um espaço ativo chamado '{nome_limpo}' neste condomínio.")

        espaco = EspacoComum(
            condominio_id=condominio_id,
            nome=nome_limpo,
            descricao=descricao.strip() if descricao else None,
            capacidade=capacidade,
            valor_taxa=valor_taxa,
            requer_aprovacao=bool(requer_aprovacao),
            horario_abertura=horario_abertura,
            horario_fechamento=horario_fechamento,
            ativo=True,
        )
        db.session.add(espaco)
        db.session.commit()
        return espaco

    @staticmethod
    def listar_espacos(
        condominio_id: uuid.UUID,
        usuario_id: uuid.UUID,
        apenas_ativos: bool = True,
    ) -> List[EspacoComum]:
        """Lista os espaços comuns do condomínio para usuários vinculados."""
        PermissaoService.validar_acesso_condominio(usuario_id, condominio_id)

        stmt = select(EspacoComum).where(EspacoComum.condominio_id == condominio_id)
        if apenas_ativos:
            stmt = stmt.where(EspacoComum.ativo.is_(True))
        stmt = stmt.order_by(EspacoComum.nome.asc())
        return list(db.session.scalars(stmt).all())

    @staticmethod
    def atualizar_espaco(
        espaco_id: uuid.UUID,
        usuario_id: uuid.UUID,
        nome: Optional[str] = None,
        descricao: Optional[str] = None,
        capacidade: Optional[int] = None,
        valor_taxa: Optional[Decimal] = None,
        requer_aprovacao: Optional[bool] = None,
        horario_abertura: Optional[time] = None,
        horario_fechamento: Optional[time] = None,
        ativo: Optional[bool] = None,
    ) -> EspacoComum:
        """Atualiza dados ou regras de um espaço comum (apenas síndico)."""
        espaco = db.session.get(EspacoComum, espaco_id)
        if not espaco:
            raise ValueError("Espaço comum não encontrado.")

        PermissaoService.validar_sindico(usuario_id, espaco.condominio_id)

        if nome is not None:
            nome_limpo = nome.strip()
            if not nome_limpo:
                raise ValueError("O nome do espaço não pode ficar vazio.")
            espaco.nome = nome_limpo

        if descricao is not None:
            espaco.descricao = descricao.strip() or None

        if capacidade is not None:
            if capacidade <= 0:
                raise ValueError("A capacidade deve ser maior que zero.")
            espaco.capacidade = capacidade

        if valor_taxa is not None:
            if valor_taxa < 0:
                raise ValueError("O valor da taxa não pode ser negativo.")
            espaco.valor_taxa = valor_taxa

        if requer_aprovacao is not None:
            espaco.requer_aprovacao = bool(requer_aprovacao)

        novo_abertura = horario_abertura if horario_abertura is not None else espaco.horario_abertura
        novo_fechamento = horario_fechamento if horario_fechamento is not None else espaco.horario_fechamento
        if novo_fechamento <= novo_abertura:
            raise ValueError("O horário de fechamento deve ser posterior ao horário de abertura.")

        espaco.horario_abertura = novo_abertura
        espaco.horario_fechamento = novo_fechamento

        if ativo is not None:
            espaco.ativo = bool(ativo)

        db.session.commit()
        return espaco

    @staticmethod
    def desativar_espaco(espaco_id: uuid.UUID, usuario_id: uuid.UUID) -> EspacoComum:
        """Desativa (soft delete) um espaço comum para preservar o histórico de reservas."""
        return ReservaService.atualizar_espaco(espaco_id, usuario_id, ativo=False)

    # =========================================================================
    # REGRAS INTERNAS DE VALIDAÇÃO E COBRANÇA DE RESERVAS
    # =========================================================================

    @staticmethod
    def _verificar_conflito_horario(
        espaco_id: uuid.UUID,
        inicio_utc: datetime,
        fim_utc: datetime,
        ignorar_reserva_id: Optional[uuid.UUID] = None,
    ):
        """
        Verifica se já existe reserva pendente ou aprovada que se sobreponha ao intervalo [inicio_utc, fim_utc).
        Duas janelas [A, B) e [C, D) se sobrepõem se e somente se A < D e B > C.
        """
        stmt = select(Reserva).where(
            Reserva.espaco_id == espaco_id,
            Reserva.status.in_(["pendente", "aprovada"]),
        )
        if ignorar_reserva_id is not None:
            stmt = stmt.where(Reserva.id != ignorar_reserva_id)

        reservas_ativas = db.session.scalars(stmt).all()
        for r in reservas_ativas:
            r_inicio = r.inicio_utc
            r_fim = r.fim_utc
            if r_inicio and r_fim and (r_inicio < fim_utc and r_fim > inicio_utc):
                raise ValueError("Este espaço já possui uma reserva neste horário.")

    @staticmethod
    def _gerar_cobranca_se_necessario(reserva: Reserva, espaco: EspacoComum):
        """Gera cobrança automática da taxa do espaço quando a reserva é aprovada."""
        if reserva.cobranca_id is not None:
            return
        if not espaco.valor_taxa or espaco.valor_taxa <= Decimal("0.00"):
            return

        FinanceiroService.inicializar_categorias_se_vazio()
        stmt_cat = select(CategoriaFinanceira).where(
            db.func.lower(CategoriaFinanceira.nome) == "uso de espaço comum",
            CategoriaFinanceira.tipo == "receita",
        )
        categoria = db.session.scalar(stmt_cat)
        if not categoria:
            categoria = CategoriaFinanceira(nome="Uso de Espaço Comum", tipo="receita")
            db.session.add(categoria)
            db.session.flush()

        data_venc = para_horario_local(reserva.inicio_utc or reserva.inicio).date()
        nova_cobranca = Cobranca(
            unidade_id=reserva.unidade_id,
            categoria_id=categoria.id,
            valor=espaco.valor_taxa,
            data_vencimento=data_venc,
            status="pendente",
        )
        db.session.add(nova_cobranca)
        db.session.flush()
        reserva.cobranca_id = nova_cobranca.id

    # =========================================================================
    # CRIAÇÃO, LISTAGEM E FLUXO DE APROVAÇÃO DE RESERVAS
    # =========================================================================

    @staticmethod
    def criar_reserva(
        espaco_id: uuid.UUID,
        unidade_id: uuid.UUID,
        usuario_id: uuid.UUID,
        inicio: datetime,
        fim: datetime,
    ) -> Reserva:
        """Solicita ou agenda uma reserva de área comum com validação de conflitos e fuso."""
        # Trava o registro do espaço no banco para evitar race condition em reservas simultâneas
        stmt_espaco = select(EspacoComum).where(EspacoComum.id == espaco_id).with_for_update()
        espaco = db.session.scalar(stmt_espaco)
        if not espaco or not espaco.ativo:
            raise ValueError("Espaço comum não encontrado ou inativo.")

        unidade = db.session.get(Unidade, unidade_id)
        if not unidade or not unidade.bloco or unidade.bloco.condominio_id != espaco.condominio_id:
            raise ValueError("A unidade informada não pertence ao condomínio deste espaço.")

        # Permissão: o usuário deve ter vínculo ativo com a unidade OU ser síndico do condomínio
        eh_sindico = PermissaoService.eh_sindico(usuario_id, espaco.condominio_id)
        if not eh_sindico:
            stmt_vinc = select(VinculoUnidade).where(
                VinculoUnidade.usuario_id == usuario_id,
                VinculoUnidade.unidade_id == unidade_id,
                VinculoUnidade.ativo.is_(True),
            )
            if not db.session.scalar(stmt_vinc):
                raise PermissionError("Você só pode solicitar reservas para uma unidade à qual esteja vinculado.")

        inicio_utc = normalizar_entrada_para_utc(inicio)
        fim_utc = normalizar_entrada_para_utc(fim)

        if fim_utc <= inicio_utc:
            raise ValueError("O horário de término deve ser posterior ao horário de início.")

        if inicio_utc < agora_utc():
            raise ValueError("Não é possível criar uma reserva em uma data ou horário passado.")

        # Valida horário de funcionamento no fuso local do condomínio (Brasil UTC-3)
        inicio_local = para_horario_local(inicio_utc)
        fim_local = para_horario_local(fim_utc)

        if inicio_local.date() != fim_local.date():
            raise ValueError("A reserva deve iniciar e terminar no mesmo dia.")

        if inicio_local.time() < espaco.horario_abertura or fim_local.time() > espaco.horario_fechamento:
            abertura_str = espaco.horario_abertura.strftime("%H:%M")
            fechamento_str = espaco.horario_fechamento.strftime("%H:%M")
            raise ValueError(
                f"O horário da reserva deve estar dentro do funcionamento do espaço ({abertura_str} às {fechamento_str})."
            )

        # Verifica conflito de agenda
        ReservaService._verificar_conflito_horario(espaco_id, inicio_utc, fim_utc)

        # Se não requer aprovação (ou se quem está criando já é o próprio síndico), aprova direto
        status_inicial = "pendente" if (espaco.requer_aprovacao and not eh_sindico) else "aprovada"

        nova_reserva = Reserva(
            espaco_id=espaco_id,
            unidade_id=unidade_id,
            usuario_id=usuario_id,
            inicio=inicio_utc,
            fim=fim_utc,
            status=status_inicial,
        )
        db.session.add(nova_reserva)
        db.session.flush()

        if status_inicial == "aprovada":
            ReservaService._gerar_cobranca_se_necessario(nova_reserva, espaco)

        db.session.commit()
        return nova_reserva

    @staticmethod
    def aprovar_reserva(reserva_id: uuid.UUID, usuario_id: uuid.UUID) -> Reserva:
        """Aprova uma solicitação de reserva pendente (apenas síndico)."""
        reserva = db.session.get(Reserva, reserva_id)
        if not reserva:
            raise ValueError("Reserva não encontrada.")

        espaco = reserva.espaco
        PermissaoService.validar_sindico(usuario_id, espaco.condominio_id)

        if reserva.status != "pendente":
            raise ValueError(f"Apenas reservas pendentes podem ser aprovadas (status atual: {reserva.status}).")

        # Revalida conflito garantindo que nenhuma outra reserva sobreposta foi aprovada
        ReservaService._verificar_conflito_horario(
            espaco.id,
            reserva.inicio_utc,
            reserva.fim_utc,
            ignorar_reserva_id=reserva.id,
        )

        reserva.status = "aprovada"
        reserva.motivo_recusa = None
        ReservaService._gerar_cobranca_se_necessario(reserva, espaco)

        db.session.commit()
        return reserva

    @staticmethod
    def recusar_reserva(
        reserva_id: uuid.UUID,
        usuario_id: uuid.UUID,
        motivo_recusa: Optional[str] = None,
    ) -> Reserva:
        """Recusa uma solicitação de reserva pendente (apenas síndico)."""
        reserva = db.session.get(Reserva, reserva_id)
        if not reserva:
            raise ValueError("Reserva não encontrada.")

        espaco = reserva.espaco
        PermissaoService.validar_sindico(usuario_id, espaco.condominio_id)

        if reserva.status != "pendente":
            raise ValueError(f"Apenas reservas pendentes podem ser recusadas (status atual: {reserva.status}).")

        reserva.status = "recusada"
        reserva.motivo_recusa = motivo_recusa.strip() if motivo_recusa else None

        db.session.commit()
        return reserva

    @staticmethod
    def cancelar_reserva(reserva_id: uuid.UUID, usuario_id: uuid.UUID) -> Reserva:
        """Cancela uma reserva (permitido ao autor antes do início ou ao síndico)."""
        reserva = db.session.get(Reserva, reserva_id)
        if not reserva:
            raise ValueError("Reserva não encontrada.")

        espaco = reserva.espaco
        eh_sindico = PermissaoService.eh_sindico(usuario_id, espaco.condominio_id)
        eh_autor = reserva.usuario_id == usuario_id

        if not (eh_sindico or eh_autor):
            raise PermissionError("Você não tem permissão para cancelar esta reserva.")

        if reserva.status in ("recusada", "cancelada"):
            raise ValueError(f"Esta reserva já está {reserva.status}.")

        if not eh_sindico and (reserva.inicio_utc or reserva.inicio) <= agora_utc():
            raise ValueError("Não é possível cancelar uma reserva que já iniciou ou passou.")

        # Se havia cobrança gerada, verifica se já foi paga
        if reserva.cobranca_id:
            cobranca = db.session.get(Cobranca, reserva.cobranca_id)
            if cobranca:
                if cobranca.status == "pago" and not eh_sindico:
                    raise ValueError(
                        "A taxa desta reserva já consta como paga. Solicite o cancelamento ao síndico."
                    )
                if cobranca.status in ("pendente", "atrasado"):
                    cobranca.status = "cancelado"

        reserva.status = "cancelada"
        db.session.commit()
        return reserva

    @staticmethod
    def listar_reservas(
        condominio_id: uuid.UUID,
        usuario_id: uuid.UUID,
        status: Optional[str] = None,
        data_filtro: Optional[date] = None,
        espaco_id: Optional[uuid.UUID] = None,
    ) -> List[Reserva]:
        """Lista reservas do condomínio com carregamento otimizado (sem N+1)."""
        PermissaoService.validar_acesso_condominio(usuario_id, condominio_id)

        stmt = (
            select(Reserva)
            .join(EspacoComum, EspacoComum.id == Reserva.espaco_id)
            .where(EspacoComum.condominio_id == condominio_id)
            .options(
                joinedload(Reserva.espaco),
                joinedload(Reserva.usuario),
                joinedload(Reserva.unidade).joinedload(Unidade.bloco),
            )
        )

        if status:
            stmt = stmt.where(Reserva.status == status)

        if espaco_id:
            stmt = stmt.where(Reserva.espaco_id == espaco_id)

        stmt = stmt.order_by(Reserva.inicio.asc())
        reservas = list(db.session.scalars(stmt).all())

        # Filtra por data local do condomínio (UTC-3), se solicitada
        if data_filtro is not None:
            reservas = [
                r for r in reservas
                if para_horario_local(r.inicio_utc or r.inicio).date() == data_filtro
            ]

        return reservas

