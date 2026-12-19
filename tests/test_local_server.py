import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:8742/transcriptor.html"
LAUNCHER = (
    "import runpy, webbrowser; "
    "webbrowser.open=lambda *_args, **_kwargs: False; "
    "runpy.run_path('_servidor_transcriptor.py', run_name='__main__')"
)


def test_local_server_serves_page_without_caching():
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", 8742)) == 0:
            pytest.skip("The fixed application port is already in use.")

    server = subprocess.Popen(
        [sys.executable, "-c", LAUNCHER],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.monotonic() + 5
        while True:
            try:
                request = urllib.request.Request(
                    URL,
                    headers={
                        "If-Modified-Since": "Wed, 21 Oct 2015 07:28:00 GMT",
                        "If-None-Match": '"stale-copy"',
                    },
                )
                with urllib.request.urlopen(request, timeout=1) as response:
                    body = response.read()
                    assert response.status == 200
                    assert response.headers["Cache-Control"] == "no-store, must-revalidate"
                    assert b"Local audio and video transcriber" in body or b"transcriptor" in body.lower()
                    return
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if server.poll() is not None:
                    raise AssertionError("The local server exited before serving the page.")
                if time.monotonic() >= deadline:
                    raise AssertionError("The local server did not start within five seconds.")
                time.sleep(0.05)
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=5)
