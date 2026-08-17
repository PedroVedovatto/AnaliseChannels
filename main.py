import logging
import time
from datetime import datetime

import config
import storage
from ssh_collector import CollectError, collect_calls_and_channels

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("monitor")


def run():
    storage.init_db()
    logger.info("Monitor iniciado.")

    while True:
        cfg = config.load_config()

        if not cfg["host"]:
            logger.error("Host do SBC nao configurado em config.ini. Tentando novamente em 10s...")
            time.sleep(10)
            continue

        try:
            calls, channels = collect_calls_and_channels(
                host=cfg["host"],
                port=cfg["port"],
                user=cfg["user"],
                password=cfg["password"],
            )
            timestamp = datetime.now()
            storage.insert_snapshot(timestamp, calls, channels)
            logger.info("Coleta OK: calls=%s channels=%s", calls, channels)
        except CollectError as exc:
            logger.error("Falha ao coletar dados do SBC: %s", exc)
        except Exception as exc:
            logger.error("Erro inesperado na coleta: %s", exc)

        # Re-le o config a cada ciclo para pegar intervalo/credenciais atualizados
        # (ex: alterados pelo dashboard) sem precisar reiniciar o processo.
        cfg = config.load_config()
        time.sleep(cfg["interval_seconds"])


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        logger.info("Monitor encerrado pelo usuario.")
