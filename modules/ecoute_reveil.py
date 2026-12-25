"""Script de veille vocale (préparé pour Vosk / mot de réveil)."""
from pathlib import Path


def main():
    print("Réveil vocal Jarvis prêt (connecter un modèle Vosk dans ./models).")
    print("Racine :", Path(__file__).resolve().parent.parent)


if __name__ == "__main__":
    main()
