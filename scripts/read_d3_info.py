"""Read only GetVersion and PlaySound help from a positively identified D3 USB port."""
import argparse
import time

import serial
from serial.tools.list_ports import comports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port")
    args = parser.parse_args()
    candidates = [port for port in comports() if port.vid == 0x2108 and port.pid == 0x780C]
    if args.port:
        candidates = [port for port in candidates if port.device.casefold() == args.port.casefold()]
    if len(candidates) != 1:
        print("Neato non rilevato via USB." if not candidates else "Più Neato collegati: specifica --port COMx.")
        return 1
    port = candidates[0].device
    print(f"Neato USB rilevato su {port}. Lettura della versione e della guida PlaySound.")
    with serial.Serial(port, 115200, timeout=0.1, write_timeout=1) as robot:
        for command in ("GetVersion", "Help Cmd PlaySound"):
            robot.reset_input_buffer()
            robot.write((command + "\n").encode("ascii"))
            content = bytearray()
            deadline = time.monotonic() + 6
            while time.monotonic() < deadline:
                content.extend(robot.read(1024))
                if len(content) > 16 * 1024:
                    raise RuntimeError("Risposta diagnostica troppo lunga.")
                if b"\x1a" in content:
                    break
            if b"\x1a" not in content:
                raise RuntimeError(f"Il robot non ha completato la risposta a {command}.")
            print(content.decode("utf-8", errors="replace").replace("\x1a", "").strip())
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, serial.SerialException) as error:
        raise SystemExit(f"Lettura non riuscita: {error}")
