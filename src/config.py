import os
from dataclasses import dataclass
from pathlib import Path


def _bool(v: str) -> bool:
    return v.strip().lower() in {"1", "true", "yes", "on"}


def _opt(*names: str) -> str | None:
    """Primeiro valor não vazio entre os nomes (aceita os nomes antigos do .env)."""
    for name in names:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return None


def _get(*names: str, default: str) -> str:
    value = _opt(*names)
    return default if value is None else value


def _required(*names: str) -> str:
    value = _opt(*names)
    if value is None:
        raise RuntimeError(f"Variável obrigatória ausente: {' ou '.join(names)}")
    return value


def _split(*names: str) -> tuple[str, ...]:
    raw = _get(*names, default="")
    return tuple(x.strip() for x in raw.split(",") if x.strip())


def _default_state_file() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(base) / "cloudflare-ddns" / "last_ip.json"


@dataclass(frozen=True)
class Config:
    api_token: str
    zone_id: str
    records: tuple[str, ...]
    ttl: int | None  # None = manter o de cada registro
    proxied: bool | None  # None = manter o de cada registro
    state_file: Path
    healthcheck_urls: tuple[str, ...]
    check_interval: int
    retry_interval: int
    healthcheck_interval: int
    reconcile_interval: int


def load_config() -> Config:
    state = _opt("STATE_FILE")
    ttl = _opt("CF_TTL")
    proxied = _opt("CF_PROXIED")
    cfg = Config(
        api_token=_required("CF_API_TOKEN", "API_TOKEN"),
        zone_id=_required("CF_ZONE_ID", "ZONE_ID"),
        records=_split("CF_RECORDS", "DNS_RECORD_NAME"),
        ttl=int(ttl) if ttl is not None else None,
        proxied=_bool(proxied) if proxied is not None else None,
        state_file=Path(state).expanduser() if state else _default_state_file(),
        healthcheck_urls=_split("HEALTHCHECK_URLS"),
        check_interval=int(_get("CHECK_INTERVAL", default="120")),
        retry_interval=int(_get("RETRY_INTERVAL", default="30")),
        healthcheck_interval=int(_get("HEALTHCHECK_INTERVAL", default="300")),
        reconcile_interval=int(_get("RECONCILE_INTERVAL", default="3600")),
    )
    if not cfg.records:
        raise RuntimeError("Nenhum registro configurado: defina CF_RECORDS (ou DNS_RECORD_NAME)")
    return cfg
