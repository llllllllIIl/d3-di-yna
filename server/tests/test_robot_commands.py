from concurrent.futures import ThreadPoolExecutor
import io
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from vacuula_server.conn import Gen2Gen3Conn
from vacuula_server.generation import Generation
from vacuula_server.gen3 import commands
from vacuula_server import robot_commands


class TransportTests(unittest.TestCase):
    def test_concurrent_requests_keep_payload_and_request_id_together(self):
        with patch.object(commands, "sign_cmd", side_effect=lambda serial, payload: payload):
            with ThreadPoolExecutor(max_workers=8) as pool:
                replies = list(pool.map(lambda _: commands.build_command("d3", {"cmd": "getRobotState"}), range(100)))
        self.assertEqual(len({req_id for req_id, _ in replies}), 100)
        for req_id, payload in replies:
            self.assertEqual(json.loads(payload)["reqId"], str(req_id))

    def test_reply_is_delivered_and_pending_slot_is_removed(self):
        pending = {}
        conn = SimpleNamespace(gen=Generation.GEN3, conn=Gen2Gen3Conn("", io.BytesIO()))
        def reply(*args):
            pending["61"].fulfill(b'{"result":"ok"}', 200)
        with patch.object(robot_commands, "get_robot_by_serial", return_value=object()), \
             patch.object(robot_commands, "robot_connections", {"d3": conn}), \
             patch.object(robot_commands, "pending_requests", pending), \
             patch.object(robot_commands, "build_command", return_value=(61, b"{}")), \
             patch.object(robot_commands, "send_chunk", side_effect=reply):
            content, status = robot_commands.execute_robot_command("d3", {"cmd": "getRobotState"})
        self.assertEqual((content, status), (b'{"result":"ok"}', 200))
        self.assertEqual(pending, {})

    def test_timeout_does_not_leave_a_pending_request(self):
        pending = {}
        conn = SimpleNamespace(gen=Generation.GEN3, conn=Gen2Gen3Conn("", io.BytesIO()))
        with patch.object(robot_commands, "get_robot_by_serial", return_value=object()), \
             patch.object(robot_commands, "robot_connections", {"d3": conn}), \
             patch.object(robot_commands, "pending_requests", pending), \
             patch.object(robot_commands, "build_command", return_value=(62, b"{}")):
            _, status = robot_commands.execute_robot_command("d3", {"cmd": "getRobotState"}, timeout=0)
        self.assertEqual(status, 504)
        self.assertEqual(pending, {})


if __name__ == "__main__":
    unittest.main()
