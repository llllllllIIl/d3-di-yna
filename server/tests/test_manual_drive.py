import json
import unittest

from vacuula_server.gen3.manual_drive import ControlError, ManualDrive, _apply_cleaning_mode, drive_headers, validate_endpoint


class Socket:
    def __init__(self):
        self.messages = []
        self.closed = False
        self.fail = False

    def send(self, payload):
        if self.fail:
            raise OSError("Disconnected")
        self.messages.append(json.loads(payload))

    def close(self, **kwargs):
        self.closed = True


class ManualDriveTests(unittest.TestCase):
    def setUp(self):
        self.time = 100.0
        self.drive = ManualDrive(clock=lambda: self.time)
        self.socket = Socket()
        self.token = self.drive.attach("d3", self.socket, background=False)["session"]

    def tearDown(self):
        self.drive.close_all()

    def test_network_loss_stops_without_any_browser_stop_request(self):
        self.drive.command("d3", self.token, "forward", 1)
        self.time += 0.81
        self.drive.expire()
        self.assertEqual(self.socket.messages[-1], {"combo": "stop"})
        self.assertTrue(self.socket.closed)
        with self.assertRaises(ControlError):
            self.drive.command("d3", self.token, "forward", 2)

    def test_delayed_movement_cannot_undo_a_release(self):
        self.drive.command("d3", self.token, "forward", 1)
        self.drive.command("d3", self.token, "stop", 3)
        result = self.drive.command("d3", self.token, "forward", 2)
        self.assertFalse(result["accepted"])
        self.assertEqual(self.socket.messages, [{"combo": "forward"}, {"combo": "stop"}])

    def test_heartbeat_renews_lease_but_not_indefinitely_after_loss(self):
        self.drive.command("d3", self.token, "forward", 1)
        self.time += 0.5
        self.drive.command("d3", self.token, "forward", 2)
        self.time += 0.5
        self.drive.expire()
        self.assertFalse(self.socket.closed)
        self.time += 0.31
        self.drive.expire()
        self.assertTrue(self.socket.closed)

    def test_two_browsers_cannot_open_the_same_robot(self):
        with self.assertRaises(ControlError):
            self.drive.reserve("d3")
        self.drive.reserve("other")
        with self.assertRaises(ControlError):
            self.drive.reserve("other")
        self.drive.cancel_reservation("other")
        self.drive.reserve("other")

    def test_old_page_cleanup_cannot_stop_a_new_session(self):
        self.drive.stop("d3")
        new_socket = Socket()
        new_token = self.drive.attach("d3", new_socket, background=False)["session"]
        self.drive.stop_owned("d3", self.token)
        self.assertFalse(new_socket.closed)
        self.drive.command("d3", new_token, "back", 1)

    def test_invalid_tokens_and_combos_do_not_move(self):
        for token, combo, sequence in [("wrong", "forward", 1), ("à", "forward", 1),
                (self.token, [], 1), (self.token, "shutdown", 1), (self.token, "forward", True)]:
            with self.subTest(combo=combo, token=token):
                with self.assertRaises(ControlError):
                    self.drive.command("d3", token, combo, sequence)
        self.assertEqual(self.socket.messages, [])

    def test_write_failure_invalidates_the_session(self):
        self.socket.fail = True
        with self.assertRaises(ControlError):
            self.drive.command("d3", self.token, "forward", 1)
        self.assertTrue(self.socket.closed)
        self.assertNotIn("d3", self.drive.sessions)

    def test_expired_authentication_closes_the_socket(self):
        self.drive.stop("d3")
        sock = Socket()
        self.drive.attach("d3", sock, valid_for=1, background=False)
        self.time += 1.1
        self.drive.expire()
        self.assertTrue(sock.closed)

    def test_endpoint_is_robot_local_ipv4_on_expected_port(self):
        self.assertEqual(validate_endpoint({"ip_address": "192.168.1.20", "port": 8081}), ("192.168.1.20", 8081))
        for host, port in [("127.0.0.1", 8081), ("8.8.8.8", 8081), ("0.0.0.0", 8081),
                ("192.168.1.20", 22), ("example.com", 8081), ("::1", 8081)]:
            with self.subTest(host=host, port=port):
                with self.assertRaises(ControlError):
                    validate_endpoint({"ip_address": host, "port": port})

    def test_authentication_is_case_normalized_and_time_bound(self):
        first = drive_headers("OPSABC-DEF", "secret", "Sun, 29 Nov 2026 12:00:00 GMT")
        self.assertEqual(first, drive_headers("opsabc-def", "secret", first["Date"]))
        self.assertNotEqual(first["Authorization"], drive_headers("OPSABC-DEF", "secret", "Sun, 29 Nov 2026 12:00:01 GMT")["Authorization"])

    def test_selected_aspiration_profile_uses_a_firmware_command_and_reports_observed_mode(self):
        for mode, command in [(1, "eco-on"), (2, "turbo-on")]:
            with self.subTest(mode=mode):
                reply = lambda serial, body, timeout: ({"cleaning": {"mode": mode}}, 200)
                self.assertEqual(_apply_cleaning_mode("d3", self.socket, mode, reply), mode)
                self.assertEqual(self.socket.messages[-1], {"command": command})

    def test_unavailable_mode_read_is_reported_as_unconfirmed(self):
        reply = lambda serial, body, timeout: ({"error": "timeout"}, 504)
        self.assertIsNone(_apply_cleaning_mode("d3", self.socket, 1, reply))


if __name__ == "__main__":
    unittest.main()
