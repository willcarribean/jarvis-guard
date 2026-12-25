# Jarvis Guard

Architecture Python modulaire axée sur la sécurité, la journalisation et la testabilité.

## Modules principaux
- **Sécurité (Phase 1)** : `SECURITY.md`, `audit.py`, `policy.py`, `safety.py`, `paths.py`
- **Outils métier (Phase 2)** : `odds_math.py`, `story_projects.py`, `code_projects.py`, `assets_tools.py`
- **Intégration (Phase 3)** : `tools.py` (`JarvisTools`)
- **Suivi Sanctuary / Oui-Oui (Phase 4)** : `sanctuary_tracker.py`

## Lancer les tests
```powershell
python -m pytest -v tests/
