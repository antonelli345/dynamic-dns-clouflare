import logging
import requests

log = logging.getLogger(__name__)
API = "https://api.cloudflare.com/client/v4"


class CloudflareClient:
    def __init__(self, token: str, zone_id: str, ttl: int | None, proxied: bool | None):
        # None em ttl/proxied = manter o valor atual de cada registro.
        self.zone_id, self.ttl, self.proxied = zone_id, ttl, proxied
        self.s = requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {token}"})

    def _req(self, method: str, path: str, **kw) -> dict:
        r = self.s.request(method, f"{API}{path}", timeout=10, **kw)
        try:
            data = r.json()
        except ValueError:
            r.raise_for_status()
            raise RuntimeError(f"Cloudflare API: resposta não-JSON (HTTP {r.status_code})")
        if not r.ok or not data.get("success"):
            errors = "; ".join(
                f"[{e.get('code')}] {e.get('message')}" for e in data.get("errors") or []
            ) or "sem detalhes"
            raise RuntimeError(f"Cloudflare API HTTP {r.status_code} em {method} {path}: {errors}")
        return data

    def update_record(self, name: str, ip: str) -> bool:
        """Atualiza todos os registros A com esse nome. Levanta erro se algum falhar."""
        res = self._req(
            "GET", f"/zones/{self.zone_id}/dns_records",
            params={"name": name, "type": "A"},
        )["result"]
        if not res:
            raise RuntimeError(f"Registro A '{name}' não existe na zona")

        failures = []
        for rec in res:
            if rec["content"] == ip:
                log.info("%s (%s) já aponta para %s", name, rec["id"], ip)
                continue
            try:
                self._req(
                    "PATCH", f"/zones/{self.zone_id}/dns_records/{rec['id']}",
                    json={
                        "content": ip,
                        "ttl": rec["ttl"] if self.ttl is None else self.ttl,
                        "proxied": rec["proxied"] if self.proxied is None else self.proxied,
                    },
                )
                log.info("%s (%s) atualizado: %s -> %s", name, rec["id"], rec["content"], ip)
            except Exception as exc:
                log.error("Falha ao atualizar %s (%s): %s", name, rec["id"], exc)
                failures.append(rec["id"])
        if failures:
            raise RuntimeError(f"{len(failures)} registro(s) de '{name}' não atualizado(s)")
        return True
