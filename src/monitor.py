import logging
import threading
import time

from .cloudflare import CloudflareClient
from .config import Config
from .health_check import check_urls
from .ip_checker import get_public_ip
from .state import load_last_ip, save_last_ip

log = logging.getLogger(__name__)


class Monitor:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.stop = threading.Event()
        self.cf = CloudflareClient(cfg.api_token, cfg.zone_id, cfg.ttl, cfg.proxied)
        self.last_ip = load_last_ip(cfg.state_file)
        self._next_health = 0.0
        self._next_reconcile = 0.0  # 0 => confere o DNS já no primeiro ciclo

    def _sync(self, current: str) -> bool:
        """Atualiza todos os registros. True só se todos tiveram sucesso."""
        ok = True
        for name in self.cfg.records:
            try:
                self.cf.update_record(name, current)
            except Exception:
                log.exception("Falha ao atualizar %s", name)
                ok = False
        return ok

    def _cycle(self) -> bool:
        """Um ciclo de checagem. Retorna False se algo falhou (retry mais rápido)."""
        try:
            current = get_public_ip()
        except Exception as exc:
            log.warning("IP público indisponível: %s", exc)
            return False

        now = time.monotonic()
        changed = current != self.last_ip
        reconcile_due = self.cfg.reconcile_interval > 0 and now >= self._next_reconcile

        if changed or reconcile_due:
            if changed:
                log.info("IP mudou: %s -> %s", self.last_ip, current)
            else:
                log.info("Conferindo se o DNS ainda aponta para %s", current)
            if not self._sync(current):
                return False  # não grava estado; tenta de novo no retry
            self._next_reconcile = now + self.cfg.reconcile_interval
            if changed:
                self.last_ip = current
                try:
                    save_last_ip(self.cfg.state_file, current)
                except OSError as exc:
                    # DNS já está certo; só não persiste entre reinícios.
                    log.warning("Não foi possível gravar o estado em %s: %s", self.cfg.state_file, exc)
        else:
            log.debug("IP inalterado (%s)", current)

        return self._maybe_health_check()

    def _maybe_health_check(self) -> bool:
        """True se não havia check a fazer ou se todos passaram."""
        if not self.cfg.healthcheck_urls:
            return True
        now = time.monotonic()
        if now < self._next_health:
            return True
        healthy = check_urls(self.cfg.healthcheck_urls)
        wait = self.cfg.healthcheck_interval if healthy else self.cfg.retry_interval
        self._next_health = now + wait
        return healthy

    def run_forever(self) -> None:
        log.info(
            "Monitor iniciado (intervalo=%ss, registros=%s, último IP=%s)",
            self.cfg.check_interval, ", ".join(self.cfg.records), self.last_ip,
        )
        while not self.stop.is_set():
            try:
                ok = self._cycle()
            except Exception:
                log.exception("Erro inesperado no ciclo")
                ok = False
            wait = self.cfg.check_interval if ok else self.cfg.retry_interval
            self.stop.wait(wait)  # acorda na hora se receber SIGTERM
        log.info("Monitor encerrado")