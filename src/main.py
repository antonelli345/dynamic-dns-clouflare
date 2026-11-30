import logging
import signal
import sys
from pathlib import Path

from urllib3.util import connection

ROOT = Path(__file__).resolve().parent.parent

# Permite rodar tanto `python -m src.main` quanto `python src/main.py`.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import load_config  # noqa: E402
from src.monitor import Monitor  # noqa: E402


def _load_dotenv() -> None:
    """Carrega o .env da raiz do projeto, sem sobrescrever variáveis já definidas."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        if (ROOT / ".env").exists():
            logging.getLogger(__name__).warning(
                "python-dotenv não instalado neste Python (%s); o .env será ignorado. "
                "Use o Python do .venv ou rode: pip install -r requirements.txt",
                sys.executable,
            )
        return
    load_dotenv(ROOT / ".env", override=False)


def _force_ipv4() -> None:
    """Usa só IPv4 nas conexões HTTP.

    O programa só atualiza registros A. Sem isto, se o IPv6 da rede não funcionar,
    cada endereço IPv6 é tentado até o tempo limite antes de usar o IPv4.
    """
    connection.HAS_IPV6 = False


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    log = logging.getLogger(__name__)
    _load_dotenv()
    _force_ipv4()
    try:
        monitor = Monitor(load_config())
    except Exception:
        log.exception("Falha ao iniciar")
        return 1

    def _shutdown(signum, _frame):
        log.info("Sinal %s recebido, encerrando...", signum)
        monitor.stop.set()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    monitor.run_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
