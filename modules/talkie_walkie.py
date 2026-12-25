"""Talkie-Walkie texte en temps réel sur réseau local (UDP Broadcast)."""
import json
import socket
import threading
from datetime import datetime

PORT = 50555


def ecouter(pseudo: str) -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("", PORT))
    while True:
        try:
            data, addr = sock.recvfrom(4096)
            payload = json.loads(data.decode("utf-8"))
            sender = payload.get("pseudo", addr[0])
            if sender == pseudo:
                continue
            heure = payload.get("heure", "")
            msg = payload.get("msg", "")
            print(f"\n[{heure}] {sender} ({addr[0]}) > {msg}")
            print("Toi > ", end="", flush=True)
        except Exception:
            pass


def main() -> None:
    pseudo = input("Ton pseudo (ex: PC-Bureau) : ").strip() or socket.gethostname()
    print(f"=== Talkie-Walkie Jarvis actif (port {PORT}) | Tape 'quit' pour quitter ===")

    t = threading.Thread(target=ecouter, args=(pseudo,), daemon=True)
    t.start()

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as send_sock:
        send_sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        while True:
            msg = input("Toi > ").strip()
            if msg.lower() in ("quit", "exit", "q"):
                break
            if not msg:
                continue
            payload = json.dumps(
                {
                    "pseudo": pseudo,
                    "heure": datetime.now().strftime("%H:%M:%S"),
                    "msg": msg,
                },
                ensure_ascii=False,
            ).encode("utf-8")
            send_sock.sendto(payload, ("255.255.255.255", PORT))


if __name__ == "__main__":
    main()
