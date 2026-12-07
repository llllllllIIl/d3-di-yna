"""Translate Gen3 upload identifiers into local directory and file names."""
from __future__ import annotations

import ntpath
from pathlib import Path
import re
import sys


def storage_name(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", value):
        raise ValueError("Invalid Gen3 upload identifier")
    if sys.platform == "win32":
        # Leave IDs unchanged in the protocol and database. '%' cannot occur
        # in an identifier, so distinct IDs retain distinct local names.
        value = value.replace(":", "%3A")
        if ntpath.isreserved(value):
            raise ValueError("Reserved Gen3 upload name")
    return value


def upload_folder(root: Path, serial: str, upload_id: str) -> Path:
    return root / storage_name(serial) / storage_name(upload_id)
