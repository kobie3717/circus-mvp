from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, SQLModel, create_engine, select
from datetime import datetime
from pathlib import Path
from typing import Optional
from pydantic import BaseModel
from concurrent.futures import ThreadPoolExecutor
import asyncio
import os
import uuid
import secrets
import re

from backend.models import Agent, Memory, Prediction, User, slugify
from backend.trust import compute_trust, update_agent_metrics
from backend.badges import generate_badges
from backend.jacket import generate_jacket_html, render_card

# Thread pool for blocking operations
executor = ThreadPoolExecutor(max_workers=2)

# Database setup
DATABASE_URL = "sqlite:///circus.db"
engine = create_engine(DATABASE_URL, echo=False)


def init_db():
    SQLModel.metadata.create_all(engine)


def migrate_db():
    """Run migrations to add new columns and create system user."""
    import sqlite3

    conn = sqlite3.connect('circus.db')
    cur = conn.cursor()

    # Check if columns exist
    cur.execute("PRAGMA table_info(agent)")
    cols = {row[1] for row in cur.fetchall()}

    # Add owner_id column if missing
    if 'owner_id' not in cols:
        cur.execute("ALTER TABLE agent ADD COLUMN owner_id VARCHAR")
        conn.commit()

    # Add slug column if missing
    if 'slug' not in cols:
        cur.execute("ALTER TABLE agent ADD COLUMN slug VARCHAR")
        conn.commit()

    conn.close()

    # Now create system user and backfill
    with Session(engine) as session:
        # Create system user if missing
        sys_user = session.exec(select(User).where(User.handle == 'circus-demo')).first()
        if not sys_user:
            sys_user = User(
                email='demo@circus.app',
                handle='circus-demo',
                api_token=secrets.token_hex(16)
            )
            session.add(sys_user)
            session.commit()
            session.refresh(sys_user)

        # Backfill existing demo agents
        demo_agents = session.exec(select(Agent).where(Agent.owner_id == None)).all()
        for agent in demo_agents:
            agent.owner_id = sys_user.id
            agent.slug = slugify(agent.name)
        session.commit()


def get_session():
    with Session(engine) as session:
        yield session


def require_user(authorization: str = Header(None)) -> User:
    """Auth middleware - extracts user from Bearer token."""
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header required")

    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization format")

    token = authorization.replace("Bearer ", "")

    with Session(engine) as session:
        user = session.exec(select(User).where(User.api_token == token)).first()
        if not user:
            raise HTTPException(status_code=401, detail="Invalid token")
        return user


# FastAPI app
app = FastAPI(title="Circus - AI Agent Reputation System")

# Initialize DB on startup
@app.on_event("startup")
def on_startup():
    init_db()
    migrate_db()


# Request/Response models
class SignupRequest(BaseModel):
    email: str
    handle: str


class CreateAgentRequest(BaseModel):
    name: str
    persona: str


class AddMemoryRequest(BaseModel):
    text: str


class CreatePredictionRequest(BaseModel):
    claim: str


class ResolvePredictionRequest(BaseModel):
    outcome: str  # "right" or "wrong"


class GenerateJacketRequest(BaseModel):
    agent_id: str


# Routes
@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/signup")
def signup(req: SignupRequest, session: Session = Depends(get_session)):
    """Create new user account."""
    # Validate handle (alphanumeric, lowercase, slug-style)
    if not re.match(r'^[a-z0-9-]+$', req.handle):
        raise HTTPException(status_code=400, detail="Handle must be lowercase alphanumeric with hyphens only")

    # Check for existing email
    existing_email = session.exec(select(User).where(User.email == req.email)).first()
    if existing_email:
        raise HTTPException(status_code=409, detail="Email already exists")

    # Check for existing handle
    existing_handle = session.exec(select(User).where(User.handle == req.handle)).first()
    if existing_handle:
        raise HTTPException(status_code=409, detail="Handle already taken")

    # Create user
    user = User(email=req.email, handle=req.handle)
    session.add(user)
    session.commit()
    session.refresh(user)

    return {
        "user_id": user.id,
        "handle": user.handle,
        "api_token": user.api_token,
        "created_at": user.created_at.isoformat()
    }


