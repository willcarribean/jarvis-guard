# serve_web.py : serveur web Jarvis ultra leger (sans blocage Drive)
import json
import socket
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent


def ip_locale():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASE_DIR), **kwargs)

    def log_message(self, *args):
        pass

    def _json(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        p = urlparse(self.path).path
        if p in ("/", "/oui-oui.html"):
            self.path = "/oui-oui.html"
            return super().do_GET()
        if p == "/api/status":
            return self._json(200, {
                "ok": True,
                "ip": ip_locale(),
                "crise": False,
                "supports": ["local"],
                "mode": "leger",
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
                rep = "Erreur : " + str(e)
            return self._json(200, {"ok": True, "reponse": rep})

        if path == "/api/code":
            demande = str(data.get("demande", "")).strip()
            try:
                import code_lab
                rep = code_lab.generer_script(demande)
            except Exception as e:
                rep = "Erreur code : " + str(e)
            return self._json(200, {"ok": True, "reponse": rep})

        if path == "/api/patch":
            try:
                import code_lab
                rep = code_lab.proposer_patch(
                    str(data.get("cible", "")),
                    str(data.get("demande", "")),
                )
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

        return self._json(404, {"ok": False, "error": "route inconnue"})


if __name__ == "__main__":
    ip = ip_locale()
    print("=" * 55)
    print("Jarvis Web (leger) demarre")
    print("Sur le PC      : http://127.0.0.1:8000/oui-oui.html")
    print("Sur le tel     : http://" + ip + ":8000/oui-oui.html")
    print("Laisse cette fenetre ouverte !")
    print("=" * 55)

    ThreadingHTTPServer.allow_reuse_address = True
    srv = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("Arret.")