"""Entry point for the Android foreground service's private Python process."""

import errno
import ipaddress
import os
from pathlib import Path
import socket
import threading


_servers = []


def check_port(address: str) -> int:
    for port in (335, 443):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            try:
                listener.bind((address, port))
            except OSError as error:
                if error.errno not in (errno.EACCES, errno.EPERM, errno.EADDRINUSE):
                    raise
            else:
                return port
    raise RuntimeError("Android non rende disponibili le porte 335 o 443 sulla Wi-Fi.")


def start(base_dir: str, address: str, timezone: str, port: int) -> None:
    if _servers:
        raise RuntimeError("Server già in esecuzione.")
    host = ipaddress.IPv4Address(address)
    if not any(host in ipaddress.IPv4Network(block) for block in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
        raise ValueError("Il server richiede un indirizzo Wi-Fi privato.")
    if port not in (335, 443):
        raise ValueError("Porta Gen3 non supportata.")
    base = Path(base_dir).resolve()
    os.environ.update({
        "VACUULA_BASE_DIR": str(base), "HOST_IP": address, "GEN3_PORT": str(port),
        "VACUULA_PORT": "8050", "GEN3_ENABLED": "True", "GEN4_ENABLED": "False",
        "MDNS_ENABLED": "False", "HA_INGRESS": "False", "TZ": timezone,
    })

    from alembic import command
    from alembic.config import Config
    from vacuula_server.constants import ALEMBIC_INI
    from vacuula_server.db import check_db_is_up_to_date
    from vacuula_server.gen3.init import create_server as create_gen3_server
    from vacuula_server.handlers.init import create_server as create_web_server

    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    check_db_is_up_to_date()

    robot_server = create_gen3_server()
    try:
        web_server = create_web_server()
    except Exception:
        robot_server.server_close()
        raise

    for listener in (robot_server, web_server):
        thread = threading.Thread(target=listener.serve_forever, daemon=True)
        thread.start()
        _servers.append(listener)


def stop() -> None:
    if not _servers:
        return

    from vacuula_server.gen3.manual_drive import manual_drive

    try:
        manual_drive.close_all()
    finally:
        for listener in _servers:
            listener.shutdown()
            listener.server_close()
        _servers.clear()
