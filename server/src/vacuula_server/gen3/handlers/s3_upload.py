from __future__ import annotations
import io
import logging
import re
import tarfile
from typing import TYPE_CHECKING

from vacuula_server.constants import UPLOADS_DIR
from vacuula_server.gen3.storage import storage_name, upload_folder

if TYPE_CHECKING:
    from vacuula_server.handlers.router import RouterHandler

logger = logging.getLogger(__name__)

def parse_multipart_form_data(body: bytes, boundary: str) -> tuple[dict, bytes | None, str | None]:
    boundary_bytes = boundary.encode()
    parts = body.split(b'--' + boundary_bytes)
    form_data = {}
    file_data = None
    filename = None

    for part in parts[1:-1]:
        if not part.strip():
            continue
        try:
            header_end = part.find(b'\r\n\r\n')
            if header_end == -1:
                header_end = part.find(b'\n\n')
                headers_section = part[:header_end].decode('utf-8', errors='ignore')
                content = part[header_end+2:]
            else:
                headers_section = part[:header_end].decode('utf-8', errors='ignore')
                content = part[header_end+4:]
        except Exception:
            continue

        if content.endswith(b'\r\n'):
            content = content[:-2]
        elif content.endswith(b'\n'):
            content = content[:-1]

        disposition_match = re.search(r'name="([^"]+)"', headers_section)
        filename_match = re.search(r'filename="([^"]+)"', headers_section)

        if disposition_match:
            field_name = disposition_match.group(1)
            if filename_match:
                filename = filename_match.group(1)
                file_data = content
                form_data[field_name] = filename
            else:
                try:
                    form_data[field_name] = content.decode('utf-8')
                except Exception:
                    form_data[field_name] = content

    return form_data, file_data, filename


def s3_upload(req: RouterHandler) -> None:
    """POST / - S3 upload endpoint"""
    body = req.read_data()
    if body is None:
        return

    content_type = req.headers.get('Content-Type', '')
    boundary_match = re.search(r'boundary=([^\s;]+)', content_type)
    if not boundary_match:
        logger.error("No boundary in Content-Type")
        req.send_bad_request("No boundary in Content-Type")
        return

    form_data, file_data, filename = parse_multipart_form_data(body, boundary_match.group(1))

    robot_serial = form_data.get('key')           # we store robot serial in key
    upload_type = form_data.get('AWSAccessKeyId') # we store upload type in AWSAccessKeyId
    upload_id = form_data.get('signature')        # we store upload id in signature


    if not robot_serial or not upload_id or upload_type not in ('maps', 'logs'):
        logger.error("Missing or bad robot_serial, upload type or id")
        req.send_bad_request("Missing or bad robot_serial, upload type or id")
        return

    if not file_data or not filename:
        logger.error("Missing file")
        req.send_bad_request("Missing file")
        return

    try:
        folder = upload_folder(UPLOADS_DIR / upload_type, robot_serial, upload_id)
        # The robot's map archive name can contain a timestamp too. Read the
        # archive directly from the request instead of creating that file.
        upload_file = folder / storage_name(filename) if upload_type == "logs" else None
    except ValueError:
        req.send_bad_request("Invalid Gen3 upload name")
        return

    try:
        folder.mkdir(parents=True, exist_ok=True)
        if upload_file is not None:
            upload_file.write_bytes(file_data)
        else:
            with tarfile.open(fileobj=io.BytesIO(file_data), mode='r:gz') as archive:
                archive.extractall(path=folder, filter="data")
    except (OSError, tarfile.TarError, ValueError):
        logger.exception("Could not store the Gen3 %s upload", upload_type)
        req.send_internal_error("Failed to store upload")
        return

    req.send_created()
