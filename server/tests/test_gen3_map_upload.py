import io
import json
from pathlib import Path
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import quote

from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from vacuula_server.db import Base
from vacuula_server.gen3.handlers import beehive, s3_upload
from vacuula_server.handlers import app
from vacuula_server.models.robot import Robot


class Request:
    def __init__(self, headers=None, raw=None, data=None):
        self.headers = headers or {}
        self.raw = raw
        self.data = data
        self.status = None
        self.response = None

    def read_data(self):
        return self.raw

    def read_json(self):
        return self.data

    def send_ok(self, data=None):
        self.status, self.response = 200, data

    def send_created(self, data=None):
        self.status, self.response = 201, data

    def send_response_data(self, data):
        self.status, self.response = 200, json.loads(data)


def png(im):
    out = io.BytesIO()
    im.save(out, format="PNG")
    return out.getvalue()


class Gen3MapUploadTests(unittest.TestCase):
    def test_windows_accepts_run_timestamp_and_serves_both_maps(self):
        serial, run_id = "OPS12345-A1B2C3D4E5F6", "2026-12-06T22:20:04Z"
        run = {"id": run_id, "status": "done", "valid_as_persistent_map": True}
        floor = Image.new("L", (12, 12), color=0)
        trace = Image.new("L", (12, 12), color=128)
        trace.paste(100, (4, 3, 8, 7))
        trace.paste(200, (4, 7, 8, 11))
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w:gz") as tar:
            for name, content in {
                "manifest.json": json.dumps({"robot_serial": serial, "run": run}).encode(),
                "FloorMap.png": png(floor), "RunMap.png": png(trace),
            }.items():
                info = tarfile.TarInfo(name)
                info.size = len(content)
                tar.addfile(info, io.BytesIO(content))

        boundary = "D3-test-upload"
        fields = {"key": serial, "AWSAccessKeyId": "maps", "signature": run_id}
        parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                 for k, v in fields.items()]
        parts += [f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{run_id}.tgz"\r\n\r\n'.encode(),
                  archive.getvalue(), f'\r\n--{boundary}--\r\n'.encode()]
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            session.add(Robot(serial=serial, type="neato.gen3", name="Test D3"))
            session.commit()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with (patch("vacuula_server.gen3.storage.sys", SimpleNamespace(platform="win32")),
                  patch.object(s3_upload, "UPLOADS_DIR", root), patch.object(beehive, "MAPS_DIR", root / "maps"),
                  patch.object(app, "MAPS_DIR", root / "maps"),
                  patch.object(beehive, "get_session", lambda: Session(engine)),
                  patch.object(app, "get_session", lambda: Session(engine))):
                upload = Request({"Content-Type": f"multipart/form-data; boundary={boundary}"}, raw=b"".join(parts))
                s3_upload.s3_upload(upload)
                self.assertEqual(upload.status, 201)

                finish = Request({"Authorization": f"NEATOBOT {serial}:test"}, data={"success": True})
                beehive.upload_finish(finish, "maps", quote(run_id, safe=""))
                self.assertEqual(finish.status, 200)
                listing, layout, path = Request(), Request(), Request()
                app.get_maps(listing, serial)
                self.assertEqual(listing.response[0]["id"], run_id)
                app.get_map(layout, serial, run_id)
                app.get_run(path, serial, quote(run_id, safe=""))
                self.assertEqual((layout.status, path.status), (200, 200))
