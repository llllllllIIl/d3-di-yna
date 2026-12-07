import io
import unittest
from unittest.mock import patch

from vacuula_server.handlers.control import post_drive_command, post_drive_session, post_drive_stop


class Request:
    def __init__(self, body=b"{}", origin="http://localhost:8050"):
        self.headers = {"Host": "localhost:8050", "Origin": origin, "Content-Length": str(len(body))}
        self.rfile = io.BytesIO(body)
        self.status = None
        self.body = None

    def send_ok(self, body):
        self.status, self.body = 200, body

    def send_error_response(self, status, body):
        self.status, self.body = status, body

    def send_bad_request(self, body):
        self.send_error_response(400, body)


class HandlerTests(unittest.TestCase):
    def test_drive_session_passes_the_selected_profile(self):
        req = Request(b'{"cleaning_mode":1}')
        result = {"session": "local", "cleaning_mode": 1}
        with patch("vacuula_server.handlers.control.open_robot_drive", return_value=result) as open_drive:
            post_drive_session(req, "d3")
            open_drive.assert_called_once_with("d3", cleaning_mode=1)
        self.assertEqual((req.status, req.body), (200, result))

    def test_foreign_origin_cannot_open_a_drive_session(self):
        req = Request(origin="https://another-site.example")
        with patch("vacuula_server.handlers.control.open_robot_drive") as open_drive:
            post_drive_session(req, "d3")
            open_drive.assert_not_called()
        self.assertEqual(req.status, 403)

    def test_invalid_request_cannot_reach_the_drive(self):
        for body in [b"null", b"[]", b"wrong", b"x" * 1025]:
            req = Request(body)
            with patch("vacuula_server.handlers.control.manual_drive") as drive:
                post_drive_command(req, "d3")
                drive.command.assert_not_called()
            self.assertEqual(req.status, 400)

    def test_background_cleanup_only_stops_its_own_token(self):
        req = Request(b'{"session":"old-token"}')
        with patch("vacuula_server.handlers.control.manual_drive") as drive:
            post_drive_stop(req, "d3")
            drive.stop_owned.assert_called_once_with("d3", "old-token")
            drive.stop.assert_not_called()

    def test_emergency_stop_is_explicit(self):
        req = Request(b'{"emergency":true}')
        with patch("vacuula_server.handlers.control.manual_drive") as drive:
            post_drive_stop(req, "d3")
            drive.stop.assert_called_once_with("d3")


if __name__ == "__main__":
    unittest.main()
