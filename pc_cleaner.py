# pc_cleaner.py : scan temporaires + doublons, quarantaine reversible
import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
QUARANTINE_DIR = BASE_DIR / "quarantine"
QUARANTINE_DIR.mkdir(exist_ok=True)
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
PENDING_FILE = DATA_DIR / "pending_clean.json"

try:
    from os_adapter import known_dirs
except Exception:
    def known_dirs():
        return {
            "desktop": Path.home() / "Desktop",
            "documents": Path.home() / "Documents",
            "downloads": Path.home() / "Downloads",
            "pictures": Path.home() / "Pictures",
            "music": Path.home() / "Music",
            "videos": Path.home() / "Videos",
        }

_IGNORE_DIRS = {
    "AppData", "Windows", "Program Files", "Program Files (x86)",
    ".cache", "node_modules", "$RECYCLE.BIN", "System Volume Information",
    "quarantine", ".snapshots", ".git", "__pycache__",
}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for b in iter(lambda: f.read(65536), b""):
                h.update(b)
        return h.hexdigest()
    except Exception:
        return ""


def _size_mb(nbytes: int) -> str:
    return f"{nbytes / (1024 * 1024):.1f} Mo"


def scan_temp(limit_files=2000) -> dict:
    dirs = [Path(tempfile.gettempdir())]
    if os.name == "nt":
        wt = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Temp"
        if wt.exists() and wt not in dirs:
            dirs.append(wt)

    files = []
    total = 0
    now = time.time()
    for d in dirs:
        if not d.exists():
            continue
        for root, subdirs, names in os.walk(d, onerror=lambda e: None):
            subdirs[:] = [x for x in subdirs if x not in _IGNORE_DIRS]
            for name in names:
                p = Path(root) / name
                try:
                    if not p.is_file():
                        continue
                    st = p.stat()
                    # Ignore fichiers modifies dans les 5 dernieres minutes (en cours d'utilisation)
                    if now - st.st_mtime < 300:
                        continue
                    files.append({"path": str(p), "size": st.st_size})
                    total += st.st_size
                    if len(files) >= limit_files:
                        break
                except Exception:
                    continue
            if len(files) >= limit_files:
                break

    return {
        "kind": "temp",
        "count": len(files),
        "total_bytes": total,
        "total_human": _size_mb(total),
        "files": files,
    }


def scan_duplicates(max_files=4000, timeout_s=8.0) -> dict:
    by_size = {}
    count = 0
    start = time.time()
    dirs = set()
    for v in known_dirs().values():
        try:
            if v.exists() and v.is_dir():
                dirs.add(v)
        except Exception:
            pass

    for d in dirs:
        for root, subdirs, names in os.walk(d, onerror=lambda e: None):
            subdirs[:] = [x for x in subdirs if x not in _IGNORE_DIRS and not x.startswith(".")]
            for name in names:
                p = Path(root) / name
                try:
                    if not p.is_file():
                        continue
                    sz = p.stat().st_size
                    if sz < 1024:  # ignore micro-fichiers
                        continue
                    by_size.setdefault(sz, []).append(p)
                    count += 1
                    if count >= max_files or (time.time() - start) > timeout_s:
                        break
                except Exception:
                    continue
            if count >= max_files or (time.time() - start) > timeout_s:
                break
        if count >= max_files or (time.time() - start) > timeout_s:
            break

    groups = []
    total_wasted = 0
    for sz, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_hash = {}
        for p in paths:
            h = _sha256(p)
            if h:
                by_hash.setdefault(h, []).append(p)
        for h, same in by_hash.items():
            if len(same) > 1:
                # garder le plus ancien, proposer les autres en quarantaine
                same_sorted = sorted(same, key=lambda x: x.stat().st_mtime)
                keep = same_sorted[0]
                remove_candidates = same_sorted[1:]
                wasted = sz * len(remove_candidates)
                total_wasted += wasted
                groups.append({
                    "hash": h[:12],
                    "size": sz,
                    "size_human": _size_mb(sz),
                    "keep": str(keep),
                    "candidates": [str(x) for x in remove_candidates],
                })

    return {
        "kind": "duplicates",
        "groups": groups,
        "count_files": sum(len(g["candidates"]) for g in groups),
        "total_bytes": total_wasted,
        "total_human": _size_mb(total_wasted),
    }


