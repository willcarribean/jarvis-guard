# jarvis_server.py : serveur local pour interface web oui-oui.html + API Jarvis
import json
import socket
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent


def _ip_locale():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASE_DIR), **kwargs)

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def do_OPTIONS(self):
        self.send_response(200)
        self._cors()
        self.end_headers()

    def _json(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self.path = "/oui-oui.html"
            return super().do_GET()
        if parsed.path == "/api/status":
            try:
                import crisis_manager as cm
                supports = [n for n, _ in cm.detect_supports()]
                crise = cm.is_crisis_active()
            except Exception:
                supports, crise = [], False
            return self._json(200, {
                "ok": True,
                "supports": supports,
                "crise": crise,
                "ip": _ip_locale(),
            })
        return super().do_GET()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            return self._json(400, {"ok": False, "error": "JSON invalide"})

        path = urlparse(self.path).path

        if path == "/api/command":
            phrase = str(data.get("phrase", "")).strip()
            if not phrase:
                return self._json(400, {"ok": False, "error": "phrase vide"})
            try:
                import assistant
                rep = assistant.traiter(phrase)
            except Exception as e:
                rep = "Erreur assistant : " + str(e)
            return self._json(200, {"ok": True, "reponse": rep})

        if path == "/api/code":
            demande = str(data.get("demande", "")).strip()
            if not demande:
                return self._json(400, {"ok": False, "error": "demande vide"})
            try:
                import code_lab
                rep = code_lab.generer_script(demande)
            except Exception as e:
                rep = "Erreur code_lab : " + str(e)
            return self._json(200, {"ok": True, "reponse": rep})

        if path == "/api/patch":
            cible = str(data.get("cible", "")).strip()
            demande = str(data.get("demande", "")).strip()
            if not cible or not demande:
                return self._json(400, {"ok": False, "error": "cible ou demande vide"})
            try:
                import code_lab
                rep = code_lab.proposer_patch(cible, demande)
            except Exception as e:
                rep = "Erreur patch : " + str(e)
            return self._json(200, {"ok": True, "reponse": rep})

        if path == "/api/confirm_patch":
            try:
                import code_lab
                rep = code_lab.confirmer_patch()
            except Exception as e:
                rep = "Erreur confirmation : " + str(e)
            return self._json(200, {"ok": True, "reponse": rep})

        if path == "/api/snapshot":
            try:
                import crisis_manager as cm
                s = cm.snapshot("web")
                rep = "Sauvegarde creee : " + s["local"]
            except Exception as e:
                rep = "Erreur snapshot : " + str(e)
            return self._json(200, {"ok": True, "reponse": rep})

        return self._json(404, {"ok": False, "error": "route inconnue"})

    def log_message(self, format, *args):
        pass


def demarrer(host="127.0.0.1", port=8000):
    server = ThreadingHTTPServer((host, port), Handler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return server, "http://127.0.0.1:" + str(port) + "/oui-oui.html", "http://" + _ip_locale() + ":" + str(port) + "/oui-oui.html"


if __name__ == "__main__":
    srv, url_local, url_lan = demarrer("0.0.0.0", 8000)
    print("Local :", url_local)
    print("Telephone (meme Wi-Fi) :", url_lan)
    print("Ctrl+C pour arreter.")
    try:
        import time
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        srv.shutdown()