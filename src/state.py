import json
import logging
import os
import tempfile
from pathlib import Path

log = logging.getLogger(__name__)


def load_last_ip(path: Path) -> str | None:
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        return None
    except (json.JSONDecodeError, UnicodeDecodeError, OSError) as exc:
        log.warning("Estado ilegível (%s); será tratado como primeiro run", exc)
        return None
    ip = data.get("ip") if isinstance(data, dict) else None
    if not isinstance(ip, str):
        log.warning("Estado em formato inesperado em %s; será tratado como primeiro run", path)
        return None
    return ip


def save_last_ip(path: Path, ip: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump({"ip": ip}, f)
        os.replace(tmp, path)
    except Exception:
        os.unlink(tmp)
        raise