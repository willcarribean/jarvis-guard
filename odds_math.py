from dataclasses import dataclass


def decimal_to_implied_prob(odds: float) -> float:
    """Convertit une cote décimale (> 1.0) en probabilité implicite [0, 1]."""
    if odds <= 1.0:
        raise ValueError(f"La cote décimale doit être > 1.0, reçu : {odds!r}")
    return 1.0 / odds


def implied_prob_to_decimal(prob: float) -> float:
    """Convertit une probabilité (0 < p <= 1) en cote décimale."""
    if not (0.0 < prob <= 1.0):
        raise ValueError(f"La probabilité doit être dans (0, 1], reçu : {prob!r}")
    return 1.0 / prob


def expected_value(stake: float, odds: float, win_prob: float) -> float:
    """Espérance de gain (EV) pour une mise donnée."""
    if stake < 0:
        raise ValueError(f"La mise doit être >= 0, reçu : {stake!r}")
    if odds <= 1.0:
        raise ValueError(f"La cote décimale doit être > 1.0, reçu : {odds!r}")
    if not (0.0 <= win_prob <= 1.0):
        raise ValueError(f"win_prob doit être dans [0, 1], reçu : {win_prob!r}")
    profit = stake * (odds - 1.0)
    return (win_prob * profit) - ((1.0 - win_prob) * stake)


def kelly_fraction(odds: float, win_prob: float, *, max_fraction: float = 1.0) -> float:
    """Fraction de Kelly (bornée à [0, max_fraction])."""
    if odds <= 1.0:
        raise ValueError(f"La cote décimale doit être > 1.0, reçu : {odds!r}")
    if not (0.0 <= win_prob <= 1.0):
        raise ValueError(f"win_prob doit être dans [0, 1], reçu : {win_prob!r}")
    b = odds - 1.0
    q = 1.0 - win_prob
    f = (b * win_prob - q) / b
    return max(0.0, min(max_fraction, f))


@dataclass(frozen=True)
class OddsSummary:
    decimal_odds: float
    implied_prob: float
    fair_odds: float
    edge: float


def summarize_odds(odds: float, estimated_prob: float) -> OddsSummary:
    """Résumé d'une opportunité : cote, proba implicite, cote juste et edge."""
    imp = decimal_to_implied_prob(odds)
    fair = implied_prob_to_decimal(estimated_prob)
    return OddsSummary(
        decimal_odds=odds,
        implied_prob=imp,
        fair_odds=fair,
        edge=estimated_prob - imp,
    )
