import re
import uuid
from app.extensions import db
from app.models.portaria import RegistroAcesso, Encomenda
from app.models.condominio import Unidade, Bloco

from app.models.vinculo import VinculoUnidade
from app.services.permissao_service import PermissaoService
from app.utils.data_hora import agora_utc, para_horario_local


class PortariaOperacaoService:

    @staticmethod
    def _validar_e_formatar_cpf(documento_raw: str | None) -> str:
        digitos = re.sub(r"\D", "", str(documento_raw or ""))
        if not digitos:
            raise ValueError("O CPF do visitante é obrigatório.")
        if len(digitos) != 11:
            raise ValueError("Informe um CPF com 11 dígitos.")

        return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"

    @staticmethod
    def _validar_unidade_no_condominio(condominio_id: uuid.UUID, unidade_id_raw: str) -> uuid.UUID:
        try:
            unidade_uuid = uuid.UUID(str(unidade_id_raw))
        except (ValueError, TypeError):
            raise ValueError("ID de unidade inválido.")

        existe = db.session.scalar(
            db.select(Unidade.id)
            .join(Bloco, Unidade.bloco_id == Bloco.id)
            .where(
                Unidade.id == unidade_uuid,
                Bloco.condominio_id == condominio_id,
            )
        )
        if not existe:
            raise ValueError("Unidade não encontrada neste condomínio.")

        return unidade_uuid
    
    @staticmethod
    def listar_unidades_portaria(condominio_id: uuid.UUID, usuario_id: uuid.UUID):
        PermissaoService.validar_operacao_portaria(usuario_id, condominio_id)
        stmt = (
            db.select(Unidade)
            .join(Bloco, Unidade.bloco_id == Bloco.id)
            .where(Bloco.condominio_id == condominio_id)
            .order_by(Bloco.nome.asc(), Unidade.numero.asc())
        )
        unidades = db.session.scalars(stmt).all()
        return [
            {
                "id": str(u.id),
                "numero": u.numero,
                "bloco": u.bloco.nome if u.bloco else "",
            }
            for u in unidades
        ]

    @staticmethod
    def listar_ultimos_acessos(condominio_id: uuid.UUID, usuario_id: uuid.UUID, limite: int = 20):
        PermissaoService.validar_operacao_portaria(usuario_id, condominio_id)
        stmt = (
            db.select(RegistroAcesso)
            .where(RegistroAcesso.condominio_id == condominio_id)
            .order_by(RegistroAcesso.data_entrada.desc())
            .limit(limite)
        )
        acessos = db.session.scalars(stmt).all()
        return [
            {
                "id": str(a.id),
                "nome_visitante": a.nome_visitante,
                "documento": a.documento,
                "tipo": a.tipo,
                "observacao": a.observacao,
                "unidade_id": str(a.unidade_id) if a.unidade_id else None,
                "unidade_numero": a.unidade.numero if a.unidade else "Área Comum",
                "bloco": a.unidade.bloco.nome if a.unidade and a.unidade.bloco else "",
                "data_entrada": para_horario_local(a.data_entrada).strftime("%H:%M") if a.data_entrada else "",
                "data_saida": para_horario_local(a.data_saida).strftime("%H:%M") if a.data_saida else None,
            }
            for a in acessos
        ]

    @staticmethod
    def registrar_entrada(condominio_id: uuid.UUID, usuario_id: uuid.UUID, dados: dict):
        PermissaoService.validar_operacao_portaria(usuario_id, condominio_id)

        nome_visitante = (dados.get("nome_visitante") or "").strip()
        if not nome_visitante:
            raise ValueError("O nome do visitante é obrigatório.")

        cpf_formatado = PortariaOperacaoService._validar_e_formatar_cpf(dados.get("documento"))

        tipo = dados.get("tipo", "visitante")
        if tipo not in ("visitante", "prestador", "outro"):
            raise ValueError("Tipo de acesso inválido.")

        unidade_id_raw = dados.get("unidade_id")
        unidade_uuid = (
            PortariaOperacaoService._validar_unidade_no_condominio(condominio_id, unidade_id_raw)
            if unidade_id_raw
            else None
        )

        novo_acesso = RegistroAcesso(
            condominio_id=condominio_id,
            unidade_id=unidade_uuid,
            porteiro_id=usuario_id,
            nome_visitante=nome_visitante,
            documento=cpf_formatado,
            tipo=tipo,
            observacao=(dados.get("observacao") or "").strip() or None,
        )

        db.session.add(novo_acesso)
        db.session.commit()
        return {"id": str(novo_acesso.id), "mensagem": "Entrada registrada com sucesso."}

    @staticmethod
    def registrar_saida(condominio_id: uuid.UUID, usuario_id: uuid.UUID, acesso_id: uuid.UUID):
        PermissaoService.validar_operacao_portaria(usuario_id, condominio_id)

        acesso = db.session.scalar(
            db.select(RegistroAcesso).where(
                RegistroAcesso.id == acesso_id,
                RegistroAcesso.condominio_id == condominio_id,
            )
        )
        if not acesso:
            raise ValueError("Registro de acesso não encontrado.")
        if acesso.data_saida:
            raise ValueError("Saída já registrada para este acesso.")

        acesso.data_saida = agora_utc()
        db.session.commit()
        return {"id": str(acesso.id), "mensagem": "Saída registrada com sucesso."}

    @staticmethod
    def listar_encomendas_pendentes(condominio_id: uuid.UUID, usuario_id: uuid.UUID):
        PermissaoService.validar_operacao_portaria(usuario_id, condominio_id)
        stmt = (
            db.select(Encomenda)
            .where(
                Encomenda.condominio_id == condominio_id,
                Encomenda.status == "aguardando_retirada",
            )
            .order_by(Encomenda.data_recebimento.asc())
        )
        encomendas = db.session.scalars(stmt).all()
        return [
            {
                "id": str(e.id),
                "descricao": e.descricao,
                "codigo_rastreio": e.codigo_rastreio or "",
                "unidade_id": str(e.unidade_id),
                "unidade_numero": e.unidade.numero if e.unidade else "N/A",
                "bloco": e.unidade.bloco.nome if e.unidade and e.unidade.bloco else "",
                "data_recebimento": para_horario_local(e.data_recebimento).strftime("%d/%m %H:%M") if e.data_recebimento else "",
            }
            for e in encomendas
        ]

    @staticmethod
    def registrar_encomenda(condominio_id: uuid.UUID, usuario_id: uuid.UUID, dados: dict):
        PermissaoService.validar_operacao_portaria(usuario_id, condominio_id)

        descricao = (dados.get("descricao") or "").strip()
        unidade_id_raw = dados.get("unidade_id")

        if not descricao:
            raise ValueError("A descrição da encomenda é obrigatória.")
        if not unidade_id_raw:
            raise ValueError("A unidade de destino é obrigatória.")

        unidade_uuid = PortariaOperacaoService._validar_unidade_no_condominio(
            condominio_id, unidade_id_raw
        )

        nova_encomenda = Encomenda(
            condominio_id=condominio_id,
            unidade_id=unidade_uuid,
            porteiro_id=usuario_id,
            descricao=descricao,
            codigo_rastreio=(dados.get("codigo_rastreio") or "").strip(),
            status="aguardando_retirada",
        )

        db.session.add(nova_encomenda)
        db.session.commit()
        return {"id": str(nova_encomenda.id), "mensagem": "Encomenda registrada com sucesso."}

    @staticmethod
    def registrar_entrega_encomenda(
        condominio_id: uuid.UUID,
        usuario_id: uuid.UUID,
        encomenda_id: uuid.UUID,
        retirado_por: str | None = None,
    ):
        PermissaoService.validar_operacao_portaria(usuario_id, condominio_id)

        encomenda = db.session.scalar(
            db.select(Encomenda).where(
                Encomenda.id == encomenda_id,
                Encomenda.condominio_id == condominio_id,
            )
        )
        if not encomenda:
            raise ValueError("Encomenda não encontrada.")
        if encomenda.status == "entregue":
            raise ValueError("Esta encomenda já foi entregue.")

        encomenda.status = "entregue"
        encomenda.data_entrega = agora_utc()
        encomenda.retirado_por = (retirado_por or "").strip() or "Morador"
        db.session.commit()
        return {"id": str(encomenda.id), "mensagem": "Entrega confirmada com sucesso."}

    @staticmethod
    def listar_encomendas_morador(condominio_id: uuid.UUID, usuario_id: uuid.UUID):
        PermissaoService.validar_acesso_condominio(usuario_id, condominio_id)

        stmt_unidades = (
            db.select(VinculoUnidade.unidade_id)
            .join(Unidade, Unidade.id == VinculoUnidade.unidade_id)
            .join(Bloco, Bloco.id == Unidade.bloco_id)
            .where(
                VinculoUnidade.usuario_id == usuario_id,
                Bloco.condominio_id == condominio_id,
                VinculoUnidade.ativo.is_(True),
            )
        )
        unidade_ids = db.session.scalars(stmt_unidades).all()
        if not unidade_ids:
            return []

        stmt = (
            db.select(Encomenda)
            .where(
                Encomenda.condominio_id == condominio_id,
                Encomenda.unidade_id.in_(unidade_ids),
            )
            .order_by(Encomenda.data_recebimento.desc())
        )
        encomendas = db.session.scalars(stmt).all()

        return [
            {
                "id": str(e.id),
                "descricao": e.descricao,
                "codigo_rastreio": e.codigo_rastreio or None,
                "data_recebimento": (
                    para_horario_local(e.data_recebimento).strftime("%d/%m/%Y %H:%M")
                    if e.data_recebimento
                    else ""
                ),
                "data_retirada": (
                    para_horario_local(e.data_entrega).strftime("%d/%m/%Y %H:%M")
                    if e.data_entrega
                    else None
                ),
                "status": "entregue" if e.status == "entregue" else "aguardando",
                "porteiro_nome": e.porteiro.nome if e.porteiro else None,
                "quem_retirou": e.retirado_por,
            }
            for e in encomendas
        ]