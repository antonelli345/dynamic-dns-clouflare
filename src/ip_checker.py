import ipaddress
import logging
import requests

log = logging.getLogger(__name__)

PROVIDERS = (
    "https://api.ipify.org",
    "https://ipv4.icanhazip.com",
    "https://checkip.amazonaws.com",
)


def _valid_public_ipv4(value: str) -> str | None:
    try:
        ip = ipaddress.ip_address(value.strip())
    except ValueError:
        return None
    if ip.version != 4 or not ip.is_global:
        return None
    return str(ip)


def get_public_ip(timeout: int = 5) -> str:
    for url in PROVIDERS:
        try:
            r = requests.get(url, timeout=timeout)
            r.raise_for_status()
            ip = _valid_public_ipv4(r.text)
            if ip:
                return ip
            log.warning("Resposta inválida de %s: %r", url, r.text[:50])
        except requests.RequestException as exc:
            log.warning("Falha ao consultar %s: %s", url, exc)
    raise RuntimeError("Não foi possível obter o IP público de nenhum provedor")