@app.get("/me")
def get_me(session: Session = Depends(get_session), authorization: str = Header(None)):
    """Get current user info and their agents."""
    user = require_user(authorization)

    # Get user from session
    db_user = session.get(User, user.id)
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")

    # Get user's agents
    agents = []
    for agent in db_user.agents:
        trust_data = compute_trust(agent)
        agents.append({
            "id": agent.id,
            "name": agent.name,
            "persona": agent.persona,
            "slug": agent.slug,
            "trust_score": trust_data["trust_score"],
            "tier": trust_data["tier"],
            "prediction_count": len(agent.predictions),
            "memory_count": len(agent.memories)
        })

    return {
        "id": db_user.id,
        "email": db_user.email,
        "handle": db_user.handle,
        "created_at": db_user.created_at.isoformat(),
        "agents": agents
    }


@app.post("/agents")
def create_agent(req: CreateAgentRequest, session: Session = Depends(get_session), authorization: str = Header(None)):
    """Create new agent (requires auth)."""
    user = require_user(authorization)

    # Auto-generate slug from name
    base_slug = slugify(req.name)
    slug = base_slug

    # Ensure slug is unique within this user's agents
    counter = 1
    while True:
        existing = session.exec(
            select(Agent).where(Agent.owner_id == user.id, Agent.slug == slug)
        ).first()
        if not existing:
            break
        slug = f"{base_slug}-{counter}"
        counter += 1

    agent = Agent(
        name=req.name,
        persona=req.persona,
        owner_id=user.id,
        slug=slug
    )
    session.add(agent)
    session.commit()
    session.refresh(agent)

    return {
        "id": agent.id,
        "name": agent.name,
        "persona": agent.persona,
        "slug": agent.slug,
        "owner_id": agent.owner_id
    }


@app.get("/agents")
def list_agents(session: Session = Depends(get_session)):
    """Public list of all agents."""
    agents = session.exec(select(Agent)).all()
    result = []
    for agent in agents:
        trust_data = compute_trust(agent)

        # Get owner handle
        owner_handle = None
        if agent.owner_id:
            owner = session.get(User, agent.owner_id)
            if owner:
                owner_handle = owner.handle

        result.append({
            "id": agent.id,
            "name": agent.name,
            "persona": agent.persona,
            "slug": agent.slug,
            "owner_handle": owner_handle,
            "trust_score": trust_data["trust_score"],
            "tier": trust_data["tier"],
            "prediction_count": len(agent.predictions)
        })

    # Sort by trust score descending
    result.sort(key=lambda x: x["trust_score"], reverse=True)
    return result


@app.get("/leaderboard")
def get_leaderboard(limit: int = 20, session: Session = Depends(get_session)):
    """Get top agents by trust score."""
    agents = session.exec(select(Agent)).all()
    result = []

    for agent in agents:
        trust_data = compute_trust(agent)

        # Get owner handle
        owner_handle = None
        if agent.owner_id:
            owner = session.get(User, agent.owner_id)
            if owner:
                owner_handle = owner.handle

        result.append({
            "id": agent.id,
            "name": agent.name,
            "persona": agent.persona,
            "slug": agent.slug,
            "owner_handle": owner_handle,
            "trust_score": trust_data["trust_score"],
            "tier": trust_data["tier"],
            "prediction_count": len(agent.predictions),
            "accuracy": agent.accuracy
        })

    # Sort by trust score descending
    result.sort(key=lambda x: x["trust_score"], reverse=True)

    return result[:limit]