def save_pending(scan: dict):
    try:
        PENDING_FILE.write_text(json.dumps(scan, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print("[Cleaner] Impossible de sauvegarder pending:", e)


def load_pending():
    if not PENDING_FILE.exists():
        return None
    try:
        return json.loads(PENDING_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None


def clear_pending():
    try:
        if PENDING_FILE.exists():
            PENDING_FILE.unlink()
    except Exception:
        pass


def confirm_quarantine() -> dict:
    scan = load_pending()
    if not scan:
        return {"ok": False, "message": "Aucun scan en attente. Lance d'abord 'nettoie le pc' ou 'cherche doublons'."}

    # Snapshot de crise avant toute manipulation
    try:
        import crisis_manager as cm
        cm.snapshot("avant_nettoyage", include_data=True)
    except Exception:
        pass

    batch_name = time.strftime("%Y%m%d_%H%M%S") + "_" + scan.get("kind", "clean")
    batch_dir = QUARANTINE_DIR / batch_name
    batch_dir.mkdir(parents=True, exist_ok=True)

    manifest = {"date": time.strftime("%Y-%m-%d %H:%M:%S"), "kind": scan.get("kind"), "items": []}
    moved, saved_bytes = 0, 0

    paths_to_move = []
    if scan.get("kind") == "temp":
        paths_to_move = [f["path"] for f in scan.get("files", [])]
    elif scan.get("kind") == "duplicates":
        for g in scan.get("groups", []):
            paths_to_move.extend(g.get("candidates", []))

    for p_str in paths_to_move:
        p = Path(p_str)
        if not p.exists() or not p.is_file():
            continue
        try:
            size = p.stat().st_size
            # nom unique dans le batch
            safe_name = f"{moved:04d}_{p.name}"
            dest = batch_dir / safe_name
            shutil.move(str(p), str(dest))
            manifest["items"].append({
                "original": str(p),
                "quarantined": str(dest),
                "size": size,
                "sha256": _sha256(dest),
            })
            moved += 1
            saved_bytes += size
        except Exception as e:
            print("[Cleaner] Echec mise en quarantaine:", p, e)

    (batch_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    clear_pending()

    return {
        "ok": True,
        "moved": moved,
        "saved_human": _size_mb(saved_bytes),
        "batch_dir": str(batch_dir),
        "message": f"{moved} fichiers deplaces en quarantaine ({_size_mb(saved_bytes)}). Dossier: {batch_dir}",
    }


def restore_last_quarantine() -> dict:
    batches = sorted([d for d in QUARANTINE_DIR.glob("*") if d.is_dir()], reverse=True)
    if not batches:
        return {"ok": False, "message": "Aucune quarantaine disponible."}
    batch = batches[0]
    mf = batch / "manifest.json"
    if not mf.exists():
        return {"ok": False, "message": "Manifest introuvable dans " + str(batch)}
    try:
        manifest = json.loads(mf.read_text(encoding="utf-8"))
    except Exception as e:
        return {"ok": False, "message": "Manifest illisible: " + str(e)}

    restored = 0
    for item in manifest.get("items", []):
        q = Path(item["quarantined"])
        orig = Path(item["original"])
        if q.exists():
            try:
                orig.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(q), str(orig))
                restored += 1
            except Exception as e:
                print("[Cleaner] Restauration impossible:", orig, e)
    return {"ok": True, "restored": restored, "batch": str(batch),
            "message": f"{restored} fichiers restaures depuis {batch.name}"}


if __name__ == "__main__":
    t = scan_temp()
    print("Temp:", t["count"], "fichiers,", t["total_human"])
    d = scan_duplicates()
    print("Doublons:", len(d["groups"]), "groupes,", d["total_human"])