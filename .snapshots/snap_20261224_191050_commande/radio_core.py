# radio_core.py - version complete
import json
import os
import platform
import shutil
import struct
import subprocess
import time
import wave
from pathlib import Path

SYS = platform.system()
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

CATALOGUE = {
    "tres_courte_portee": {
        "label": "Tres courte et courte portee",
        "reseaux": {
            "RFID": "badges, etiquettes antivol",
            "NFC": "paiement sans contact",
            "Bluetooth / BLE": "ecouteurs, montres, capteurs",
            "UWB": "localisation precise d'objets",
            "Zigbee / Z-Wave / Thread": "maison connectee",
            "Wi-Fi": "reseau local sans fil",
            "DECT": "telephones fixes sans fil",
        },
    },
    "mobiles": {
        "label": "Reseaux mobiles",
        "reseaux": {
            "2G (GSM)": "appels, SMS",
            "3G": "Internet mobile",
            "4G (LTE)": "Internet haut debit",
            "5G": "Internet tres haut debit",
        },
    },
    "longue_portee_faible_debit": {
        "label": "Longue portee, faible debit (IoT)",
        "reseaux": {
            "LoRaWAN": "capteurs, compteurs",
            "Sigfox": "capteurs",
            "NB-IoT": "compteurs, objets",
            "LTE-M": "objets mobiles",
        },
    },
    "satellite": {
        "label": "Satellite",
        "reseaux": {
            "Starlink": "Internet satellite",
            "Iridium": "telephonie satellite",
            "Inmarsat": "Internet/voix satellite",
            "GPS": "positionnement (reception seule)",
            "Galileo": "positionnement (reception seule)",
            "GLONASS": "positionnement (reception seule)",
            "BeiDou": "positionnement (reception seule)",
        },
    },
    "radio": {
        "label": "Radio",
        "reseaux": {
            "AM / FM / DAB+ / TNT": "diffusion",
            "PMR446": "talkies-walkies courte portee",
            "CB": "talkies-walkies",
            "Radioamateur HF / VHF / UHF": "radio amateur",
            "TETRA / TETRAPOL / DMR": "reseaux professionnels et secours",
            "Aviation / Marine VHF-HF": "communications pro",
            "Morse": "telegraphie",
        },
    },
}

MORSE = {
    "A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.",
    "G": "--.", "H": "....", "I": "..", "J": ".---", "K": "-.-", "L": ".-..",
    "M": "--", "N": "-.", "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.",
    "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-",
    "Y": "-.--", "Z": "--..",
    "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-",
    "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.",
    ".": ".-.-.-", ",": "--..--", "?": "..--..", "!": "-.-.--",
    "/": "-..-.", "-": "-....-", " ": "/",
}
MORSE_INV = {v: k for k, v in MORSE.items()}


def morse_encode(text):
    text = text.upper()
    return " ".join(MORSE.get(c, "") for c in text if MORSE.get(c, ""))


def morse_decode(code):
    out = []
    for part in code.strip().split(" "):
        if part == "/":
            out.append(" ")
        elif part in MORSE_INV:
            out.append(MORSE_INV[part])
        else:
            out.append("?")
    return "".join(out)


