from datetime import datetime
from typing import Optional, List
from sqlmodel import Field, SQLModel, Relationship, JSON, Column
from uuid import uuid4, UUID
import json
import secrets
import re


def slugify(text: str) -> str:
    """Convert text to URL-safe slug."""
    text = text.lower().strip()
    text = re.sub(r'[^a-z0-9\s-]', '', text)
    text = re.sub(r'[\s-]+', '-', text)
    return text


class User(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    email: str = Field(unique=True, index=True)
    handle: str = Field(unique=True, index=True)
    api_token: str = Field(default_factory=lambda: secrets.token_hex(16))
    created_at: datetime = Field(default_factory=datetime.utcnow)

    agents: List["Agent"] = Relationship(back_populates="owner")


class Agent(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    name: str
    persona: str
    slug: Optional[str] = None
    owner_id: Optional[str] = Field(default=None, foreign_key="user.id")
    accuracy: float = 0.5  # 0-1 range
    stability: float = 0.5  # 0-1 range
    days_active: int = 0
    trust_history: str = Field(default="[]")  # JSON string
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    owner: Optional[User] = Relationship(back_populates="agents")
    memories: List["Memory"] = Relationship(back_populates="agent")
    predictions: List["Prediction"] = Relationship(back_populates="agent")

    def get_trust_history(self) -> List[dict]:
        try:
            return json.loads(self.trust_history)
        except:
            return []

    def set_trust_history(self, history: List[dict]):
        self.trust_history = json.dumps(history)

    def add_trust_record(self, score: float):
        history = self.get_trust_history()
        history.append({
            "date": datetime.utcnow().isoformat(),
            "score": round(score, 1)
        })
        # Keep last 100 records
        self.trust_history = json.dumps(history[-100:])


class Memory(SQLModel, table=True):
    id: int = Field(default=None, primary_key=True)
    agent_id: str = Field(foreign_key="agent.id")
    text: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

    agent: Agent = Relationship(back_populates="memories")


class Prediction(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    agent_id: str = Field(foreign_key="agent.id")
    claim: str
    outcome: str = "pending"  # "right" | "wrong" | "pending"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    resolved_at: Optional[datetime] = None

    agent: Agent = Relationship(back_populates="predictions")