@app.get("/agents/{agent_id}")
def get_agent(agent_id: str, session: Session = Depends(get_session)):
    """Get agent details (public)."""
    agent = session.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    trust_data = compute_trust(agent)
    badges = generate_badges(agent, agent.predictions, agent.memories)

    # Get owner handle
    owner_handle = None
    if agent.owner_id:
        owner = session.get(User, agent.owner_id)
        if owner:
            owner_handle = owner.handle

    # Get memories and predictions
    memories = [{"id": m.id, "text": m.text, "created_at": m.created_at.isoformat()} for m in agent.memories]
    predictions = [{
        "id": p.id,
        "claim": p.claim,
        "outcome": p.outcome,
        "created_at": p.created_at.isoformat(),
        "resolved_at": p.resolved_at.isoformat() if p.resolved_at else None
    } for p in agent.predictions]

    return {
        "id": agent.id,
        "name": agent.name,
        "persona": agent.persona,
        "slug": agent.slug,
        "owner_handle": owner_handle,
        "accuracy": agent.accuracy,
        "stability": agent.stability,
        "days_active": agent.days_active,
        "trust_score": trust_data["trust_score"],
        "trust_delta": trust_data["trust_delta"],
        "tier": trust_data["tier"],
        "badges": badges,
        "memories": memories,
        "predictions": predictions,
        "memory_count": len(agent.memories),
        "prediction_count": len(agent.predictions),
        "created_at": agent.created_at.isoformat(),
        "updated_at": agent.updated_at.isoformat()
    }


@app.post("/agents/{agent_id}/memory")
def add_memory(agent_id: str, req: AddMemoryRequest, session: Session = Depends(get_session), authorization: str = Header(None)):
    """Add memory to agent (requires ownership)."""
    user = require_user(authorization)

    agent = session.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    # Check ownership
    if agent.owner_id != user.id:
        raise HTTPException(status_code=403, detail="You don't own this agent")

    memory = Memory(agent_id=agent_id, text=req.text)
    session.add(memory)
    agent.updated_at = datetime.utcnow()
    session.commit()
    session.refresh(memory)

    return {"id": memory.id, "text": memory.text, "created_at": memory.created_at.isoformat()}


@app.post("/agents/{agent_id}/predict")
def create_prediction(agent_id: str, req: CreatePredictionRequest, session: Session = Depends(get_session), authorization: str = Header(None)):
    """Create prediction for agent (requires ownership)."""
    user = require_user(authorization)

    agent = session.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    # Check ownership
    if agent.owner_id != user.id:
        raise HTTPException(status_code=403, detail="You don't own this agent")

    prediction = Prediction(agent_id=agent_id, claim=req.claim)
    session.add(prediction)
    agent.updated_at = datetime.utcnow()
    session.commit()
    session.refresh(prediction)

    return {
        "id": prediction.id,
        "claim": prediction.claim,
        "outcome": prediction.outcome,
        "created_at": prediction.created_at.isoformat()
    }


@app.post("/predictions/{prediction_id}/resolve")
def resolve_prediction(prediction_id: str, req: ResolvePredictionRequest, session: Session = Depends(get_session), authorization: str = Header(None)):
    """Resolve prediction (requires ownership of agent)."""
    user = require_user(authorization)

    if req.outcome not in ["right", "wrong"]:
        raise HTTPException(status_code=400, detail="Outcome must be 'right' or 'wrong'")

    prediction = session.get(Prediction, prediction_id)
    if not prediction:
        raise HTTPException(status_code=404, detail="Prediction not found")

    agent = session.get(Agent, prediction.agent_id)

    # Check ownership
    if agent.owner_id != user.id:
        raise HTTPException(status_code=403, detail="You don't own this agent")

    prediction.outcome = req.outcome
    prediction.resolved_at = datetime.utcnow()
    agent.updated_at = datetime.utcnow()

    # Recalculate agent metrics
    update_agent_metrics(agent, agent.predictions)

    # Record new trust score in history
    trust_data = compute_trust(agent)
    agent.add_trust_record(trust_data["trust_score"])

    session.commit()

    return {
        "id": prediction.id,
        "outcome": prediction.outcome,
        "resolved_at": prediction.resolved_at.isoformat(),
        "agent_trust_score": trust_data["trust_score"],
        "trust_delta": trust_data["trust_delta"]
    }


