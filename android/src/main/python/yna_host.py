"""Entry point for the Android foreground service's private Python process."""

import errno
import ipaddress
import os
from pathlib import Path
import socket
import threading


DIRECT_PORTS = (335, 443)
RELAY_PORT = 8335
GEN3_PORTS = (*DIRECT_PORTS, RELAY_PORT)
_servers = []


def check_port(address: str, preferred_port: int = 0) -> int:
    for port in sorted(GEN3_PORTS, key=lambda port: port != preferred_port):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            try:
                listener.bind((address, port))
            except OSError as error:
                if error.errno not in (errno.EACCES, errno.EPERM, errno.EADDRINUSE):
                    raise
            else:
                return port
    return 0


def start(base_dir: str, address: str, timezone: str, port: int) -> int:
    if _servers:
        raise RuntimeError("Server già in esecuzione.")
    host = ipaddress.IPv4Address(address)
    if not any(host in ipaddress.IPv4Network(block) for block in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
        raise ValueError("Il server richiede un indirizzo Wi-Fi privato.")
    if port not in GEN3_PORTS:
        raise ValueError("Porta Gen3 non supportata.")
    # The D3 still connects to a three-digit port at the LAN relay.
    robot_port = DIRECT_PORTS[0] if port == RELAY_PORT else port
    base = Path(base_dir).resolve()
    os.environ.update({
        "VACUULA_BASE_DIR": str(base), "HOST_IP": address, "GEN3_PORT": str(robot_port),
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

    robot_server = create_gen3_server(port=port)
    try:
        web_server = create_web_server()
    except Exception:
        robot_server.server_close()
        raise

    for listener in (robot_server, web_server):
        thread = threading.Thread(target=listener.serve_forever, daemon=True)
        thread.start()
        _servers.append(listener)
    return robot_port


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
