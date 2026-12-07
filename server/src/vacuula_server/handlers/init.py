from __future__ import annotations
import logging
from vacuula_server.handlers.router import RouterHandler
import threading

from vacuula_server.env import HOST_IP, VACUULA_PORT
from vacuula_server.logger import LoggingThreadingHTTPServer

logger = logging.getLogger(__name__)

def create_server():
    return LoggingThreadingHTTPServer((HOST_IP, VACUULA_PORT), RouterHandler)


def start():
    http_server = create_server()
    http_thread = threading.Thread(target=http_server.serve_forever, daemon=True)
    http_thread.start()

    logger.info("Vacuula Server listening on http://%s:%d", HOST_IP, VACUULA_PORT)


