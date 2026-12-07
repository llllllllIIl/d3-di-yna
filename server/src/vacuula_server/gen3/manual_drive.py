"""Authenticated Neato /drive connection, with an independent movement lease.

Protocol reference: FHEM 70_BOTVAC.pm wsHandshake / wsCombo and Vacuula issue #79.
No TestMode or SetMotor commands are used.
"""
from __future__ import annotations

import atexit
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import hmac
import ipaddress
import json
import secrets
import threading
import time
from typing import Callable

import websocket

COMBOS = frozenset({"forward", "back", "arc-left", "arc-right", "pivot-left", "pivot-right", "stop"})
CLEANING_MODE_COMMANDS = {1: "eco-on", 2: "turbo-on"}
MOVEMENT_LEASE_S = 0.8
SESSION_IDLE_S = 20


class ControlError(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def drive_headers(serial: str, secret: str, date: str) -> dict[str, str]:
    message = f"{serial.lower()}\n{date}\n".encode()
    signature = hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()
    return {"Date": date, "Authorization": f"NEATOAPP {signature}"}


def validate_endpoint(info: dict) -> tuple[str, int]:
    try:
        address = ipaddress.ip_address(info["ip_address"])
        port = int(info["port"])
    except (KeyError, TypeError, ValueError):
        raise ControlError("Il robot non ha fornito un indirizzo di guida valido.", 502)
    if address.version != 4 or not address.is_private or address.is_loopback or address.is_unspecified or address.is_multicast:
        raise ControlError("La guida richiede l'indirizzo IPv4 locale del robot.", 502)
    if port != 8081:
        raise ControlError("Porta di guida non riconosciuta: verificare il firmware.", 502)
    return str(address), port


@dataclass
class DriveSession:
    socket: object
    token: str
    last_activity: float
    expires: float
    sequence: int = -1
    moving: bool = False
    deadline: float = 0
    lock: threading.Lock = field(default_factory=threading.Lock)


class ManualDrive:
    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        self.sessions: dict[str, DriveSession] = {}
        self.lock = threading.RLock()
        self.opening: set[str] = set()
        self.watchdog_started = False

    def reserve(self, serial: str) -> None:
        with self.lock:
            self.expire()
            if serial in self.sessions or serial in self.opening:
                raise ControlError("Il telecomando è già aperto. Usa Arresta per liberarlo.")
            self.opening.add(serial)

    def cancel_reservation(self, serial: str) -> None:
        with self.lock:
            self.opening.discard(serial)

    def attach(self, serial: str, sock: object, valid_for: float = 120, background: bool = True) -> dict:
        now = self.clock()
        with self.lock:
            self.opening.discard(serial)
            self.sessions[serial] = DriveSession(sock, secrets.token_urlsafe(32), now, now + min(valid_for, 600))
            session = self.sessions[serial]
            if background and not self.watchdog_started:
                self.watchdog_started = True
                threading.Thread(target=self._watchdog, daemon=True, name="drive-watchdog").start()
        if background:
            threading.Thread(target=self._receive, args=(serial, session), daemon=True, name="drive-replies").start()
        return {"session": session.token, "lease_ms": int(MOVEMENT_LEASE_S * 1000)}

    def command(self, serial: str, token: str, combo: str, sequence: int) -> dict:
        if not isinstance(combo, str) or combo not in COMBOS or type(sequence) is not int or sequence < 0 or sequence > 2**53 - 1:
            raise ControlError("Comando di guida non valido.", 400)
        with self.lock:
            self.expire()
            session = self.sessions.get(serial)
            if not session or not isinstance(token, str) or not token.isascii() or not secrets.compare_digest(token, session.token):
                raise ControlError("Telecomando scaduto o disconnesso. Riaprilo.")
            if sequence <= session.sequence:
                return {"accepted": False, "reason": "out_of_order"}
            session.sequence = sequence
            try:
                with session.lock:
                    session.socket.send(json.dumps({"combo": combo}))
            except (OSError, websocket.WebSocketException):
                self._close(serial)
                raise ControlError("Connessione di guida interrotta.", 502)
            session.last_activity = self.clock()
            session.moving = combo != "stop"
            session.deadline = session.last_activity + MOVEMENT_LEASE_S
            return {"accepted": True}

    def stop(self, serial: str) -> None:
        with self.lock:
            self._close(serial)

    def stop_owned(self, serial: str, token: str) -> None:
        with self.lock:
            session = self.sessions.get(serial)
            if session and isinstance(token, str) and token.isascii() and secrets.compare_digest(token, session.token):
                self._close(serial)

    def _close(self, serial: str) -> None:
        session = self.sessions.pop(serial, None)
        if session is None:
            return
        with session.lock:
            try:
                session.socket.send('{"combo":"stop"}')
            except (OSError, websocket.WebSocketException):
                pass
            try:
                session.socket.close(timeout=0.1)
            except (OSError, websocket.WebSocketException):
                pass

    def expire(self) -> None:
        now = self.clock()
        with self.lock:
            for serial, session in list(self.sessions.items()):
                if (session.moving and now >= session.deadline) or now >= session.expires or now - session.last_activity >= SESSION_IDLE_S:
                    self._close(serial)

    def _watchdog(self) -> None:
        while True:
            time.sleep(0.05)
            self.expire()

    def _receive(self, serial: str, session: DriveSession) -> None:
        while True:
            with self.lock:
                if self.sessions.get(serial) is not session:
                    return
            try:
                if not session.socket.recv():
                    break
            except websocket.WebSocketTimeoutException:
                continue
            except (OSError, websocket.WebSocketException):
                break
        with self.lock:
            if self.sessions.get(serial) is session:
                self._close(serial)

    def close_all(self) -> None:
        with self.lock:
            for serial in list(self.sessions):
                self._close(serial)


manual_drive = ManualDrive()
atexit.register(manual_drive.close_all)


def _apply_cleaning_mode(serial: str, sock, mode: int, execute_robot_command: Callable) -> int | None:
    sock.send(json.dumps({"command": CLEANING_MODE_COMMANDS[mode]}))
    for attempt in range(3):
        state, status = execute_robot_command(serial, {"cmd": "getRobotState"}, timeout=1)
        if status != 200:
            return None
        if isinstance(state, (str, bytes)):
            state = json.loads(state)
        cleaning = state.get("cleaning") if isinstance(state, dict) else None
        observed = cleaning.get("mode") if isinstance(cleaning, dict) else None
        if observed == mode or attempt == 2:
            return observed if type(observed) is int and observed in CLEANING_MODE_COMMANDS else None
        time.sleep(0.15)


def open_robot_drive(serial: str, *, cleaning_mode: int | None = None) -> dict:
    # Imports here keep protocol/lease tests independent of the database and HTTP server.
    from vacuula_server.generation import get_gen3_robot_data, get_robot_by_serial
    from vacuula_server.robot_commands import execute_robot_command

    if cleaning_mode is not None and (type(cleaning_mode) is not int or cleaning_mode not in CLEANING_MODE_COMMANDS):
        raise ControlError("Scegli Eco o Turbo per la guida.", 400)
    robot = get_robot_by_serial(serial)
    if robot is None or robot.type != "neato.gen3":
        raise ControlError("Il telecomando è disponibile per Neato D3–D7.", 400)
    secret = get_gen3_robot_data(serial)
    if not secret or not secret.password:
        raise ControlError("Chiave del robot assente: completare l'installer Vacuula.")
    manual_drive.reserve(serial)
    try:
        state, status = execute_robot_command(serial, {"cmd": "getRobotState"}, timeout=5)
        if isinstance(state, (str, bytes)):
            state = json.loads(state)
        if status != 200:
            raise ControlError("Il robot non risponde. Controlla Wi-Fi e server.", status)
        if not isinstance(state, dict) or state.get("result") != "ok":
            raise ControlError("Il D3 non ha restituito il suo stato.", 502)
        if state.get("state") != 1 or state.get("error"):
            raise ControlError("Ferma la pulizia e attendi che il robot sia inattivo.")
        details = state.get("details")
        if not isinstance(details, dict) or details.get("isDocked") is not False or details.get("isCharging") is not False:
            raise ControlError("Sposta il D3 dalla base prima di aprire la guida.")
        info, status = execute_robot_command(serial, {"cmd": "getRobotManualCleaningInfo"}, timeout=5)
        if isinstance(info, (str, bytes)):
            info = json.loads(info)
        if status != 200 or not isinstance(info, dict) or info.get("result") != "ok":
            raise ControlError("Il firmware non ha aperto la guida manuale.", 502)
        data = info.get("data", {})
        host, port = validate_endpoint(data)
        date = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")
        url = f"ws://{host}:{port}/drive"
        try:
            sock = websocket.create_connection(url, header=drive_headers(serial, secret.password, date),
                origin=url, timeout=2, enable_multithread=True, http_no_proxy=[host])
            sock.settimeout(0.2)
        except (OSError, websocket.WebSocketException):
            raise ControlError("Impossibile aprire la guida Wi-Fi del robot.", 502)
        valid_for = data.get("valid_for_seconds", 120)
        if not isinstance(valid_for, (float, int)) or valid_for <= 0:
            valid_for = 120
        try:
            if cleaning_mode is not None:
                observed = _apply_cleaning_mode(serial, sock, cleaning_mode, execute_robot_command)
                return {**manual_drive.attach(serial, sock, valid_for), "cleaning_mode": observed}
            return manual_drive.attach(serial, sock, valid_for)
        except (OSError, ValueError, websocket.WebSocketException):
            sock.close(timeout=0.1)
            raise ControlError("Il D3 non ha completato l'apertura della guida.", 502)
    finally:
        manual_drive.cancel_reservation(serial)
