from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from vacuula_server.handlers import router


class WebRequest(router.RouterHandler):
    def do_GET(self):
        self.serve_web()

    def log_message(self, *_):
        pass


class WebCacheTests(unittest.TestCase):
    def test_hot_web_deploy_invalidates_cached_dashboard(self):
        with tempfile.TemporaryDirectory() as temporary, ThreadingHTTPServer(("127.0.0.1", 0), WebRequest) as server:
            root = Path(temporary).resolve()
            index = root / "index.html"
            index.write_bytes(b"old dashboard")

            def read(etag=None):
                client = HTTPConnection(*server.server_address, timeout=3)
                try:
                    headers = {"If-None-Match": etag} if etag else {}
                    client.request("GET", "/control", headers=headers)
                    reply = client.getresponse()
                    return reply.status, reply.getheader("ETag"), reply.read()
                finally:
                    client.close()

            worker = threading.Thread(target=server.serve_forever)
            with patch.multiple(router, WEB_ROOT=root, WEB_ROOT_RESOLVED=root):
                worker.start()
                try:
                    status, etag, body = read()
                    self.assertEqual((status, body), (200, b"old dashboard"))
                    self.assertEqual(read(etag), (304, etag, b""))

                    replacement = root / "index.next"
                    replacement.write_bytes(b"new dashboard")
                    previous = index.stat()
                    os.utime(replacement, ns=(previous.st_atime_ns, previous.st_mtime_ns + 1_000_000_000))
                    replacement.replace(index)

                    status, new_etag, body = read(etag)
                    self.assertEqual((status, body), (200, b"new dashboard"))
                    self.assertNotEqual(new_etag, etag)
                finally:
                    server.shutdown()
                    worker.join()
