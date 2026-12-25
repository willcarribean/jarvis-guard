from enum import StrEnum


class RiskLevel(StrEnum):
    N1 = "N1"  # Action locale dans une zone de confiance
    N2 = "N2"  # Confirmation explicite requise (chemin résolu)
    N3 = "N3"  # Action critique / isolation / réarmement manuel


class PolicyRegistry:
    """Registre central des niveaux de risque par action."""

    VERSION = "1.0.0"

    DEFAULT_LEVELS: dict[str, RiskLevel] = {
        "read_trusted": RiskLevel.N1,
        "create_project": RiskLevel.N1,
        "write_code_file": RiskLevel.N2,
        "open_external": RiskLevel.N2,
        "cut_sessions": RiskLevel.N2,
        "isolate_offline": RiskLevel.N3,
        "manual_rearm": RiskLevel.N3,
    }

    def __init__(self, overrides: dict[str, RiskLevel] | None = None):
        self._levels = dict(self.DEFAULT_LEVELS)
        if overrides:
            self._levels.update(overrides)

    @property
    def policy_version(self) -> str:
        return self.VERSION

    def level_for(self, action: str) -> RiskLevel:
        # Fail-safe : toute action inconnue est classée N3 par défaut.
        return self._levels.get(action, RiskLevel.N3)
