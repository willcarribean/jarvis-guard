# code_lab.py : generation de code, test sandbox, patch securise
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = BASE_DIR / "scripts"
SCRIPTS_DIR.mkdir(exist_ok=True)
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
PENDING_PATCH = DATA_DIR / "pending_patch.json"
LAST_CODE_FILE = DATA_DIR / "last_generated_code.py"
LAST_ERROR_FILE = DATA_DIR / "last_error.txt"

URL_OLLAMA = "http://localhost:11434/api/chat"
# Tu peux installer un meilleur modele de code : ollama pull qwen2.5-coder:1.5b
MODELES_CODE = ["qwen2.5-coder:1.5b", "llama3.2:3b", "llama3.2:1b", "gemma3:1b"]

# Fonctions considerees dangereuses pour l'execution automatique de test
INTERDITS = {
    "os.system", "os.popen", "subprocess.run", "subprocess.Popen",
    "subprocess.call", "shutil.rmtree", "eval", "exec",
    "ctypes", "winreg", "__import__",
}


def _ollama_code(prompt, system="Tu es un developpeur Python rigoureux."):
    derniere_erreur = ""
    for modele in MODELES_CODE:
        corps = json.dumps({
            "model": modele,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
        }).encode()
        try:
            req = urllib.request.Request(
                URL_OLLAMA, corps, {"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.load(r)
                return data["message"]["content"], modele
        except Exception as e:
            derniere_erreur = str(e)
            continue
    return "Erreur Ollama : " + derniere_erreur, None


def extraire_code(texte):
    m = re.search(r"```(?:python)?\s*(.*?)```", texte, flags=re.S | re.I)
    if m:
        return m.group(1).strip()
    return texte.strip()


def auditer_code(code):
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return False, "Erreur de syntaxe : " + str(e)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in INTERDITS:
                return False, "Appel interdit : " + node.func.id
            if isinstance(node.func, ast.Attribute):
                nom = node.func.attr
                if nom in ("system", "popen", "rmtree"):
                    return False, "Appel interdit : " + nom
    return True, "Audit OK"


def tester_code(code, timeout_s=15):
    ok, msg = auditer_code(code)
    if not ok:
        return {"ok": False, "syntax_ok": False, "blocked": True, "message": msg, "stdout": "", "stderr": ""}

    with tempfile.TemporaryDirectory(prefix="jarvis_code_") as tmp:
        f = Path(tmp) / "test_candidate.py"
        f.write_text(code, encoding="utf-8")
        try:
            compile(code, str(f), "exec")
        except SyntaxError as e:
            return {"ok": False, "syntax_ok": False, "blocked": False,
                    "message": "SyntaxError: " + str(e), "stdout": "", "stderr": ""}

        try:
            r = subprocess.run(
                [sys.executable, str(f)],
                cwd=tmp, capture_output=True, text=True, timeout=timeout_s
            )
            LAST_ERROR_FILE.write_text((r.stderr or "")[-2000:], encoding="utf-8")
            return {
                "ok": r.returncode == 0,
                "syntax_ok": True,
                "blocked": False,
                "message": "Test OK" if r.returncode == 0 else "Le script s'est termine avec erreur",
                "stdout": (r.stdout or "")[-4000:],
                "stderr": (r.stderr or "")[-4000:],
            }
        except subprocess.TimeoutExpired:
            return {"ok": False, "syntax_ok": True, "blocked": False,
                    "message": "Timeout : le script a depasse " + str(timeout_s) + "s",
                    "stdout": "", "stderr": "Timeout"}
        except Exception as e:
            return {"ok": False, "syntax_ok": True, "blocked": False,
                    "message": "Erreur execution : " + str(e), "stdout": "", "stderr": ""}


def generer_script(demande):
    prompt = (
        "Ecris un script Python 3 autonome, bibliotheque standard uniquement, "
        "sans interface graphique, sans commande systeme dangereuse, "
        "qui realise exactement cette demande :\n" + demande + "\n\n"
        "Reponds uniquement par un bloc ```python ... ``` contenant le code complet, "
        "avec une fonction main() et le bloc if __name__ == '__main__'."
    )
    reponse, modele = _ollama_code(prompt)
    code = extraire_code(reponse)
    test = tester_code(code)
    LAST_CODE_FILE.write_text(code, encoding="utf-8")

    if not test["ok"]:
        return (
            "Code genere mais test echoue (" + test["message"] + ").\n"
            "Code sauvegarde dans data/last_generated_code.py\n"
            "Details: " + (test["stderr"] or test["stdout"])[:500]
        )

    stamp = time.strftime("%Y%m%d_%H%M%S")
    nom = "script_" + stamp + ".py"
    dest = SCRIPTS_DIR / nom
    dest.write_text(code, encoding="utf-8")

    return (
        "Script cree et teste OK : scripts/" + nom + "\n"
        "Modele utilise : " + str(modele) + "\n"
        "Sortie test : " + (test["stdout"] or "(vide)")[:600] + "\n"
        "Pour l'executer : 'lance script " + nom + "'"
    )


def creer_module(demande):
    prompt = (
        "Ecris un module Python 3 reutilisable (fonctions claires, docstrings courtes, "
        "bibliotheque standard uniquement) pour :\n" + demande + "\n\n"
        "Reponds uniquement avec le bloc ```python ... ```."
    )
    reponse, modele = _ollama_code(prompt)
    code = extraire_code(reponse)
    test = tester_code(code)
    if not test["ok"]:
        return "Module non valide : " + test["message"]
    stamp = time.strftime("%Y%m%d_%H%M%S")
    nom = "module_" + stamp + ".py"
    dest = SCRIPTS_DIR / nom
    dest.write_text(code, encoding="utf-8")
    return "Module cree : scripts/" + nom + " (test OK, modele " + str(modele) + ")"


def proposer_patch(cible, demande):
    src = BASE_DIR / cible
    if not src.exists():
        return "Fichier introuvable : " + cible
    try:
        actuel = src.read_text(encoding="utf-8")
    except Exception as e:
        return "Lecture impossible : " + str(e)

    prompt = (
        "Voici le fichier Python '" + cible + "' :\n```python\n" + actuel + "\n```\n\n"
        "Applique cette modification sans casser le reste :\n" + demande + "\n\n"
        "Reponds uniquement avec le fichier complet modifie dans un bloc ```python ... ```."
    )
    reponse, modele = _ollama_code(prompt)
    nouveau = extraire_code(reponse)

    # Test syntaxique + test d'execution rapide
    test = tester_code(nouveau)
    if not test["syntax_ok"]:
        return "Patch refuse : " + test["message"]

    data = {
        "id": time.strftime("%Y%m%d_%H%M%S"),
        "cible": cible,
        "code": nouveau,
        "modele": modele,
        "test": test,
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    PENDING_PATCH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return (
        "Patch propose pour " + cible + " (modele " + str(modele) + "). "
        "Test : " + test["message"] + ". "
        "Tape 'confirme patch' pour l'appliquer, ou 'annule patch'."
    )


def confirmer_patch():
    if not PENDING_PATCH.exists():
        return "Aucun patch en attente."
    try:
        data = json.loads(PENDING_PATCH.read_text(encoding="utf-8"))
    except Exception as e:
        return "Patch illisible : " + str(e)

    cible = BASE_DIR / data["cible"]
    nouveau = data["code"]
    if not cible.exists():
        return "Fichier cible introuvable."

    try:
        import crisis_manager as cm
        cm.snapshot("avant_patch_" + data["cible"], include_data=True)
    except Exception:
        pass

    try:
        ancien = cible.read_text(encoding="utf-8")
        bak = cible.with_suffix(cible.suffix + ".bak")
        bak.write_text(ancien, encoding="utf-8")
        cible.write_text(nouveau, encoding="utf-8")

        # Verification syntaxique apres ecriture
        compile(nouveau, str(cible), "exec")
        PENDING_PATCH.unlink(missing_ok=True)
        return "Patch applique a " + data["cible"] + " (sauvegarde .bak creee)."
    except Exception as e:
        try:
            if 'ancien' in locals():
                cible.write_text(ancien, encoding="utf-8")
        except Exception:
            pass
        return "Erreur application patch, rollback effectue : " + str(e)


def annuler_patch():
    if PENDING_PATCH.exists():
        PENDING_PATCH.unlink()
    return "Patch annule."


def lister_scripts():
    fichiers = sorted(SCRIPTS_DIR.glob("*.py"))
    if not fichiers:
        return "Aucun script dans scripts/."
    return "\n".join(f.name for f in fichiers)


def executer_script(nom):
    nom = Path(nom).name
    p = SCRIPTS_DIR / nom
    if not p.exists():
        return "Script introuvable : " + nom
    try:
        r = subprocess.run([sys.executable, str(p)], cwd=str(SCRIPTS_DIR),
                           capture_output=True, text=True, timeout=30)
        return "Sortie:\n" + (r.stdout or "(vide)")[:1500] + ("\nErreurs:\n" + r.stderr[:500] if r.stderr else "")
    except Exception as e:
        return "Erreur execution : " + str(e)


if __name__ == "__main__":
    print("Code lab pret. Modeles tries :", MODELES_CODE)