import json

import pytest
from fastapi.testclient import TestClient

from app.agent import AgentError, analyze_case, cosine, retrieve_policies
from app.main import CASES, POLICIES, app

CASE = CASES[0].model_dump()
POLICY_DATA = [policy.model_dump() for policy in POLICIES]


class FakeAI:
    def __init__(self, citation="POL-001", case_id="BAG-1001", incomplete=False):
        self.citation = citation
        self.case_id = case_id
        self.incomplete = incomplete
        self.requests = []
        self.closed = False

    def response(self, **payload):
        # Make a snapshot: the live history list is extended after each call.
        self.requests.append(json.loads(json.dumps(payload)))
        tool = payload["tool_choice"]
        if tool == "none":
            return {"status": "incomplete" if self.incomplete else "completed", "output": [{
                "type": "message", "content": [{"type": "output_text", "text": json.dumps({
                    "summary": "The bag is delayed.",
                    "recommended_action": "Verify tracing and coordinate delivery for human review.",
                    "rationale": "The delayed baggage policy requires confirmation and review.",
                    "policy_ids": [self.citation],
                })}],
            }]}
        name = tool["name"]
        arguments = {"case_id": self.case_id} if name == "get_baggage_case" else {"query": "delayed baggage"}
        return {"status": "completed", "output": [{
            "type": "function_call", "name": name, "call_id": f"call_{name}",
            "arguments": json.dumps(arguments),
        }]}

    def embed(self, texts):
        return [[1.0, 0.0], [1.0, 0.0], [0.0, 1.0], [-1.0, 0.0], [0.6, 0.8]]

    def close(self):
        self.closed = True


def test_recommendation_requires_approval_and_grounding():
    fake = FakeAI()
    result = analyze_case(fake, CASE, POLICY_DATA, "What next?")
    assert result["approval_required"] is True
    assert result["action_executed"] is False
    assert result["citations"][0]["policy_id"] == "POL-001"
    assert result["tools_used"] == ["get_baggage_case", "search_policies"]
    assert len(fake.requests) == 3
    tool_results = [x for x in fake.requests[-1]["input"] if x.get("type") == "function_call_output"]
    assert len(tool_results) == 2
    assert json.loads(tool_results[0]["output"])["case_id"] == "BAG-1001"


def test_rejects_unknown_citation():
    with pytest.raises(AgentError, match="unknown or duplicate"):
        analyze_case(FakeAI(citation="POL-999"), CASE, POLICY_DATA, "What next?")


def test_rejects_non_applicable_citation():
    with pytest.raises(AgentError, match="applicable"):
        analyze_case(FakeAI(citation="POL-004"), CASE, POLICY_DATA, "What next?")


def test_rejects_wrong_case():
    with pytest.raises(AgentError, match="other than"):
        analyze_case(FakeAI(case_id="BAG-1002"), CASE, POLICY_DATA, "What next?")


def test_rejects_incomplete_response():
    with pytest.raises(AgentError, match="did not complete"):
        analyze_case(FakeAI(incomplete=True), CASE, POLICY_DATA, "What next?")


def test_retrieval_keeps_applicable_policy():
    retrieved = retrieve_policies(FakeAI(), "tracing", "unlocated", POLICY_DATA)
    assert len(retrieved) == 2
    assert "POL-003" in {policy["policy_id"] for policy in retrieved}


def test_cosine_similarity():
    assert cosine([1.0, 0.0], [1.0, 0.0]) == 1.0
    assert cosine([1.0, 0.0], [0.0, 1.0]) == 0.0


def test_agent_endpoint(monkeypatch):
    fake = FakeAI()
    monkeypatch.setattr("app.agent.OpenAIClient", lambda: fake)
    response = TestClient(app).post("/agent/analyze", json={"case_id": "BAG-1001"})
    assert response.status_code == 200
    assert response.json()["approval_required"] is True
    assert response.json()["proposal_status"] == "pending"
    assert response.json()["proposal_id"]
    assert fake.closed


def test_unknown_case_avoids_provider(monkeypatch):
    def no_client():
        raise AssertionError("Provider must not be called for unknown cases")
    monkeypatch.setattr("app.agent.OpenAIClient", no_client)
    assert TestClient(app).post("/agent/analyze", json={"case_id": "unknown"}).status_code == 404


def test_unavailable_provider(monkeypatch):
    def unavailable():
        raise AgentError("OpenAI unavailable", 503)
    monkeypatch.setattr("app.agent.OpenAIClient", unavailable)
    response = TestClient(app).post("/agent/analyze", json={"case_id": "BAG-1001"})
    assert response.status_code == 503
    assert response.json() == {"detail": "OpenAI unavailable"}


def test_oversized_question_does_not_call_provider(monkeypatch):
    def no_client():
        raise AssertionError("Provider must not be called for oversized questions")
    monkeypatch.setattr("app.agent.OpenAIClient", no_client)
    response = TestClient(app).post("/agent/analyze", json={"case_id": "BAG-1001", "question": "x" * 501})
    assert response.status_code == 422


def test_azure_live_ai_is_disabled_by_default(monkeypatch):
    from app.agent import OpenAIClient
    monkeypatch.setenv("WEBSITE_SITE_NAME", "baggageops-test")
    monkeypatch.delenv("AIRLINE_ENABLE_LIVE_AI", raising=False)
    with pytest.raises(AgentError, match="Live AI is disabled"):
        OpenAIClient()
