import os, sys, json, re, math, time, sqlite3, platform, shutil
import subprocess, threading, tempfile
from pathlib import Path
from urllib.parse import urlparse
import urllib.request

os.environ["KIVY_NO_ARGS"] = "1"
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.tabbedpanel import TabbedPanel, TabbedPanelItem
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.clock import Clock
from kivy.metrics import dp

APP_DIR = Path.home() / ".jarvis_guard"
APP_DIR.mkdir(exist_ok=True)
DB_PATH = APP_DIR / "data.db"
BASE_DIR = Path(__file__).parent
MODELS_DIR = BASE_DIR / "models"

# ==================== DATABASE ====================
class DB:
    def __init__(self):
        self.conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        self.conn.execute("""CREATE TABLE IF NOT EXISTS scans(
            id INTEGER PRIMARY KEY, kind TEXT, content TEXT,
            verdict TEXT, score REAL, ts REAL)""")
        self.conn.execute("""CREATE TABLE IF NOT EXISTS prices(
            id INTEGER PRIMARY KEY, product TEXT, store TEXT,
            price REAL, ts REAL)""")
        self.conn.commit()

    def log_scan(self, kind, content, verdict, score):
        self.conn.execute(
            "INSERT INTO scans(kind,content,verdict,score,ts) VALUES(?,?,?,?,?)",
            (kind, content[:500], verdict, score, time.time()))
        self.conn.commit()

    def log_price(self, product, store, price):
        self.conn.execute(
            "INSERT INTO prices(product,store,price,ts) VALUES(?,?,?,?)",
            (product, store, price, time.time()))
        self.conn.commit()

# ==================== ANALYSE ====================
SUSPICIOUS_TLDS = (".tk",".ml",".ga",".cf",".gq",".top",".xyz",".click",".country",".download")
SHORTENERS = ("bit.ly","tinyurl.com","t.co","goo.gl","ow.ly","is.gd","buff.ly","rebrand.ly","cutt.ly")
URGENCY_WORDS = ("urgent","immediat","immédiat","24h","48h","suspendu","bloqué","bloque","confirmez","cliquez","colis","amende","impots","impôts","cpf","caf")
CREDENTIAL_WORDS = ("mot de passe","password","code","otp","identifiant","iban","carte bancaire","cvv","sécurité","securite")

def entropy(s):
    if not s: return 0
    freq = {}
    for c in s: freq[c] = freq.get(c, 0) + 1
    return -sum((n/len(s))*math.log2(n/len(s)) for n in freq.values())

def scan_link(url):
    reasons, score = [], 0.0
    try:
        p = urlparse(url if "://" in url else "http://" + url)
    except Exception:
        return {"verdict": "invalid", "score": 1.0, "reasons": ["URL invalide"], "host": ""}
    host = (p.hostname or "").lower()
    path = ((p.path or "") + (p.query or "")).lower()

    if any(host.endswith(t) for t in SUSPICIOUS_TLDS):
        score += 0.35; reasons.append("TLD suspect")
    if any(host == s or host.endswith("." + s) for s in SHORTENERS):
        score += 0.25; reasons.append("lien raccourci")
    if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", host):
        score += 0.40; reasons.append("IP brute")
    if host.count(".") >= 4:
        score += 0.15; reasons.append("trop de sous-domaines")
    if len(url) > 120:
        score += 0.10; reasons.append("URL longue")
    for b in ("paypal","amazon","orange","free","sfr","bouygues","laposte","chronopost","impots","ameli","netflix"):
        if b in host and not host.endswith(b + ".com") and not host.endswith(b + ".fr"):
            score += 0.30; reasons.append(f"typosquat {b}")
    if entropy(host) > 4.2:
        score += 0.10; reasons.append("host aléatoire")
    if any(w in path for w in URGENCY_WORDS):
        score += 0.15; reasons.append("mots urgents")
    if any(w in path for w in CREDENTIAL_WORDS):
        score += 0.20; reasons.append("demande identifiants")
    if p.scheme == "http":
        score += 0.10; reasons.append("HTTP non chiffré")

    score = min(score, 1.0)
    verdict = "danger" if score >= 0.6 else "suspect" if score >= 0.35 else "safe"
    return {"verdict": verdict, "score": round(score, 2), "reasons": reasons, "host": host}

def analyze_sms(text):
    reasons, score = [], 0.0
    t = text.lower()
    hits = [w for w in URGENCY_WORDS if w in t]
    if hits: score += 0.20; reasons.append("urgence: " + ", ".join(hits[:3]))
    cred = [w for w in CREDENTIAL_WORDS if w in t]
    if cred: score += 0.30; reasons.append("identifiants: " + ", ".join(cred[:3]))
    for url in re.findall(r"https?://\S+|www\.\S+", text):
        r = scan_link(url)
        score += r["score"] * 0.5
        if r["verdict"] != "safe":
            reasons.append(f"lien {r['verdict']} ({r['host']})")
    score = min(score, 1.0)
    verdict = "danger" if score >= 0.65 else "suspect" if score >= 0.35 else "safe"
    return {"verdict": verdict, "score": round(score, 2), "reasons": reasons}

