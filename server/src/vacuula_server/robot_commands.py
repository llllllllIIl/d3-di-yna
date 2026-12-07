"""Shared request/reply transport for HTTP handlers and local controls."""
from __future__ import annotations

from vacuula_server.conn import Gen2Gen3Conn
from vacuula_server.generation import Generation, get_robot_by_serial
from vacuula_server.gen3.commands import build_command, send_chunk
from vacuula_server.gen4.handlers import robot_send_request
from vacuula_server.state import PendingRequest, pending_requests, robot_connections


def execute_robot_command(serial: str, data: dict, timeout: float = 30) -> tuple[object, int]:
    if get_robot_by_serial(serial) is None:
        return {"error": "Robot not found"}, 404
    conn = robot_connections.get(serial)
    if conn is None:
        return {"error": "Robot not connected"}, 409
    slot = PendingRequest()
    if conn.gen == Generation.GEN4:
        req_id, error = robot_send_request(conn, data, slot)
        if error:
            return {"error": "Failed to send command to robot"}, 502
    elif conn.gen == Generation.GEN3 and isinstance(conn.conn, Gen2Gen3Conn):
        # Allocate the ID and write the complete chunk without interleaving another request.
        with conn.conn.command_lock:
            req_id, message = build_command(serial, data)
            pending_requests[str(req_id)] = slot
            try:
                send_chunk(conn.conn.wfile, message)
            except (OSError, ValueError):
                pending_requests.pop(str(req_id), None)
                return {"error": "Failed to send command to robot"}, 502
    else:
        return {"error": "Unsupported robot generation"}, 400
    try:
        if slot.event.wait(timeout):
            return slot.content, slot.status
        return {"error": "Robot did not answer in time"}, 504
    finally:
        pending_requests.pop(str(req_id), None)
