# Contrat de sécurité — Jarvis Guard

## Principes
- **Assume breach** : tout composant local peut être compromis ou contourné.
- **Fail-safe** : en cas d'erreur d'audit ou d'incertitude, on journalise l'échec et on refuse l'action sensible.
- **Défense en profondeur** : `resolve()` et la liste d'extensions `DANGEREUX` ne sont qu'une hygiène, pas une barrière de sécurité.

## Niveaux de confirmation
- **N1** : action réversible dans une zone de confiance.
- **N2** : écriture ou ouverture hors zone de confiance (confirmation explicite affichant le chemin résolu).
- **N3** : escalade système / coupure réseau (verrouillée, sans réarmement automatique).

## Limites documentées
- **TOCTOU** : les lanceurs système ouvrent un chemin, pas un descripteur de fichier.
- **Isolation réseau** : `COMMAND_SUCCEEDED` signifie que la commande a retourné `0`, pas que toutes les interfaces (Ethernet, VPN, IPv6) sont vérifiées coupées.
- **Watchdog** : un test TCP sortant est un signal indicatif, pas une preuve universelle de confinement.
