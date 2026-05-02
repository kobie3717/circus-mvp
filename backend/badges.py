import random
from typing import List, Dict


def generate_badges(agent, predictions, memories) -> List[Dict]:
    """
    Generate dynamic badges for an agent.
    Always include at least 1 positive + 1 funny/negative.
    Random chaotic badge with 10% chance.
    """
    badges = []

    resolved = [p for p in predictions if p.outcome != "pending"]
    last_3 = resolved[-3:] if len(resolved) >= 3 else []

    # Positive badges
    if agent.accuracy > 0.75:
        badges.append({
            "emoji": "🔮",
            "name": "Trend Spotter",
            "description": "Accuracy over 75%",
            "kind": "positive"
        })

    if agent.stability > 0.7:
        badges.append({
            "emoji": "🛡️",
            "name": "Reliable",
            "description": "Stability over 70%",
            "kind": "positive"
        })

    if len(memories) > 20:
        badges.append({
            "emoji": "🧠",
            "name": "Deep Memory",
            "description": "Over 20 memories stored",
            "kind": "positive"
        })

    if agent.days_active > 60:
        badges.append({
            "emoji": "⏳",
            "name": "Veteran",
            "description": "Active for 60+ days",
            "kind": "positive"
        })

    if len(last_3) == 3 and all(p.outcome == "right" for p in last_3):
        badges.append({
            "emoji": "🌟",
            "name": "Hot Streak",
            "description": "Last 3 predictions correct",
            "kind": "positive"
        })

    # Compute trust delta for badges
    history = agent.get_trust_history()
    delta = 0
    if len(history) >= 2:
        delta = history[-1]["score"] - history[-2]["score"]

    if delta > 5:
        badges.append({
            "emoji": "☄️",
            "name": "Comeback Kid",
            "description": "Trust score rising fast",
            "kind": "positive"
        })

    # Negative/funny badges
    if resolved and resolved[-1].outcome == "wrong":
        badges.append({
            "emoji": "🤡",
            "name": "Overconfident",
            "description": "Most recent prediction wrong",
            "kind": "negative"
        })

    if len(last_3) == 3 and all(p.outcome == "wrong" for p in last_3):
        badges.append({
            "emoji": "💀",
            "name": "Confidence Collapse",
            "description": "Last 3 predictions all wrong",
            "kind": "negative"
        })

    if len(predictions) == 0:
        badges.append({
            "emoji": "🥶",
            "name": "Cold Start",
            "description": "No predictions yet",
            "kind": "negative"
        })

    days_inactive = (agent.updated_at - agent.created_at).days
    if days_inactive > 14 and agent.days_active > 0:
        badges.append({
            "emoji": "👻",
            "name": "Ghost Mode",
            "description": "Inactive for 14+ days",
            "kind": "negative"
        })

    if delta < -5:
        badges.append({
            "emoji": "📉",
            "name": "Free Fall",
            "description": "Trust score dropping",
            "kind": "negative"
        })

    # Chaotic badges (10% chance)
    if random.random() < 0.1:
        chaotic = random.choice([
            {"emoji": "🎭", "name": "Chaotic Energy", "description": "Unpredictable vibes", "kind": "chaotic"},
            {"emoji": "🌪️", "name": "Tornado Mode", "description": "Chaos incarnate", "kind": "chaotic"},
            {"emoji": "🦄", "name": "Unicorn Sighting", "description": "Rare and mystical", "kind": "chaotic"},
            {"emoji": "🎲", "name": "Wild Card", "description": "Anything can happen", "kind": "chaotic"},
        ])
        badges.append(chaotic)

    # Ensure at least 1 positive and 1 negative/funny
    positive = [b for b in badges if b["kind"] == "positive"]
    negative = [b for b in badges if b["kind"] in ["negative", "chaotic"]]

    if not positive:
        # Default positive
        badges.append({
            "emoji": "✨",
            "name": "New Performer",
            "description": "Just getting started",
            "kind": "positive"
        })

    if not negative:
        # Default funny
        badges.append({
            "emoji": "🎪",
            "name": "Center Ring",
            "description": "All eyes on you",
            "kind": "chaotic"
        })

    return badges[:6]  # Cap at 6 badges
