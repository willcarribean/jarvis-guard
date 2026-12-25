# crisis_manager.py - sauvegarde multi-supports, integrite, mode crise, kit hors ligne
import hashlib
import json
import os
import platform
import shutil
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
SNAPSHOT_DIR = BASE_DIR / ".snapshots"
SNAPSHOT_DIR.mkdir(exist_ok=True)

CRITICAL_FILES = [
    "assistant.py", "os_adapter.py", "updater.py",
    "crisis_manager.py", "guardian.py", "radio_core.py",
]
MAX_SNAPSHOTS = 12
SYS = platform.system()


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(65536), b""):
            h.update(b)
    return h.hexdigest()


def _atomic_copy(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.copy2(src, tmp)
    os.replace(tmp, dst)


def detect_supports() -> list:
    supports = [("local", BASE_DIR / "sauvegardes")]

    try:
        if SYS == "Windows":
            import ctypes
            for lettre in "GHFEDIJ":
                racine = Path(f"{lettre}:\\")
                try:
                    if not racine.exists():
                        continue
                    dtype = ctypes.windll.kernel32.GetDriveTypeW(str(racine))
                    if dtype not in (2, 3, 4):
                        continue
                    for nom in ("Mon Drive", "My Drive", "Google Drive"):
                        d = racine / nom
                        if d.is_dir():
                            supports.append((f"drive_{lettre}", d / "JarvisGuard" / "sauvegardes"))
                    if dtype == 2:
                        supports.append((f"usb_{lettre}", racine / "JarvisGuard_Sauve"))
                except Exception:
                    continue
    except Exception:
        pass

    if SYS == "Darwin":
        for p in (Path.home() / "Library/CloudStorage", Path("/Volumes")):
            if p.exists():
                for d in p.iterdir():
                    if d.is_dir():
                        supports.append((d.name, d / "JarvisGuard" / "sauvegardes"))
    elif SYS == "Linux":
        for p in (Path("/media"), Path("/mnt"), Path.home()):
            if p.exists():
                for d in p.iterdir():
                    if d.is_dir():
                        supports.append((d.name, d / "JarvisGuard_sauve"))

    valides = []
    for nom, d in supports:
        try:
            d.mkdir(parents=True, exist_ok=True)
            test = d / ".write_test"
            test.write_text("ok", encoding="utf-8")
            test.unlink()
            valides.append((nom, d))
        except Exception:
            continue
    return valides


def snapshot(reason="manuel", include_data=True) -> dict:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    name = f"snap_{stamp}_{reason}"
    local_dest = SNAPSHOT_DIR / name
    local_dest.mkdir(parents=True, exist_ok=True)

    manifest = {"date": stamp, "reason": reason, "files": {}, "data": []}
    for f in CRITICAL_FILES:
        src = BASE_DIR / f
        if src.exists():
            _atomic_copy(src, local_dest / f)
            manifest["files"][f] = _sha256(src)

    if include_data:
        for src in (DATA_DIR, Path.home() / ".jarvis_guard"):
            if src.exists() and src.is_dir():
                for p in src.glob("*.db"):
                    try:
                        _atomic_copy(p, local_dest / "data" / p.name)
                        manifest["data"].append(p.name)
                    except Exception:
                        pass
        for extra in ("urgence.json", "jarvis_crise.html"):
            p = BASE_DIR / extra
            if p.exists():
                _atomic_copy(p, local_dest / extra)
                manifest["files"][extra] = _sha256(p)

    (local_dest / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8")

    snaps = sorted(SNAPSHOT_DIR.glob("snap_*"))
    for old in snaps[:-MAX_SNAPSHOTS]:
        shutil.rmtree(old, ignore_errors=True)

    copies = []
    for nom, dest in detect_supports():
        if nom == "local":
            continue
        try:
            target = dest / name
            if target.exists():
                shutil.rmtree(target, ignore_errors=True)
            shutil.copytree(local_dest, target)
            copies.append(nom)
        except Exception as e:
            print(f"[Crisis] Copie {nom} ignoree : {e}")

    print(f"[Crisis] Snapshot {name} OK | supports: local" +
          (f" + {', '.join(copies)}" if copies else ""))
    return {"local": str(local_dest), "external": copies, "manifest": manifest}


def latest_valid_snapshot():
    snaps = sorted(SNAPSHOT_DIR.glob("snap_*"), reverse=True)
    for s in snaps:
        mf = s / "manifest.json"
        if not mf.exists():
            continue
        try:
            m = json.loads(mf.read_text(encoding="utf-8"))
            ok = True
            for f, h in m.get("files", {}).items():
                p = s / f
                if p.exists() and _sha256(p) != h:
                    ok = False
                    break
            if ok:
                return s
        except Exception:
            continue
    return None


def verify_integrity(auto_restore=True) -> dict:
    """Verifie les fichiers critiques.
    Ne restaure que si un fichier est manquant ou a une syntaxe Python cassee.
    Un fichier .py modifie volontairement mais valide n'est PAS ecrase."""
    snap = latest_valid_snapshot()
    if not snap:
        return {"ok": False, "restored": []}

    mf = snap / "manifest.json"
    manifest = json.loads(mf.read_text(encoding="utf-8"))
    corrupted, missing, modified_ok = [], [], []
    for f, h in manifest.get("files", {}).items():
        p = BASE_DIR / f
        if not p.exists():
            missing.append(f)
        elif _sha256(p) != h:
            # Fichier modifie : on verifie si c'est encore du Python valide
            if p.suffix.lower() == ".py":
                try:
                    compile(p.read_text(encoding="utf-8"), str(p), "exec")
                    modified_ok.append(f)   # modification volontaire valide
                    continue
                except SyntaxError:
                    corrupted.append(f)
            else:
                corrupted.append(f)

    restored = []
    if auto_restore and (corrupted or missing):
        for f in set(corrupted + missing):
            src = snap / f
            if src.exists():
                _atomic_copy(src, BASE_DIR / f)
                restored.append(f)
                print(f"[Crisis] Restaure : {f}")

    if modified_ok:
        print("[Crisis] Fichiers modifies (valides, conserves) : " + ", ".join(modified_ok))

    return {
        "ok": not corrupted and not missing,
        "corrupted": corrupted,
        "missing": missing,
        "modified_ok": modified_ok,
        "restored": restored,
    }
def load_urgence() -> dict:
    p = BASE_DIR / "urgence.json"
    default = {
        "numeros": {"urgence_eu": "112", "samu": "15", "police": "17",
                    "pompiers": "18", "sourds_malentendants": "114"},
        "contacts": [],
        "lieu_rassemblement": "",
        "notes": "Remplis urgence.json avec tes contacts et consignes."
    }
    if not p.exists():
        p.write_text(json.dumps(default, indent=2, ensure_ascii=False), encoding="utf-8")
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def generate_offline_kit() -> Path:
    u = load_urgence()
    contacts_html = "".join(
        f"<div>{c.get('nom','?')} : {c.get('tel','?')} ({c.get('role','')})</div>"
        for c in u.get("contacts", [])
    ) or "Aucun contact enregistre dans urgence.json"

    html = f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kit de Crise Jarvis</title>
<style>
body{{font-family:system-ui,Arial;margin:0;padding:16px;background:#111;color:#eee}}
h1{{font-size:20px}} h2{{font-size:16px;margin-top:22px;color:#d6ee91}}
.card{{background:#1e1e1e;padding:14px;border-radius:10px;margin:10px 0}}
button{{padding:10px 14px;border-radius:8px;border:0;background:#d6ee91;font-weight:bold}}
input,textarea{{width:100%;box-sizing:border-box;padding:10px;margin:6px 0;border-radius:6px;border:1px solid #444;background:#222;color:#fff}}
</style></head><body>
<h1>Kit de Crise Jarvis - hors ligne</h1>
<div class="card">
<b>Numeros d'urgence :</b><br>
112 (Europe) - 15 (SAMU) - 17 (Police) - 18 (Pompiers) - 114 (SMS malentendants)
</div>
<div class="card">
<b>Lieu de rassemblement :</b> {u.get('lieu_rassemblement','(non defini)')}<br>
<b>Contacts :</b><br>
{contacts_html}
</div>
<h2>Checklist</h2>
<div class="card">
<label><input type="checkbox"> Eau / nourriture 72h</label><br>
<label><input type="checkbox"> Papiers / ordonnances / copies</label><br>
<label><input type="checkbox"> Batterie / lampe / radio</label><br>
<label><input type="checkbox"> Cle USB Jarvis + chargeur</label><br>
<label><input type="checkbox"> Point de rassemblement connu</label>
</div>
<h2>Calculatrice hors ligne</h2>
<div class="card">
<input id="expr" placeholder="ex: (250+40)*3">
<button onclick="calc()">Calculer</button>
<div id="res" style="margin-top:8px;font-size:20px"></div>
</div>
<h2>Notes locales</h2>
<div class="card">
<textarea id="notes" rows="5" placeholder="Notes de crise..."></textarea>
<button onclick="saveNotes()">Sauver</button> <span id="ns"></span>
</div>
<script>
function calc(){{
 try {{
  const e=document.getElementById('expr').value.replace(/[^0-9+\\-*/(). ]/g,'');
  document.getElementById('res').textContent = Function('return '+e)();
 }} catch(e) {{ document.getElementById('res').textContent='Erreur'; }}
}}
function saveNotes(){{
 localStorage.setItem('jarvis_notes', document.getElementById('notes').value);
 document.getElementById('ns').textContent='Sauvegarde';
}}
document.getElementById('notes').value = localStorage.getItem('jarvis_notes') || '';
</script>
</body></html>"""
    out = BASE_DIR / "jarvis_crise.html"
    out.write_text(html, encoding="utf-8")

    for nom, dest in detect_supports():
        if nom == "local":
            continue
        try:
            _atomic_copy(out, dest / "jarvis_crise.html")
        except Exception:
            pass
    print("[Crisis] Kit hors ligne genere :", out)
    return out


def activate_crisis(reason="demande utilisateur") -> dict:
    print(f"[Crisis] Activation mode crise : {reason}")
    snap = snapshot("crise", include_data=True)
    kit = generate_offline_kit()
    state = {
        "active": True,
        "since": time.strftime("%Y-%m-%d %H:%M:%S"),
        "reason": reason,
        "offline_only": True,
        "snapshot": snap["local"],
        "kit": str(kit),
    }
    (DATA_DIR / "crisis_state.json").write_text(
        json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[Crisis] Mode crise actif. Kit :", kit)
    return state


def is_crisis_active() -> bool:
    p = DATA_DIR / "crisis_state.json"
    if not p.exists():
        return False
    try:
        return bool(json.loads(p.read_text(encoding="utf-8")).get("active"))
    except Exception:
        return False


if __name__ == "__main__":
    print("Supports disponibles :", [n for n, _ in detect_supports()])
    print("Integrite :", verify_integrity())
    print("Mode crise actif :", is_crisis_active())