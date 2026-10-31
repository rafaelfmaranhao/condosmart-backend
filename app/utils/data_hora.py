from datetime import datetime, date, timezone, timedelta
from typing import Optional

FUSO_BRASIL = timezone(timedelta(hours=-3))


def agora_utc() -> datetime:
    """Retorna o datetime atual em UTC (timezone-aware)."""
    return datetime.now(timezone.utc)


def agora_local() -> datetime:
    """Retorna o datetime atual no fuso horário do Brasil (UTC-3)."""
    return datetime.now(FUSO_BRASIL)


def hoje_local() -> date:
    """
    Retorna a data de hoje no fuso do Brasil (UTC-3).
    Substitui date.today(), evitando que servidores em UTC virem o dia às 21h BRT.
    """
    return agora_local().date()


def garantir_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """
    Para valores vindos do banco de dados (que já foram salvos em UTC):
    se o driver (ex: SQLite) remover o tzinfo, recoloca timezone.utc.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def normalizar_entrada_para_utc(dt: datetime) -> datetime:
    """
    Para valores enviados pelo usuário/frontend:
    se vier sem fuso (naive), assume horário do Brasil (UTC-3) e converte para UTC.
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=FUSO_BRASIL)
    return dt.astimezone(timezone.utc)


def para_horario_local(dt: datetime) -> datetime:
    """Converte qualquer datetime (UTC ou naive-UTC do banco) para o horário do Brasil (UTC-3)."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(FUSO_BRASIL)


def parse_iso_para_utc(valor: str) -> datetime:
    """
    Converte uma string ISO 8601 ('2026-10-30T19:00:00Z', '-03:00' ou sem fuso)
    diretamente para datetime em UTC.
    """
    limpo = str(valor).strip().replace("z", "+00:00").replace("Z", "+00:00")
    dt = datetime.fromisoformat(limpo)
    return normalizar_entrada_para_utc(dt)
