"""Protection de base pour Oui-Oui. Complète l'antivirus du système, ne le remplace pas.
  python securite.py test                 vérifie le détecteur (fichiers inoffensifs)
  python securite.py scan DOSSIER         signale les fichiers suspects
  python securite.py isoler DOSSIER       les déplace en quarantaine
  python securite.py parefeu              affiche l'état du pare-feu
  python securite.py activer-parefeu      l'active (droits administrateur)
"""
import hashlib, platform, shutil, subprocess, sys, tempfile, time
from pathlib import Path

# Signature de test standard EICAR, coupée en deux pour ne pas alerter sur ce script
EICAR = (r"X5O!P%@AP[4\PZX54(P^)7CC)7}$" + "EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*").encode()
# Ajoutez ici les empreintes SHA-256 de fichiers connus comme dangereux
MAUVAIS = {hashlib.sha256(EICAR).hexdigest()}
EXECUTABLES = {".exe", ".scr", ".bat", ".cmd", ".vbs", ".js", ".ps1", ".com"}
LEURRES = {".pdf", ".jpg", ".png", ".doc", ".docx", ".txt", ".mp4"}
QUARANTAINE = Path.home() / "OuiOui_Quarantaine"

def examiner(f):
    ext = [s.lower() for s in f.suffixes]
    if len(ext) > 1 and ext[-1] in EXECUTABLES and ext[-2] in LEURRES:
        return "double extension trompeuse"
    h, debut = hashlib.sha256(), b""
    with f.open("rb") as flux:
        for bloc in iter(lambda: flux.read(1 << 20), b""):
            debut = debut or bloc[:4096]
            h.update(bloc)
    if h.hexdigest() in MAUVAIS or EICAR in debut:
        return "signature connue"
    if debut.startswith(b"MZ") and f.suffix.lower() in LEURRES:
        return "programme déguisé en document"

def scanner(dossier, isoler=False):
    trouves, erreurs = [], 0
    for f in Path(dossier).rglob("*"):
        try:
            if f.is_symlink() or not f.is_file() or QUARANTAINE in f.parents:
                continue
            raison = examiner(f)
            if not raison:
                continue
            trouves.append((f.name, raison))
            print(f"SUSPECT : {f} ({raison})")
            if isoler:
                QUARANTAINE.mkdir(exist_ok=True)
                shutil.move(str(f), QUARANTAINE / f"{time.time_ns()}_{f.name}.bloque")
        except OSError:
            erreurs += 1
    print(f"{len(trouves)} suspect(s), {erreurs} fichier(s) illisible(s).")
    return trouves

def parefeu(activer=False):
    s = platform.system()
    if s == "Windows":
        cmd = ["netsh", "advfirewall", "set" if activer else "show", "allprofiles"] + (["state", "on"] if activer else [])
    elif s == "Darwin":
        cmd = ["/usr/libexec/ApplicationFirewall/socketfilterfw"] + (["--setglobalstate", "on"] if activer else ["--getglobalstate"])
    else:
        cmd = ["ufw", "enable" if activer else "status"]
    try:
        if subprocess.run(cmd).returncode:
            print("Échec : relancez avec les droits administrateur.")
    except FileNotFoundError:
        print("Pare-feu introuvable sur ce système.")

def tester():
    with tempfile.TemporaryDirectory() as d:
        cas = {"sain.txt": b"bonjour", "facture.pdf.exe": b"test", "photo.jpg": b"MZtest", "eicar.txt": EICAR}
        for nom, contenu in cas.items():
            try:
                (Path(d) / nom).write_bytes(contenu)
            except OSError:
                print(f"{nom} bloqué par l'antivirus du système (c'est normal).")
        noms = {n for n, _ in scanner(d)}
        attendus = {n for n in cas if n != "sain.txt" and (Path(d) / n).exists()}
        print("TEST RÉUSSI" if noms == attendus else "TEST ÉCHOUÉ")

if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    if action == "test":
        tester()
    elif action in ("scan", "isoler") and len(sys.argv) > 2 and Path(sys.argv[2]).is_dir():
        scanner(sys.argv[2], action == "isoler")
    elif action in ("parefeu", "activer-parefeu"):
        parefeu(action == "activer-parefeu")
    else:
        print(__doc__)