# ==================== PRIX ====================
class PriceTracker:
    def __init__(self, db): self.db = db
    def compare(self, query):
        cur = self.db.conn.execute(
            "SELECT product,store,price FROM prices WHERE product LIKE ? ORDER BY price ASC LIMIT 15",
            (f"%{query}%",))
        local = [{"product": r[0], "store": r[1], "price": r[2]} for r in cur.fetchall()]
        online = []
        try:
            import urllib.parse
            params = urllib.parse.urlencode({"product_name": query, "size": 15, "sort_by": "price"})
            req = urllib.request.Request(
                f"https://prices.openfoodfacts.org/api/v1/prices?{params}",
                headers={"User-Agent": "JarvisGuard/1.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                data = json.loads(r.read())
            for p in data.get("items", []):
                if p.get("price") is not None:
                    item = {"product": p.get("product_name", query),
                            "store": p.get("location_osm_name") or "?",
                            "price": p["price"]}
                    online.append(item)
                    self.db.log_price(item["product"], item["store"], item["price"])
        except Exception:
            pass
        items = online if online else local
        if not items: return {"query": query, "best": None, "all": []}
        best = min(items, key=lambda x: x["price"])
        return {"query": query, "best": best, "all": items[:10]}

# ==================== RÉSEAU ====================
def net_scan():
    sysn = platform.system()
    out = ""
    try:
        if sysn == "Windows":
            out = subprocess.getoutput("netstat -ano | findstr ESTABLISHED")
        elif sysn == "Linux" and shutil.which("ss"):
            out = subprocess.getoutput("ss -tunap state established")
        elif sysn == "Darwin":
            out = subprocess.getoutput("netstat -an | grep ESTABLISHED")
    except Exception:
        return {"count": 0, "suspicious": []}
    suspicious = []
    for line in out.splitlines():
        m = re.search(r"(\d+\.\d+\.\d+\.\d+):(\d+)", line)
        if not m: continue
        ip, port = m.group(1), int(m.group(2))
        if port in (80, 443, 53, 22, 993, 995, 587): continue
        if ip.startswith(("127.", "192.168.", "10.", "172.16.")): continue
        suspicious.append({"ip": ip, "port": port})
    return {"count": len(suspicious), "suspicious": suspicious[:20]}

# ==================== VOCAL ====================
class VoiceInterface:
    def __init__(self):
        self.model_path = MODELS_DIR / "vosk-fr"
        self.available = self.model_path.exists()
        self.model = None

    def _load_model(self):
        if self.model is None:
            from vosk import Model, SetLogLevel
            SetLogLevel(-1)
            self.model = Model(str(self.model_path))
        return self.model

    def listen_once(self, timeout=10.0, silence_dur=1.2, max_dur=15.0):
        import sounddevice as sd
        import numpy as np
        from vosk import KaldiRecognizer, SetLogLevel
        SetLogLevel(-1)
        model = self._load_model()
        rec = KaldiRecognizer(model, 16000)

        fs = 16000
        block = 1600  # 100 ms
        started = False
        start = time.time()
        silence_start = None
        speech_frames = []

        def callback(indata, frames, time_info, status):
            speech_frames.append(bytes(indata))

        with sd.RawInputStream(samplerate=fs, blocksize=block, dtype='int16',
                               channels=1, callback=callback):
            while True:
                time.sleep(0.05)
                while speech_frames:
                    chunk = speech_frames.pop(0)
                    arr = np.frombuffer(chunk, dtype=np.int16).astype(np.float32)
                    rms = float(np.sqrt(np.mean(arr * arr))) if len(arr) else 0
                    now = time.time()
                    rec.AcceptWaveform(chunk)

                    if not started and rms > 400:
                        started = True
                        silence_start = None
                    elif started:
                        if rms < 150:
                            if silence_start is None:
                                silence_start = now
                            elif now - silence_start > silence_dur:
                                return json.loads(rec.FinalResult()).get("text", "").strip()
                        else:
                            silence_start = None

                    if now - start > max_dur:
                        return json.loads(rec.FinalResult()).get("text", "").strip()

                if not started and time.time() - start > timeout:
                    return ""

    def speak(self, text):
        """Utilise la voix native Windows (SAPI) — instantané, hors ligne."""
        try:
            tmp = Path(tempfile.gettempdir()) / "jarvis_say.txt"
            tmp.write_text(text, encoding="utf-8")
            ps = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "$fr = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'fr-*' } | Select-Object -First 1; "
                "if ($fr) { $s.SelectVoice($fr.VoiceInfo.Name) }; "
                f"$s.Speak((Get-Content -Encoding UTF8 -Raw -Path '{tmp}'))"
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, timeout=60)
        except Exception as e:
            print("TTS erreur:", e)

# ==================== UI ====================
class Root(TabbedPanel):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.do_default_tab = False
        self.db = DB()
        self.prices = PriceTracker(self.db)
        self.voice = VoiceInterface()

        # Tab SMS/Lien
        t1 = TabbedPanelItem(text="SMS/Lien")
        b1 = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
        self.sms_in = TextInput(hint_text="Colle SMS ou URL...", multiline=True, size_hint_y=0.35)
        btn = Button(text="Analyser", size_hint_y=0.12)
        btn.bind(on_release=self.on_scan)
        self.sms_out = Label(text="Résultat", size_hint_y=0.53, halign="left", valign="top")
        b1.add_widget(self.sms_in); b1.add_widget(btn); b1.add_widget(self.sms_out)
        t1.add_widget(b1); self.add_widget(t1)

        # Tab Prix
        t2 = TabbedPanelItem(text="Prix")
        b2 = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
        self.p_in = TextInput(hint_text="lait, café, riz...", size_hint_y=0.12)
        btnp = Button(text="Chercher", size_hint_y=0.12)
        btnp.bind(on_release=self.on_price)
        self.p_out = Label(text="", size_hint_y=0.76, halign="left", valign="top")
        b2.add_widget(self.p_in); b2.add_widget(btnp); b2.add_widget(self.p_out)
        t2.add_widget(b2); self.add_widget(t2)

        # Tab Réseau
        t3 = TabbedPanelItem(text="Réseau")
        b3 = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
        btnn = Button(text="Scanner connexions", size_hint_y=0.15)
        btnn.bind(on_release=self.on_net)
        self.n_out = Label(text="", size_hint_y=0.85, halign="left", valign="top")
        b3.add_widget(btnn); b3.add_widget(self.n_out)
        t3.add_widget(b3); self.add_widget(t3)

        # Tab Vocal
        t4 = TabbedPanelItem(text="Vocal")
        b4 = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
        self.v_btn = Button(text="🎤 Parler", size_hint_y=0.2,
                            disabled=not self.voice.available)
        self.v_btn.bind(on_release=self.on_voice)
        self.v_out = Label(
            text="Prêt. Clique sur Parler puis dis une phrase."
                 if self.voice.available else "Modèle vocal absent (lance download_models.py)",
            size_hint_y=0.8, halign="left", valign="top")
        b4.add_widget(self.v_btn); b4.add_widget(self.v_out)
        t4.add_widget(b4); self.add_widget(t4)

    def on_scan(self, *_):
        text = self.sms_in.text.strip()
        if not text: return
        r = scan_link(text) if text.startswith(("http://", "https://", "www.")) else analyze_sms(text)
        self.db.log_scan("sms_or_link", text, r["verdict"], r["score"])
        self.sms_out.text = f"Verdict: {r['verdict'].upper()}\nScore: {r['score']}\nRaisons:\n  - " + "\n  - ".join(r.get("reasons", []))

    def on_price(self, *_):
        q = self.p_in.text.strip()
        if not q: return
        self.p_out.text = "Recherche..."
        def work():
            r = self.prices.compare(q)
            def show(dt):
                if not r["best"]:
                    self.p_out.text = "Aucun résultat."
                    return
                b = r["best"]
                lines = [f"Meilleur: {b['product']} - {b['price']}€ @ {b['store']}", ""]
                lines += [f"• {x['product']}: {x['price']}€ @ {x['store']}" for x in r["all"][:8]]
                self.p_out.text = "\n".join(lines)
            Clock.schedule_once(show, 0)
        threading.Thread(target=work, daemon=True).start()

    def on_net(self, *_):
        r = net_scan()
        self.n_out.text = "Aucune connexion inhabituelle." if r["count"] == 0 else "\n".join(f"{s['ip']}:{s['port']}" for s in r["suspicious"])

    def on_voice(self, *_):
        self.v_btn.disabled = True
        self.v_out.text = "🎤 Écoute en cours... parle maintenant."
        def work():
            try:
                text = self.voice.listen_once()
                if not text:
                    resp = "Je n'ai rien entendu."
                    final = "❌ Rien détecté."
                else:
                    r = scan_link(text) if text.startswith(("http", "www")) else analyze_sms(text)
                    final = f"Entendu : « {text} »\nVerdict : {r['verdict'].upper()} ({r['score']})"
                    if r.get("reasons"):
                        final += "\nRaisons : " + ", ".join(r["reasons"][:4])
                    if r["verdict"] == "danger":
                        resp = f"Attention, danger détecté. {text}"
                    elif r["verdict"] == "suspect":
                        resp = f"Prudence, message suspect. {text}"
                    else:
                        resp = f"Message sûr. {text}"
                self.voice.speak(resp)
                def show(dt):
                    self.v_out.text = final
                    self.v_btn.disabled = False
                Clock.schedule_once(show, 0)
            except Exception as e:
                Clock.schedule_once(
                    lambda dt: (setattr(self.v_out, "text", f"Erreur: {e}"),
                                setattr(self.v_btn, "disabled", False)), 0)
        threading.Thread(target=work, daemon=True).start()

class JarvisGuardApp(App):
    def build(self):
        self.title = "Jarvis Guard"
        return Root()

if __name__ == "__main__":
    JarvisGuardApp().run()