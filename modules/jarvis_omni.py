import json
import socket
from datetime import UTC, datetime
from pathlib import Path


class JarvisOmni:
    """Socle unifié Jarvis Omni : mémoire, multi-appareils, talkie-walkie, BD/manga, 3D, cartes, PDF/captures."""

    def __init__(self, workspace_dir: Path):
        self.workspace = Path(workspace_dir)
        self.memory_file = self.workspace / "memory" / "jarvis_memory.jsonl"
        for sub in ("memory", "maps", "manga_bd", "assets_3d", "captures", "radio"):
            (self.workspace / sub).mkdir(parents=True, exist_ok=True)

    # 1. Mémoire évolutive (style Claude / Gemini)
    def remember(self, topic: str, fact: str, importance: int = 1) -> dict:
        entry = {
            "ts": datetime.now(UTC).isoformat(),
            "topic": topic.strip(),
            "fact": fact.strip(),
            "importance": importance,
        }
        with self.memory_file.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def recall(self, keyword: str = "") -> list[dict]:
        if not self.memory_file.is_file():
            return []
        kw = keyword.lower().strip()
        items = [json.loads(line) for line in self.memory_file.read_text(encoding="utf-8").splitlines() if line.strip()]
        return [i for i in items if not kw or kw in i["topic"].lower() or kw in i["fact"].lower()]

    # 2. Talkie-Walkie / Sync multi-appareils sur réseau local (UDP Broadcast)
    def broadcast_message(self, message: str, port: int = 50555) -> None:
        payload = json.dumps({"ts": datetime.now(UTC).isoformat(), "msg": message}).encode("utf-8")
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.sendto(payload, ("255.255.255.255", port))

    # 3. Génération de carte interactive (HTML Leaflet)
    def create_map_html(self, name: str, lat: float = 48.8566, lon: float = 2.3522, zoom: int = 12) -> Path:
        out = self.workspace / "maps" / f"{name}.html"
        html = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>{name}</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>html,body,#map{{height:100%;margin:0;}}</style></head>
<body><div id="map"></div><script>
const map = L.map('map').setView([{lat}, {lon}], {zoom});
L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png').addTo(map);
L.marker([{lat}, {lon}]).addTo(map).bindPopup('{name}').openPopup();
</script></body></html>"""
        out.write_text(html, encoding="utf-8")
        return out

    # 4. Squelette BD / Manga (avec cases & dialogues)
    def create_manga_storyboard(self, title: str, pages: int = 1) -> Path:
        out = self.workspace / "manga_bd" / f"{title}.json"
        data = {
            "title": title,
            "created": datetime.now(UTC).isoformat(),
            "pages": [{"page": i + 1, "panels": [{"desc": "À illustrer", "dialogue": ""}]} for i in range(pages)],
        }
        out.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return out

    # 5. Squelette Scène / Personnage / Paysage 3D (Three.js HTML)
    def create_3d_scene_html(self, name: str, scene_type: str = "paysage") -> Path:
        out = self.workspace / "assets_3d" / f"{name}_{scene_type}.html"
        html = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>{name} ({scene_type})</title>
<style>body{{margin:0;overflow:hidden;background:#0b1020;}}</style></head>
<body><script type="module">
import * as THREE from 'https://unpkg.com/three@0.160.0/build/three.module.js';
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(60, innerWidth/innerHeight, 0.1, 1000);
const renderer = new THREE.WebGLRenderer({{antialias:true}});
renderer.setSize(innerWidth, innerHeight); document.body.appendChild(renderer.domElement);
const light = new THREE.DirectionalLight(0xffffff, 1.5); light.position.set(5,10,7); scene.add(light);
const mesh = new THREE.Mesh(new THREE.BoxGeometry(1,1,1), new THREE.MeshStandardMaterial({{color:0x38bdf8}}));
scene.add(mesh); camera.position.z = 4;
function animate(){{requestAnimationFrame(animate); mesh.rotation.y += 0.01; renderer.render(scene, camera);}}
animate();
</script></body></html>"""
        out.write_text(html, encoding="utf-8")
        return out
