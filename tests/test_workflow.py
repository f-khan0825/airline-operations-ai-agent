import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.workflow import ProposalStore, WorkflowError

RECOMMENDATION = {
    "case_id": "BAG-1001", "recommended_action": "Review tracing.",
    "policy_ids": ["POL-001"], "approval_required": True, "action_executed": False,
}


def test_pending_cannot_execute(isolated_workflow_store):
    store = isolated_workflow_store
    proposal = store.create(RECOMMENDATION, "delayed")
    assert proposal["status"] == "pending"
    response = TestClient(app).post(f"/proposals/{proposal['proposal_id']}/execute", json={"operator": "demo"})
    assert response.status_code == 409
    assert store.get(proposal["proposal_id"])["simulated_task"] is None


def test_approved_execution_is_persisted_and_audited(isolated_workflow_store):
    store = isolated_workflow_store
    pid = store.create(RECOMMENDATION, "delayed")["proposal_id"]
    client = TestClient(app)
    assert client.post(f"/proposals/{pid}/decision", json={"decision": "approve", "reviewer": "reviewer", "note": "Reviewed policy"}).json()["status"] == "approved"
    result = client.post(f"/proposals/{pid}/execute", json={"operator": "operator"}).json()
    assert result["status"] == "executed"
    assert result["simulation_only"] is True
    assert result["simulated_task"]["case_id"] == "BAG-1001"
    assert ProposalStore(store.path).get(pid)["simulated_task"] == result["simulated_task"]
    events = client.get(f"/proposals/{pid}/audit").json()
    assert [event["event_type"] for event in events] == ["proposal_created", "approved", "simulation_executed"]
    assert events[1]["actor"] == "reviewer"
    assert client.post(f"/proposals/{pid}/execute", json={"operator": "operator"}).status_code == 409


def test_rejection_is_terminal(isolated_workflow_store):
    store = isolated_workflow_store
    pid = store.create(RECOMMENDATION, "delayed")["proposal_id"]
    store.decide(pid, "reject", "reviewer", "Needs investigation")
    with pytest.raises(WorkflowError):
        store.execute(pid, "operator")
    with pytest.raises(WorkflowError):
        store.decide(pid, "approve", "reviewer", "")
    assert store.get(pid)["status"] == "rejected"
    assert store.get(pid)["simulated_task"] is None


def test_list_and_not_found(isolated_workflow_store):
    store = isolated_workflow_store
    first = store.create(RECOMMENDATION, "delayed")["proposal_id"]
    second = store.create(RECOMMENDATION, "delayed")["proposal_id"]
    store.decide(second, "approve", "reviewer", "")
    client = TestClient(app)
    assert {p["proposal_id"] for p in client.get("/proposals").json()} == {first, second}
    assert [p["proposal_id"] for p in client.get("/proposals?status=pending").json()] == [first]
    assert client.get("/proposals/unknown").status_code == 404


def test_blank_reviewer_fails(isolated_workflow_store):
    pid = isolated_workflow_store.create(RECOMMENDATION, "delayed")["proposal_id"]
    client = TestClient(app)
    assert client.post(f"/proposals/{pid}/decision", json={"decision": "approve", "reviewer": " "}).status_code == 422
    assert isolated_workflow_store.get(pid)["status"] == "pending"
