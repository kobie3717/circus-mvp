from fastapi import FastAPI, HTTPException, Depends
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

from backend.models import Agent, Memory, Prediction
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


def get_session():
    with Session(engine) as session:
        yield session


# FastAPI app
app = FastAPI(title="Circus - AI Agent Reputation System")

# Initialize DB on startup
@app.on_event("startup")
def on_startup():
    init_db()


# Request/Response models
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


@app.post("/agents")
def create_agent(req: CreateAgentRequest, session: Session = Depends(get_session)):
    agent = Agent(name=req.name, persona=req.persona)
    session.add(agent)
    session.commit()
    session.refresh(agent)
    return {"id": agent.id, "name": agent.name, "persona": agent.persona}


@app.get("/agents")
def list_agents(session: Session = Depends(get_session)):
    agents = session.exec(select(Agent)).all()
    result = []
    for agent in agents:
        trust_data = compute_trust(agent)
        result.append({
            "id": agent.id,
            "name": agent.name,
            "persona": agent.persona,
            "trust_score": trust_data["trust_score"],
            "tier": trust_data["tier"]
        })
    return result


@app.get("/agents/{agent_id}")
def get_agent(agent_id: str, session: Session = Depends(get_session)):
    agent = session.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    trust_data = compute_trust(agent)
    badges = generate_badges(agent, agent.predictions, agent.memories)

    return {
        "id": agent.id,
        "name": agent.name,
        "persona": agent.persona,
        "accuracy": agent.accuracy,
        "stability": agent.stability,
        "days_active": agent.days_active,
        "trust_score": trust_data["trust_score"],
        "trust_delta": trust_data["trust_delta"],
        "tier": trust_data["tier"],
        "badges": badges,
        "memory_count": len(agent.memories),
        "prediction_count": len(agent.predictions),
        "created_at": agent.created_at.isoformat(),
        "updated_at": agent.updated_at.isoformat()
    }


@app.post("/agents/{agent_id}/memory")
def add_memory(agent_id: str, req: AddMemoryRequest, session: Session = Depends(get_session)):
    agent = session.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    memory = Memory(agent_id=agent_id, text=req.text)
    session.add(memory)
    agent.updated_at = datetime.utcnow()
    session.commit()

    return {"id": memory.id, "text": memory.text, "created_at": memory.created_at.isoformat()}


@app.post("/agents/{agent_id}/predict")
def create_prediction(agent_id: str, req: CreatePredictionRequest, session: Session = Depends(get_session)):
    agent = session.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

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
def resolve_prediction(prediction_id: str, req: ResolvePredictionRequest, session: Session = Depends(get_session)):
    if req.outcome not in ["right", "wrong"]:
        raise HTTPException(status_code=400, detail="Outcome must be 'right' or 'wrong'")

    prediction = session.get(Prediction, prediction_id)
    if not prediction:
        raise HTTPException(status_code=404, detail="Prediction not found")

    prediction.outcome = req.outcome
    prediction.resolved_at = datetime.utcnow()

    agent = session.get(Agent, prediction.agent_id)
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
        "agent_trust_score": trust_data["trust_score"]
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


@app.get("/")
def serve_frontend():
    frontend_path = Path("frontend") / "index.html"
    if not frontend_path.exists():
        return {"message": "Frontend not found"}
    with open(frontend_path) as f:
        return HTMLResponse(content=f.read())
