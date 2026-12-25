import urllib.request, zipfile, os

os.makedirs("models", exist_ok=True)
url = "https://alphacephei.com/vosk/models/vosk-model-small-fr-0.22.zip"
zpath = "models/vosk.zip"

if not os.path.exists("models/vosk-fr"):
    if not os.path.exists(zpath):
        print("Téléchargement du modèle Vosk (~40 Mo)...")
        urllib.request.urlretrieve(url, zpath)
    print("Décompression...")
    with zipfile.ZipFile(zpath) as z:
        z.extractall("models")
    os.rename("models/vosk-model-small-fr-0.22", "models/vosk-fr")

print("OK modele pret : models/vosk-fr")