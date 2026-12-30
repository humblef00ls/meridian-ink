"""Always-on renderer. Keep the private HTTP listener behind a TLS proxy."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import json
import os
import re
import struct
import threading
import time
import traceback

import pack
import render
import update

PACKET = update.DATA.parent / "edition.mw"


def refresh():
    edition = update.update()
    body = pack.bundle(render.build(edition))
    blob = pack.packet(edition, body)
    pack.atomic(update.DATA, json.dumps(edition, ensure_ascii=False).encode())
    pack.atomic(PACKET, blob)
    print(
        "Published",
        edition["press_time"],
        edition["feeds"],
        "feeds",
        len(blob),
        "bytes",
        flush=True,
    )


def publisher():
    while True:
        try:
            refresh()
        except Exception:
            traceback.print_exc()
            time.sleep(240)
        else:
            time.sleep(3600 - time.time() % 3600)


def handler(token, packet=PACKET):
    if not re.fullmatch(r"[0-9a-f]{64}", token):
        raise ValueError("Set a private 64-character lowercase hex MERIDIAN_TOKEN")

    class Edition(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/edition.mw":
                return self.send_error(404)
            if not hmac.compare_digest(
                self.headers.get("Authorization", "").encode(),
                ("Bearer " + token).encode(),
            ):
                return self.send_error(401)
            try:
                blob = packet.read_bytes()
            except FileNotFoundError:
                return self.send_error(503)
            if len(blob) < 13 or blob[:4] != b"MW01":
                return self.send_error(503)
            stamp = struct.unpack_from("<I", blob, 4)[0]
            if not -300 <= time.time() - stamp <= 7200:
                return self.send_error(503)
            tag = f'"{stamp}"'
            same = self.headers.get("If-None-Match") == tag
            self.send_response(304 if same else 200)
            self.send_header("ETag", tag)
            self.send_header("Cache-Control", "private, no-store, no-transform")
            if not same:
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(len(blob)))
            self.end_headers()
            if not same:
                self.wfile.write(blob)

        def log_message(self, *args):
            pass

    return Edition


if __name__ == "__main__":
    server = ThreadingHTTPServer(
        (os.getenv("BIND", "127.0.0.1"), int(os.getenv("PORT", "8181"))),
        handler(os.environ["MERIDIAN_TOKEN"]),
    )
    threading.Thread(target=publisher, daemon=True).start()
    server.serve_forever()
