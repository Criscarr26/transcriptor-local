"""Sirve el transcriptor como http://localhost y abre el navegador.

Hace falta porque al abrir el HTML con doble clic (protocolo file://) el
navegador bloquea los Web Workers que necesita el motor de inferencia, y el
modelo nunca llega a cargar. Servido por HTTP, aunque sea local, funciona.

No lo ejecutes a mano: usa "Transcriptor.bat".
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
        # Sin esto el navegador se queda con la copia vieja de la pagina.
        # SimpleHTTPRequestHandler solo manda Last-Modified, y ante la falta de
        # Cache-Control el navegador aplica caducidad heuristica: da por buena
        # su copia sin volver a preguntar. Al actualizar el transcriptor seguia
        # apareciendo la version anterior.
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def send_head(self):
        # Tampoco vale con responder 304 a un If-Modified-Since: hay que
        # entregar el archivo de nuevo siempre. (self.headers es un
        # email.message.Message: se borra con del, no tiene pop.)
        del self.headers["If-Modified-Since"]
        del self.headers["If-None-Match"]
        return super().send_head()

    def log_message(self, *a):
        pass


socketserver.TCPServer.allow_reuse_address = True

try:
    servidor = socketserver.TCPServer(("127.0.0.1", PUERTO), Silencioso)
except OSError:
    print(f"El puerto {PUERTO} ya esta ocupado.")
    print(f"Puede que el transcriptor ya este abierto en: {URL}")
    input("\nPulsa Enter para cerrar.")
    sys.exit(1)

with servidor:
    threading.Timer(1.0, lambda: webbrowser.open(URL)).start()
    print("=" * 62)
    print("  TRANSCRIPTOR LOCAL")
    print("=" * 62)
    print(f"\n  Abriendo: {URL}")
    print("\n  Si el navegador no abre solo, copia esa direccion.")
    print("\n  NO CIERRES ESTA VENTANA mientras transcribes.")
    print("  Al terminar, cierrala para detener el servidor.\n")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