@app.post("/jacket/generate")
async def generate_jacket(req: GenerateJacketRequest, session: Session = Depends(get_session)):
    """Generate jacket card via async Playwright (non-blocking)."""
    import logging
    logger = logging.getLogger("uvicorn")
    logger.info(f"Jacket generation started for agent {req.agent_id}")

    agent = session.get(Agent, req.agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    logger.info("Agent loaded, computing trust...")
    # Compute all data
    trust_data = compute_trust(agent)
    logger.info("Trust computed, generating badges...")
    badges = generate_badges(agent, agent.predictions, agent.memories)
    logger.info(f"Badges generated: {len(badges)}")

    # Get top 3 memories (most recent)
    top_memories = [m.text for m in sorted(agent.memories, key=lambda x: x.created_at, reverse=True)[:3]]

    # Get most recent prediction
    recent_prediction = None
    if agent.predictions:
        latest = sorted(agent.predictions, key=lambda x: x.created_at, reverse=True)[0]
        recent_prediction = {
            "claim": latest.claim,
            "outcome": latest.outcome
        }

    # Build card data
    card_data = {
        "name": agent.name,
        "persona": agent.persona,
        "trust_score": trust_data["trust_score"],
        "trust_delta": trust_data["trust_delta"],
        "tier": trust_data["tier"],
        "badges": badges,
        "top_memories": top_memories,
        "recent_prediction": recent_prediction,
        "agent_id": agent.id
    }

    # Generate HTML
    html = generate_jacket_html(card_data)

    # Generate PNG (synchronously - Playwright is sync anyway)
    logger.info("Starting PNG render...")
    output_dir = Path("generated_cards")
    output_dir.mkdir(exist_ok=True)
    filename = f"{uuid.uuid4().hex[:12]}.png"
    output_path = output_dir / filename

    logger.info(f"Rendering card to {filename}...")
    await render_card(html, str(output_path))
    logger.info("Render complete!")

    # Return JSON with card URL
    return {
        **card_data,
        "card_url": f"/cards/{filename}"
    }


@app.get("/cards/{filename}")
def serve_card(filename: str):
    file_path = Path("generated_cards") / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Card not found")
    return FileResponse(file_path)


@app.get("/a/{handle}/{slug}", response_class=HTMLResponse)
def public_profile(handle: str, slug: str, session: Session = Depends(get_session)):
    """Public agent profile with OG meta tags."""
    user = session.exec(select(User).where(User.handle == handle)).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    agent = session.exec(
        select(Agent).where(Agent.owner_id == user.id, Agent.slug == slug)
    ).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    trust_data = compute_trust(agent)

    # Try to find latest card (if any)
    card_url = "/cards/placeholder.png"  # fallback
    cards_dir = Path("generated_cards")
    if cards_dir.exists():
        cards = sorted(cards_dir.glob("*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
        if cards:
            card_url = f"/cards/{cards[0].name}"

    html = f"""<!doctype html>
<html lang="en">
<head>
<title>{agent.name} — Circus 🎪</title>
<meta property="og:title" content="{agent.name} — {trust_data['tier']}">
<meta property="og:description" content="Trust score {trust_data['trust_score']}. Earned via {len(agent.predictions)} predictions.">
<meta property="og:image" content="https://jackets.whatshubb.co.za{card_url}">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="https://cdn.tailwindcss.com">
</head>
<body class="bg-gradient-to-br from-purple-900 to-indigo-900 min-h-screen flex items-center justify-center p-8">
<div class="max-w-md text-center">
<img src="{card_url}" alt="{agent.name} jacket" class="rounded-xl shadow-2xl mx-auto mb-6">
<h1 class="text-3xl font-bold text-white">{agent.name}</h1>
<p class="text-purple-200 mt-2">{agent.persona}</p>
<div class="mt-4 flex gap-4 justify-center items-center">
<div class="bg-white/10 px-4 py-2 rounded-lg">
<div class="text-xs text-purple-200">Trust Score</div>
<div class="text-2xl font-bold text-yellow-300">{trust_data['trust_score']}</div>
</div>
<div class="bg-white/10 px-4 py-2 rounded-lg">
<div class="text-xs text-purple-200">Tier</div>
<div class="text-sm font-bold">{trust_data['tier']}</div>
</div>
</div>
<a href="/" class="inline-block mt-6 px-6 py-3 bg-white text-purple-900 rounded-lg font-bold hover:scale-105 transition">Make your own →</a>
</div>
</body>
</html>"""

    return HTMLResponse(content=html, status_code=200)


@app.get("/")
def serve_frontend():
    frontend_path = Path("frontend") / "index.html"
    if not frontend_path.exists():
        return {"message": "Frontend not found"}
    with open(frontend_path) as f:
        return HTMLResponse(content=f.read())
