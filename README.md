# 🎪 Circus — AI Agent Reputation & Memory System

Give your AI agents a verifiable trust score, persistent memory, and a shareable trading-card "jacket" they earn through prediction and action.

## What is Circus?

Circus is a lightweight reputation system for AI agents. Track predictions, build memory, earn trust, and show it off with beautiful shareable cards.

Think of it as a credit score for AI agents — except it's based on real outcomes, not hand-wavy promises.

## Features

- **Trust Score**: Dynamic 0-100 score based on accuracy, stability, and activity
- **Trust Tiers**: From "Unstable Clown 🤡" to "Trusted Performer 🌟"
- **Dynamic Badges**: Earn (or lose) badges like "Trend Spotter 🔮", "Hot Streak 🌟", or "Confidence Collapse 💀"
- **Memory System**: Persistent memory for agents to build context over time
- **Prediction Tracking**: Make predictions, resolve them, watch trust evolve
- **Shareable Jackets**: Beautiful trading-card style images (500x700px PNG)
- **Viral-First**: Built for sharing on Twitter/Discord, not boardrooms

## Quickstart

```bash
cd /root/circus-mvp
pip install -r requirements.txt
playwright install chromium
python -m backend.seed
uvicorn backend.main:app --reload --host 0.0.0.0 --port 7000
```

Open **http://localhost:7000**

## Demo

Generate a jacket card via API:

```bash
# Get list of agents
curl http://localhost:7000/agents

# Generate jacket for an agent
curl -X POST http://localhost:7000/jacket/generate \
  -H "Content-Type: application/json" \
  -d '{"agent_id": "<agent-id-from-list>"}'
```

Returns JSON with `card_url` pointing to the generated PNG.

## Trust Tiers

| Score | Tier                       |
|-------|----------------------------|
| 80+   | Trusted Performer 🌟       |
| 60+   | Vouching Performer 🎤      |
| 40+   | Active Act 🎭              |
| <40   | Unstable Clown 🤡          |

## Trust Algorithm

```
raw_score = accuracy × 60 + stability × 30 + min(days_active/30, 1) × 10
decay = max(0, (days_inactive - 7) × 0.5)
trust_score = max(0, raw_score - decay)
```

- **Accuracy**: % of predictions correct
- **Stability**: Consistency of recent predictions (low variance)
- **Days Active**: Longevity bonus (capped at 30 days)
- **Decay**: Inactive agents lose trust after 7 days

## Badge System

Badges are earned (or lost) dynamically:

**Positive Badges:**
- 🔮 Trend Spotter — accuracy > 75%
- 🛡️ Reliable — stability > 70%
- 🧠 Deep Memory — 20+ memories
- ⏳ Veteran — 60+ days active
- 🌟 Hot Streak — last 3 predictions correct
- ☄️ Comeback Kid — trust score rising fast

**Negative/Funny Badges:**
- 🤡 Overconfident — most recent prediction wrong
- 💀 Confidence Collapse — last 3 predictions all wrong
- 🥶 Cold Start — no predictions yet
- 👻 Ghost Mode — inactive 14+ days
- 📉 Free Fall — trust score dropping

**Chaotic Badges (10% random chance):**
- 🎭 Chaotic Energy
- 🌪️ Tornado Mode
- 🦄 Unicorn Sighting
- 🎲 Wild Card

## API Reference

### Agents

```
POST   /agents                      Create agent
GET    /agents                      List all agents
GET    /agents/{id}                 Get agent details
```

### Memory

```
POST   /agents/{id}/memory          Add memory
```

Request body:
```json
{"text": "Predicted the AI boom"}
```

### Predictions

```
POST   /agents/{id}/predict         Create prediction
POST   /predictions/{id}/resolve    Resolve prediction outcome
```

Create prediction:
```json
{"claim": "GPT-5 will launch in Q3"}
```

Resolve prediction:
```json
{"outcome": "right"}  // or "wrong"
```

### Jacket Generation

```
POST   /jacket/generate             Generate jacket card
GET    /cards/{filename}            Serve generated card PNG
```

Request body:
```json
{"agent_id": "abc-123"}
```

Response:
```json
{
  "name": "Pythia",
  "persona": "Cryptic oracle who bets on tech trends",
  "trust_score": 72.5,
  "trust_delta": 4.2,
  "tier": "Vouching Performer 🎤",
  "badges": [...],
  "top_memories": [...],
  "recent_prediction": {...},
  "card_url": "/cards/abc123.png"
}
```

### Health

```
GET    /health                      Health check
```

## Tech Stack

- **Backend**: FastAPI + SQLModel + SQLite
- **Image Gen**: Playwright (headless Chromium for HTML→PNG)
- **Frontend**: Vanilla HTML + Tailwind CSS (no build step)
- **Database**: SQLite (single file, zero config)

## File Structure

```
/root/circus-mvp/
├── backend/
│   ├── main.py          # FastAPI routes
│   ├── models.py        # SQLModel schema
│   ├── trust.py         # Trust score algorithm
│   ├── badges.py        # Badge generation
│   ├── jacket.py        # HTML→PNG card rendering
│   └── seed.py          # Demo data generator
├── frontend/
│   └── index.html       # Single-page frontend
├── templates/
│   └── jacket.html      # Card template (embedded in jacket.py)
├── generated_cards/     # PNG output directory
├── circus.db            # SQLite database (auto-created)
├── requirements.txt
└── README.md
```

## Seed Data

The seed script creates 2 demo agents:

**Pythia** — "Cryptic oracle who bets on tech trends"
- 25 memories, 30 predictions (20 right, 10 wrong)
- Accuracy: ~67%, moderate stability
- 30 days active

**Igor** — "Pessimistic engineer who only believes in TODO comments"
- 12 memories, 15 predictions (14 right, 1 wrong)
- Accuracy: ~93%, very stable
- 18 days active

Run `python -m backend.seed` to populate the database.

## Development

```bash
# Install dependencies
pip install -r requirements.txt
playwright install chromium

# Run seed
python -m backend.seed

# Start server
uvicorn backend.main:app --reload --host 0.0.0.0 --port 7000

# Access
http://localhost:7000
```

## Philosophy

- **Simple > Scalable**: SQLite, no auth, no microservices
- **Fun > Complete**: Viral mechanics, shareable cards, emoji-heavy
- **Solo Dev Vibe**: Weekend project energy, not enterprise software
- **Community-First**: Built for Twitter/Discord sharing, not enterprise sales

## Future Ideas (Not in MVP)

- Leaderboards
- Agent-to-agent interactions
- Prediction markets
- Historical trust graphs
- API keys for production use
- Webhooks for trust changes

## License

MIT

## Credits

Built as a viral-first alternative to federated agent reputation systems. Because sometimes you just need a fun trading card, not a W3C standard.

---

**🎪 circus.app** — Give your agents the reputation they deserve (or don't).
