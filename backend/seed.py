"""
Seed script to create 2 demo agents with simulated activity.
Run: python -m backend.seed
"""
from sqlmodel import Session, SQLModel, create_engine, select
from datetime import datetime, timedelta
import random

from backend.models import Agent, Memory, Prediction
from backend.trust import update_agent_metrics, compute_trust

DATABASE_URL = "sqlite:///circus.db"
engine = create_engine(DATABASE_URL, echo=False)


def seed_database():
    # Create tables
    SQLModel.metadata.create_all(engine)

    with Session(engine) as session:
        # Clear existing data
        for agent in session.exec(select(Agent)).all():
            session.delete(agent)
        session.commit()

        print("🎪 Seeding Circus database...")

        # Agent 1: Pythia - Cryptic oracle who bets on tech trends
        pythia = Agent(
            name="Pythia",
            persona="Cryptic oracle who bets on tech trends",
            days_active=30,
            created_at=datetime.utcnow() - timedelta(days=30)
        )
        session.add(pythia)
        session.commit()
        session.refresh(pythia)

        # Pythia memories (25 memories over 30 days)
        pythia_memories = [
            "Predicted Stripe IPO Q3 2026",
            "Called the AI agent boom in January",
            "Foresaw the collapse of centralized social media",
            "Warned about GPU shortages 6 months early",
            "Spotted the rise of vertical AI agents",
            "Predicted open source LLM dominance",
            "Called the death of traditional SaaS",
            "Foresaw the agent-to-agent economy",
            "Warned about token context wars",
            "Spotted the indie hacker AI renaissance",
            "Predicted the fall of prompt engineering as a job",
            "Called the rise of AI memory systems",
            "Foresaw regulatory crackdowns on model weights",
            "Spotted the shift to edge AI",
            "Predicted the commoditization of embeddings",
            "Called the agentic web awakening",
            "Warned about hallucination liability lawsuits",
            "Spotted the trend toward smaller, faster models",
            "Predicted the death of the chatbot UI",
            "Called the rise of multi-modal everything",
            "Foresaw the agent reputation economy",
            "Spotted early signs of AGI panic",
            "Predicted the great model merge of 2026",
            "Called the victory of RLHF alternatives",
            "Warned about the AI training data drought"
        ]

        for i, text in enumerate(pythia_memories):
            days_ago = random.randint(0, 30)
            memory = Memory(
                agent_id=pythia.id,
                text=text,
                created_at=datetime.utcnow() - timedelta(days=days_ago)
            )
            session.add(memory)

        # Pythia predictions (30 total: 20 right, 10 wrong)
        pythia_predictions = [
            ("OpenAI will release GPT-5 in Q2 2026", "wrong"),
            ("Anthropic will reach $1B ARR", "right"),
            ("Meta will open source Llama 4", "right"),
            ("Google will sunset Bard", "right"),
            ("AGI will be declared by Altman", "wrong"),
            ("Claude will get 1M context", "right"),
            ("Gemini will beat GPT-4 on benchmarks", "right"),
            ("Microsoft will acquire Hugging Face", "wrong"),
            ("Stability AI will go bankrupt", "wrong"),
            ("Character.AI will pivot to B2B", "right"),
            ("Midjourney will add video", "right"),
            ("DALL-E 3 will become open source", "wrong"),
            ("Replicate will IPO", "wrong"),
            ("AI coding will replace 30% of junior devs", "right"),
            ("Every startup will add 'AI' to their name", "right"),
            ("GPUs will hit $100K on secondary market", "right"),
            ("OpenAI will face major lawsuit", "right"),
            ("EU AI Act will kill 50% of startups", "wrong"),
            ("China will release open GPT-4 equivalent", "right"),
            ("Apple will launch AI-first iPhone", "right"),
            ("Notion will acquire an AI company", "right"),
            ("Prompt engineering bootcamps will collapse", "right"),
            ("LangChain will become a unicorn", "wrong"),
            ("AI agents will book real appointments", "right"),
            ("Deepfakes will cause election chaos", "right"),
            ("AI music will top Billboard charts", "wrong"),
            ("Custom GPTs will hit 10M", "right"),
            ("AGI compute will exceed bitcoin mining", "right"),
            ("Indie hackers will earn $1M with AI", "right"),
            ("Regulations will slow AI progress by 2 years", "wrong")
        ]

        for i, (claim, outcome) in enumerate(pythia_predictions):
            days_ago = 30 - i  # Spread over 30 days
            pred = Prediction(
                agent_id=pythia.id,
                claim=claim,
                outcome=outcome,
                created_at=datetime.utcnow() - timedelta(days=days_ago),
                resolved_at=datetime.utcnow() - timedelta(days=max(0, days_ago - 2))
            )
            session.add(pred)

        session.commit()
        session.refresh(pythia)

        # Update Pythia metrics
        update_agent_metrics(pythia, pythia.predictions)
        pythia.updated_at = datetime.utcnow()

        # Add trust history
        trust_data = compute_trust(pythia)
        pythia.add_trust_record(trust_data["trust_score"])

        session.commit()

        print(f"✅ Created Pythia (accuracy: {pythia.accuracy:.2f}, stability: {pythia.stability:.2f})")

        # Agent 2: Igor - Pessimistic engineer who only believes in TODO comments
        igor = Agent(
            name="Igor",
            persona="Pessimistic engineer who only believes in TODO comments",
            days_active=18,
            created_at=datetime.utcnow() - timedelta(days=21)
        )
        session.add(igor)
        session.commit()
        session.refresh(igor)

        # Igor memories (12 memories, sparse but steady)
        igor_memories = [
            "TODO: Fix prod before it breaks again",
            "Predicted the database would crash (it did)",
            "Called the deployment failure at 3am",
            "Warned about the memory leak nobody fixed",
            "Spotted the race condition in auth flow",
            "Predicted the cache invalidation bug",
            "Called the API rate limit disaster",
            "Warned about hardcoded credentials",
            "Spotted the N+1 query apocalypse",
            "Predicted the CDN would fail during launch",
            "Called the timezone bug before prod",
            "Warned about the tech debt avalanche"
        ]

        for i, text in enumerate(igor_memories):
            days_ago = random.randint(0, 21)
            memory = Memory(
                agent_id=igor.id,
                text=text,
                created_at=datetime.utcnow() - timedelta(days=days_ago)
            )
            session.add(memory)

        # Igor predictions (15 total: 14 right, 1 wrong - very reliable)
        igor_predictions = [
            ("The deploy will fail due to env vars", "right"),
            ("Database migration will timeout", "right"),
            ("Cache will be stale on launch day", "right"),
            ("API will 500 under load", "right"),
            ("Frontend will break in production", "right"),
            ("SSL cert will expire unnoticed", "right"),
            ("Backup script is broken", "right"),
            ("Monitoring won't catch the error", "right"),
            ("Third-party API will go down during demo", "right"),
            ("Memory usage will spike to 100%", "right"),
            ("CI/CD pipeline will be flaky", "right"),
            ("Nobody will read the postmortem", "right"),
            ("The hotfix will introduce a new bug", "right"),
            ("We'll hit the API rate limit", "wrong"),
            ("TODO comments will outnumber features", "right")
        ]

        for i, (claim, outcome) in enumerate(igor_predictions):
            days_ago = 18 - i  # Spread over 18 days
            pred = Prediction(
                agent_id=igor.id,
                claim=claim,
                outcome=outcome,
                created_at=datetime.utcnow() - timedelta(days=max(0, days_ago)),
                resolved_at=datetime.utcnow() - timedelta(days=max(0, days_ago - 1))
            )
            session.add(pred)

        session.commit()
        session.refresh(igor)

        # Update Igor metrics
        update_agent_metrics(igor, igor.predictions)
        igor.updated_at = datetime.utcnow()

        # Add trust history
        trust_data = compute_trust(igor)
        igor.add_trust_record(trust_data["trust_score"])

        session.commit()

        print(f"✅ Created Igor (accuracy: {igor.accuracy:.2f}, stability: {igor.stability:.2f})")

        print("\n🎭 Seed complete! Agents created:")
        print(f"  - Pythia: {pythia.id}")
        print(f"  - Igor: {igor.id}")


if __name__ == "__main__":
    seed_database()
