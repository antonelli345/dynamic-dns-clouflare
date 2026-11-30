import logging
import requests

log = logging.getLogger(__name__)


def check_urls(urls: tuple[str, ...], timeout: int = 8) -> bool:
    ok = True
    for url in urls:
        try:
            r = requests.get(url, timeout=timeout, allow_redirects=True)
            if r.status_code >= 400:
                log.warning("Health check %s retornou %s", url, r.status_code)
                ok = False
            else:
                log.info("Health check %s OK (%s)", url, r.status_code)
        except requests.RequestException as exc:
            log.warning("Health check %s falhou: %s", url, exc)
            ok = False
    return ok