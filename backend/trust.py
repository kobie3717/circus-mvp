from datetime import datetime
from typing import Dict

TIER_THRESHOLDS = [
    (80, "Trusted Performer 🌟"),
    (60, "Vouching Performer 🎤"),
    (40, "Active Act 🎭"),
    (0, "Unstable Clown 🤡")
]


def compute_trust(agent) -> Dict:
    """
    Compute trust score based on:
    - accuracy (60 points)
    - stability (30 points)
    - days_active/30 capped at 1 (10 points)
    - decay if inactive >7 days
    """
    raw = (agent.accuracy * 60 +
           agent.stability * 30 +
           min(agent.days_active / 30, 1) * 10)

    # Decay if inactive >7 days since last update
    days_since = (datetime.utcnow() - agent.updated_at).days
    decay = max(0, (days_since - 7) * 0.5)
    score = max(0, raw - decay)

    # Compute delta from last recorded score
    history = agent.get_trust_history()
    last_recorded = history[-1]["score"] if history else 50.0  # default start
    delta = score - last_recorded

    # Find tier
    tier = next(t for thresh, t in TIER_THRESHOLDS if score >= thresh)

    return {
        "trust_score": round(score, 1),
        "trust_delta": round(delta, 1),
        "tier": tier
    }


def update_agent_metrics(agent, predictions):
    """
    Recalculate accuracy and stability based on predictions.
    Accuracy = % correct
    Stability = 1 - (variance in recent outcomes)
    """
    resolved = [p for p in predictions if p.outcome != "pending"]

    if not resolved:
        agent.accuracy = 0.5
        agent.stability = 0.5
        return

    # Accuracy
    correct = sum(1 for p in resolved if p.outcome == "right")
    agent.accuracy = correct / len(resolved)

    # Stability: look at last 10 predictions, measure consistency
    recent = resolved[-10:]
    if len(recent) >= 3:
        outcomes = [1 if p.outcome == "right" else 0 for p in recent]
        variance = sum((x - agent.accuracy) ** 2 for x in outcomes) / len(outcomes)
        agent.stability = max(0, 1 - (variance * 2))  # normalize
    else:
        agent.stability = 0.5
