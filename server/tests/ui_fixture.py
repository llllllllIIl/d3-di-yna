"""UI-only fixture: localhost:8061, in-memory robot, never contacts a Neato.

This separate test process serves the production bundle with a visible
simulation banner. It is not started by the Windows launcher.
"""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[1] / "web"
SERIAL = "D3-SIMULATO"
COMMANDS = []
AUDIO_ID = "a" * 32
robot_state = 1
robot_error = None
audio_job = None
rave_job = None
connected = True
map_data = {
    "width": 20, "height": 16, "downsample": 1, "map_type": "floor",
    "legend": {"0": "unknown", "1": "floor", "2": "wall"},
    "rle": [[2, 20]] + [[2, 1], [1, 18], [2, 1]] * 14 + [[2, 20]],
    "metadata": {"resolution": 1, "origin_x": 0, "origin_y": 0},
    "img_size": [20, 16], "in_maps_list": True, "base": [5, 5, 0],
}


class Fixture(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, *args):
        pass

    def reply(self, data, status=200):
        content = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.path == "/api/server":
            return self.reply({"version": "1.1.1+d3", "min_installer_version": "1.1.0-b3", "gen3_port": 335,
                "gen4_port": 3443, "timezone": "Europe/Rome", "utc_offset_minutes": 60, "ha_ingress": False})
        if self.path == "/api/robots":
            return self.reply({SERIAL: {"name": "D3 simulato", "connected": connected, "type": "neato.gen3", "installed_with": "1.1.1"}})
        if self.path == "/api/fixture-commands":
            return self.reply(COMMANDS)
        if self.path.startswith("/api/robot/") and self.path.endswith("/audio"):
            return self.reply({"items": [{"id": AUDIO_ID, "name": "MOSHI MOSHI.wav", "duration": 16.6}],
                "original_speaker": {"available": True, "job": audio_job},
                "speech": {"available": True, "reason": "Voce simulata"},
                "rave": {"available": True, "title": "Welcome to the Thunderdome", "duration": 270.013, "job": rave_job}})
        if self.path.endswith("/maps"):
            return self.reply([{"id": "mappa-prova", "name": "Mappa demo", "enabled": True}])
        if self.path.endswith("/maps/mappa-prova"):
            return self.reply(map_data)
        if self.path.endswith("/connect") or self.path == "/api/events":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            try:
                for _ in range(60):
                    self.wfile.write(b": fixture\n\n")
                    self.wfile.flush()
                    time.sleep(1)
            except (OSError, ConnectionError):
                pass
            return
        if self.path.startswith("/api/"):
            return self.reply([])
        if self.path.split("?", 1)[0] in ("/", "/control", "/demo", "/audio", "/map", "/more", "/camera", "/personalizza"):
            html = (ROOT / "index.html").read_text(encoding="utf-8")
            html = html.replace("<body>", '<body><div style="position:fixed;z-index:99999;left:0;bottom:0;background:#9b1c31;color:white;font:10px sans-serif;padding:2px;pointer-events:none">SIMULAZIONE LOCALE</div>')
            content = html.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return
        super().do_GET()

    def do_POST(self):
        global robot_state, robot_error, audio_job, rave_job, connected
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        COMMANDS.append({"path": self.path, "body": body})
        if self.path == "/api/fixture-connected":
            connected = body["connected"]
            return self.reply({"connected": connected})
        if self.path == "/api/fixture-error":
            robot_error = body.get("error")
            return self.reply({"error": robot_error})
        if self.path.endswith("/drive/session"):
            return self.reply({"session": "simulation-only", "lease_ms": 800, "cleaning_mode": body.get("cleaning_mode")})
        if self.path.endswith("/command"):
            command = body.get("cmd")
            if command == "getRobotState":
                current = 4 if robot_error else robot_state
                return self.reply({"version": 1, "result": "ok", "data": {}, "state": current, "action": 0, "error": robot_error,
                    "availableCommands": {"start": current == 1, "stop": current in (2, 3),
                                          "pause": current == 2, "resume": current == 3, "goToBase": current != 4},
                    "details": {"charge": 84, "isCharging": False, "isDocked": False, "isScheduleEnabled": False},
                    "availableServices": {}, "meta": {"modelName": "BotVacD3Connected", "firmware": "4.5.3-189"}})
            transitions = {"startCleaning": 2, "pauseCleaning": 3, "resumeCleaning": 2, "stopCleaning": 1, "sendToBase": 1}
            if command in transitions:
                robot_state = transitions[command]
        if self.path.endswith((f"/audio/{AUDIO_ID}/play", "/audio/speak")):
            audio_job = {"state": "playing", "phase": "playback", "message": "Riproduzione simulata."}
            return self.reply(audio_job)
        if self.path.endswith("/audio/stop"):
            audio_job = {"state": "stopped", "message": "Audio fermato."}
            return self.reply({"job": audio_job})
        if self.path.endswith("/rave/start"):
            rave_job = {"active": True, "move": body["move"], "part": 1, "total": 11, "message": "Brano simulato · 1/11"}
            return self.reply(rave_job)
        if self.path.endswith("/rave/stop"):
            rave_job = {**rave_job, "active": False, "message": "Riproduzione simulata fermata."}
            return self.reply({"job": rave_job})
        return self.reply({"result": "ok", "accepted": True})


if __name__ == "__main__":
    print("UI fixture only: http://127.0.0.1:8061/", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8061), Fixture).serve_forever()
