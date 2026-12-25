# os_adapter.py : adaptation Windows / macOS / Linux
import os
import platform
import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

SYS = platform.system()
HOME = Path.home()


def is_admin() -> bool:
    try:
        if SYS == "Windows":
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        return os.geteuid() == 0
    except (AttributeError, OSError):
        return False


def _real_dirs() -> dict:
    found = {}
    try:
        if SYS == "Windows":
            import winreg
            key = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
            names = {
                "desktop": "Desktop", "documents": "Personal",
                "downloads": "{374DE290-123F-4565-9164-39C4925E467B}",
                "pictures": "My Pictures", "music": "My Music", "videos": "My Video",
            }
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
                for ours, theirs in names.items():
                    try:
                        value = winreg.QueryValueEx(k, theirs)[0]
                        found[ours] = Path(os.path.expandvars(value))
                    except OSError:
                        pass
        elif SYS == "Linux":
            config = HOME / ".config" / "user-dirs.dirs"
            if config.exists():
                names = {
                    "DESKTOP": "desktop", "DOCUMENTS": "documents",
                    "DOWNLOAD": "downloads", "PICTURES": "pictures",
                    "MUSIC": "music", "VIDEOS": "videos",
                }
                for line in config.read_text(encoding="utf-8").splitlines():
                    m = re.match(r'XDG_(\w+)_DIR="(.*)"', line)
                    if m and m[1] in names:
                        found[names[m[1]]] = Path(m[2].replace("$HOME", str(HOME)))
    except OSError:
        pass
    return found


def known_dirs() -> dict:
    base = {
        "desktop": HOME / "Desktop",
        "documents": HOME / "Documents",
        "downloads": HOME / "Downloads",
        "pictures": HOME / "Pictures",
        "music": HOME / "Music",
        "videos": HOME / ("Movies" if SYS == "Darwin" else "Videos"),
    }
    base.update(_real_dirs())
    aliases = {
        "desktop": ("bureau",),
        "downloads": ("téléchargements", "telechargements"),
        "pictures": ("images", "photos"),
        "music": ("musique",),
        "videos": ("vidéos", "videos"),
    }
    result = dict(base)
    for name, others in aliases.items():
        for other in others:
            result[other] = base[name]
    if SYS == "Darwin":
        result["public"] = HOME / "Public"
    return result


DANGEREUX = {".exe", ".bat", ".cmd", ".ps1", ".com", ".scr",
             ".vbs", ".js", ".jar", ".app", ".command", ".sh"}


def open_path(path) -> bool:
    path = Path(path).expanduser()
    if not path.exists():
        return False
    if path.is_file() and path.suffix.lower() in DANGEREUX:
        print(f"⛔ Ouverture refusée (fichier exécutable) : {path}")
        return False
    try:
        if SYS == "Windows":
            os.startfile(str(path))
        else:
            tool = "open" if SYS == "Darwin" else "xdg-open"
            subprocess.Popen([tool, str(path.resolve())])
        return True
    except OSError as e:
        print("Ouverture impossible :", e)
        return False


def _run(cmd, **kwargs):
    return subprocess.run(cmd, capture_output=True, timeout=60, **kwargs)


def net_established() -> str:
    try:
        if SYS == "Windows":
            cmd = ["netstat", "-ano"]
        elif SYS == "Darwin":
            cmd = ["lsof", "-i", "-n", "-P"]
        elif shutil.which("ss"):
            return _run(["ss", "-tunp", "state", "established"], text=True).stdout.strip()
        else:
            cmd = ["netstat", "-an"]
        out = _run(cmd, text=True, errors="replace").stdout
        return "\n".join(l for l in out.splitlines() if "ESTABLISHED" in l)
    except (OSError, subprocess.SubprocessError):
        return ""


def temp_dirs() -> list:
    dirs = [Path(tempfile.gettempdir())]
    if SYS == "Windows":
        wt = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Temp"
        if wt.exists() and wt not in dirs:
            dirs.append(wt)
    return dirs


def _speak_sync(text: str) -> bool:
    try:
        if SYS == "Windows":
            ps = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "$fr = $s.GetInstalledVoices() | Where-Object "
                "{ $_.VoiceInfo.Culture.Name -like 'fr-*' } | Select-Object -First 1; "
                "if ($fr) { $s.SelectVoice($fr.VoiceInfo.Name) }; "
                "$s.Speak($env:JARVIS_TEXT)"
            )
            env = {**os.environ, "JARVIS_TEXT": text}
            return _run(["powershell", "-NoProfile", "-Command", ps], env=env).returncode == 0
        data = text.encode("utf-8")
        if SYS == "Darwin":
            for voice in ("Amélie", "Thomas", "Audrey", "Aurelie"):
                if _run(["say", "-v", voice], input=data).returncode == 0:
                    return True
            return _run(["say"], input=data).returncode == 0
        engine = shutil.which("espeak-ng") or shutil.which("espeak")
        if engine:
            return _run([engine, "-v", "fr", "--stdin"], input=data).returncode == 0
        return False
    except (OSError, subprocess.SubprocessError) as e:
        print("TTS erreur :", e)
        return False


def speak_native(text: str, bloquer: bool = True) -> bool:
    if not text.strip():
        return False
    if bloquer:
        return _speak_sync(text)
    threading.Thread(target=_speak_sync, args=(text,), daemon=True).start()
    return True


if __name__ == "__main__":
    print("Système :", SYS, "| admin :", is_admin())
    for name, folder in known_dirs().items():
        print(f"  {name} -> {folder}")
    print("Voix disponible :", speak_native("Bonjour, je suis Oui-Oui."))