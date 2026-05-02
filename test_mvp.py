#!/usr/bin/env python3
"""
Standalone test script to verify Circus MVP functionality.
"""
import requests
import json
import time

BASE_URL = "http://localhost:7000"

def test_health():
    """Test health endpoint."""
    r = requests.get(f"{BASE_URL}/health")
    assert r.status_code == 200
    print("✓ Health check passed")

def test_list_agents():
    """Test listing agents."""
    r = requests.get(f"{BASE_URL}/agents")
    assert r.status_code == 200
    agents = r.json()
    assert len(agents) >= 2
    print(f"✓ Found {len(agents)} agents")
    return agents

def test_get_agent(agent_id):
    """Test getting agent details."""
    r = requests.get(f"{BASE_URL}/agents/{agent_id}")
    assert r.status_code == 200
    agent = r.json()
    print(f"✓ Agent {agent['name']}: trust={agent['trust_score']}, tier={agent['tier']}")
    return agent

def test_add_memory(agent_id):
    """Test adding memory."""
    r = requests.post(
        f"{BASE_URL}/agents/{agent_id}/memory",
        json={"text": "Test memory from MVP test script"}
    )
    assert r.status_code == 200
    memory = r.json()
    print(f"✓ Added memory: {memory['id']}")
    return memory

def test_create_prediction(agent_id):
    """Test creating prediction."""
    r = requests.post(
        f"{BASE_URL}/agents/{agent_id}/predict",
        json={"claim": "This MVP will work perfectly"}
    )
    assert r.status_code == 200
    prediction = r.json()
    print(f"✓ Created prediction: {prediction['id']}")
    return prediction

def test_resolve_prediction(prediction_id):
    """Test resolving prediction."""
    r = requests.post(
        f"{BASE_URL}/predictions/{prediction_id}/resolve",
        json={"outcome": "right"}
    )
    assert r.status_code == 200
    result = r.json()
    print(f"✓ Resolved prediction: trust_score={result['agent_trust_score']}")
    return result

def test_generate_jacket(agent_id):
    """Test jacket generation."""
    print(f"  Generating jacket for agent {agent_id[:8]}... (may take 10-15 seconds)")
    r = requests.post(
        f"{BASE_URL}/jacket/generate",
        json={"agent_id": agent_id},
        timeout=30
    )
    assert r.status_code == 200
    result = r.json()
    print(f"✓ Generated jacket: {result['card_url']}")
    print(f"  - Trust score: {result['trust_score']}")
    print(f"  - Tier: {result['tier']}")
    print(f"  - Badges: {len(result['badges'])}")
    return result

def main():
    print("\n🎪 Testing Circus MVP\n")

    try:
        test_health()
        agents = test_list_agents()

        # Test with first agent
        agent_id = agents[0]["id"]
        agent = test_get_agent(agent_id)

        memory = test_add_memory(agent_id)
        prediction = test_create_prediction(agent_id)
        test_resolve_prediction(prediction["id"])

        # Test jacket generation
        jacket = test_generate_jacket(agent_id)

        print("\n✅ All tests passed!\n")
        print(f"Card URL: {BASE_URL}{jacket['card_url']}")
        print(f"\nOpen http://localhost:7000 in your browser to see the frontend.\n")

    except AssertionError as e:
        print(f"\n❌ Test failed: {e}\n")
        return 1
    except Exception as e:
        print(f"\n❌ Error: {e}\n")
        return 1

    return 0

if __name__ == "__main__":
    exit(main())
