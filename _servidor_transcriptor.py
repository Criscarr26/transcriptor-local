"""Serves the transcriber at http://localhost and opens the browser.

It is needed because when the HTML is opened with a double click (file://
protocol) the browser blocks the Web Workers the inference engine needs, and
the model never loads. Served over HTTP, even locally, it works.

Do not run it by hand: use "Transcriptor.bat".
"""
import http.server
import os
import socketserver
import sys
import threading
import webbrowser

PUERTO = 8742
os.chdir(os.path.dirname(os.path.abspath(__file__)))
URL = f"http://127.0.0.1:{PUERTO}/transcriptor.html"


class Silencioso(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        # Without this the browser keeps the old copy of the page.
        # SimpleHTTPRequestHandler only sends Last-Modified, and with no
        # Cache-Control the browser applies heuristic expiry: it trusts its
        # copy without asking again. After updating the transcriber, the
        # previous version kept showing up.
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def send_head(self):
        # Answering 304 to an If-Modified-Since is not enough either: the file
        # must always be sent again. (self.headers is an
        # email.message.Message: delete with del, it has no pop.)
        del self.headers["If-Modified-Since"]
        del self.headers["If-None-Match"]
        return super().send_head()

    def log_message(self, *a):
        pass


socketserver.TCPServer.allow_reuse_address = True

try:
    servidor = socketserver.TCPServer(("127.0.0.1", PUERTO), Silencioso)
except OSError:
    print(f"Port {PUERTO} is already in use.")
    print(f"The transcriber may already be open at: {URL}")
    input("\nPress Enter to close.")
    sys.exit(1)

with servidor:
    threading.Timer(1.0, lambda: webbrowser.open(URL)).start()
    print("=" * 62)
    print("  LOCAL TRANSCRIBER")
    print("=" * 62)
    print(f"\n  Opening: {URL}")
    print("\n  If the browser does not open on its own, copy that address.")
    print("\n  DO NOT CLOSE THIS WINDOW while you transcribe.")
    print("  When you finish, close it to stop the server.\n")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
