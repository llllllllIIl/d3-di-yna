from __future__ import annotations
import logging
import sys
from vacuula_server.env import GEN3_PORT, HOST_IP
from vacuula_server.handlers.router import RouterHandler
from vacuula_server.logger import LoggingThreadingHTTPServer
from vacuula_server.tls import create_ssl_context
import threading

logger = logging.getLogger(__name__)

def create_server(*, port: int = GEN3_PORT):
    context = create_ssl_context()
    if sys.platform == "win32":
        # SSL_OP_DONT_INSERT_EMPTY_FRAGMENTS. The Gen3 uploader can mistake an
        # empty TLS 1.0 record for EOF on Windows (vacuula/vacuula#59).
        # Apply the workaround only to this Gen3 listener.
        context.options |= 0x00000800
    https_server_1 = LoggingThreadingHTTPServer((HOST_IP, port), RouterHandler)
    try:
        https_server_1.socket = context.wrap_socket(https_server_1.socket, server_side=True)
    except Exception:
        https_server_1.server_close()
        raise
    return https_server_1


def start():
    https_server_1 = create_server()
    https_1_thread = threading.Thread(target=https_server_1.serve_forever, daemon=True)
    https_1_thread.start()
    logger.info("Gen3 listening on https://%s:%d", HOST_IP, GEN3_PORT)