def morse_to_wav(text, wav_path, freq=700, unit=0.08, samplerate=16000):
    import math
    code = morse_encode(text)
    samples = []

    def tone(dur):
        n = int(dur * samplerate)
        for i in range(n):
            samples.append(int(20000 * math.sin(2 * math.pi * freq * i / samplerate)))

    def silence(dur):
        samples.extend([0] * int(dur * samplerate))

    for ch in code:
        if ch == ".":
            tone(unit)
            silence(unit)
        elif ch == "-":
            tone(unit * 3)
            silence(unit)
        elif ch == " ":
            silence(unit * 3)
        elif ch == "/":
            silence(unit * 6)
    silence(unit)

    wav_path = Path(wav_path)
    with wave.open(str(wav_path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(samplerate)
        w.writeframes(b"".join(struct.pack("<h", s) for s in samples))
    return wav_path


def _have(cmd):
    return shutil.which(cmd) is not None


def detect_local_networks():
    res = {
        "system": SYS,
        "wifi": [],
        "bluetooth": [],
        "ethernet": [],
        "gps": "absent",
        "sdr": "absent",
    }

    # Wi-Fi
    try:
        if SYS == "Windows":
            out = subprocess.getoutput("netsh wlan show interfaces")
            for line in out.splitlines():
                if "SSID" in line and "BSSID" not in line:
                    res["wifi"].append(line.strip())
        else:
            out = subprocess.getoutput("nmcli -t -f active,ssid dev wifi 2>/dev/null | grep '^yes'")
            for l in out.splitlines():
                parts = l.split(":")
                if len(parts) > 1:
                    res["wifi"].append(parts[1])
    except Exception:
        pass

    # Ethernet
    try:
        if SYS == "Windows":
            out = subprocess.getoutput("ipconfig")
            if "Ethernet" in out:
                res["ethernet"].append("interface Ethernet detectee")
        else:
            out = subprocess.getoutput("ip -br link 2>/dev/null")
            for l in out.splitlines():
                if l.startswith(("eth", "en")):
                    res["ethernet"].append(l.strip())
    except Exception:
        pass

    # Bluetooth
    try:
        if _have("bluetoothctl"):
            out = subprocess.getoutput("bluetoothctl list 2>/dev/null")
            for l in out.splitlines():
                if l.strip():
                    res["bluetooth"].append(l.strip())
        elif SYS == "Windows":
            out = subprocess.getoutput(
                'powershell -NoProfile -Command "Get-PnpDevice -Class Bluetooth | Select-Object -First 5 FriendlyName"'
            )
            if "Bluetooth" in out:
                res["bluetooth"].append("adaptateur Bluetooth present")
    except Exception:
        pass

    # GPS
    for port in ("COM3", "COM4", "COM5", "/dev/ttyUSB0", "/dev/ttyACM0"):
        if Path(port).exists():
            res["gps"] = "candidat " + port
            break

    # SDR
    if _have("rtl_test") or _have("rtl_sdr") or _have("hackrf_info"):
        res["sdr"] = "SDR detecte"

    return res


def read_gps_nmea(port=None, timeout=2.0):
    try:
        import serial
    except Exception:
        return {"ok": False, "error": "pyserial absent (pip install pyserial)"}

    candidates = [port] if port else ["COM3", "COM4", "COM5", "/dev/ttyUSB0", "/dev/ttyACM0"]
    for p in candidates:
        if not p:
            continue
        try:
            with serial.Serial(p, 9600, timeout=timeout) as ser:
                end = time.time() + timeout
                while time.time() < end:
                    line = ser.readline().decode(errors="ignore").strip()
                    if line.startswith(("$GPGGA", "$GPRMC", "$GNGGA", "$GNRMC")):
                        return {"ok": True, "port": p, "nmea": line}
        except Exception:
            continue
    return {"ok": False, "error": "Aucun GPS NMEA detecte"}


def crisis_network_report():
    local = detect_local_networks()
    secours = []
    if local["wifi"] or local["ethernet"]:
        secours.append("Reseau local LAN/Wi-Fi encore disponible (mode hors-ligne Jarvis OK)")
    if local["bluetooth"]:
        secours.append("Bluetooth/BLE disponible pour appairage local")
    if local["gps"] != "absent":
        secours.append("GPS detecte (" + str(local["gps"]) + ") - positionnement satellite possible")
    secours.append("Morse audio/lumiere disponible hors reseau")
    if local["sdr"] != "absent":
        secours.append("SDR detecte : reception radio passive possible")
    return {"local": local, "secours": secours, "crise": "mode local prioritaire"}