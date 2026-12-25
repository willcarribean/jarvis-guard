from typing import Callable

from audit import AuditLogger, Outcome
from policy import PolicyRegistry, RiskLevel


class ConfirmationManager:
    """Encadre l'exécution des actions selon le niveau de risque (N1/N2/N3)."""

    def __init__(
        self,
        audit: AuditLogger,
        policy: PolicyRegistry,
        confirm_callback: Callable[[str, RiskLevel, str], bool] | None = None,
    ):
        self._audit = audit
        self._policy = policy
        self._confirm_callback = confirm_callback

    def authorize(self, action: str, target: str, reason: str = "") -> bool:
        level = self._policy.level_for(action)

        if level is RiskLevel.N1:
            self._audit.log(
                action, Outcome.ALLOWED, level=level, target=target, reason=reason
            )
            return True

        if self._confirm_callback is None:
            self._audit.log(
                action, Outcome.DENIED, level=level, target=target,
                reason="aucun callback de confirmation fourni",
            )
            return False

        approved = bool(self._confirm_callback(target, level, reason))
        self._audit.log(
            action,
            Outcome.ALLOWED if approved else Outcome.DENIED,
            level=level,
            target=target,
            reason=reason,
        )
        return approved
