"""Mock baggage operations API for an independent AI portfolio project."""

import json
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.workflow import ProposalStore, WorkflowError, get_store

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
CaseStatus = Literal["delayed", "damaged", "unlocated", "located"]


class BaggageCase(BaseModel):
    case_id: str
    bag_tag: str
    route: str
    status: CaseStatus
    hours_since_report: int
    last_known_location: str
    notes: str


class Policy(BaseModel):
    policy_id: str
    title: str
    category: CaseStatus
    text: str


def load_records(filename: str) -> list[dict]:
    return json.loads((DATA_DIR / filename).read_text(encoding="utf-8"))


CASES = [BaggageCase(**record) for record in load_records("cases.json")]
POLICIES = [Policy(**record) for record in load_records("policies.json")]

app = FastAPI(
    title="Airline Operations API",
    description="Fictional baggage cases and illustrative policies. Not affiliated with any airline.",
    version="0.2.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/cases", response_model=list[BaggageCase])
def list_cases(status: CaseStatus | None = None) -> list[BaggageCase]:
    return [case for case in CASES if status is None or case.status == status]


@app.get("/cases/{case_id}", response_model=BaggageCase)
def get_case(case_id: str) -> BaggageCase:
    for case in CASES:
        if case.case_id == case_id.upper():
            return case
    raise HTTPException(status_code=404, detail="Baggage case not found")


@app.get("/policies", response_model=list[Policy])
def list_policies(category: CaseStatus | None = None) -> list[Policy]:
    return [policy for policy in POLICIES if category is None or policy.category == category]


@app.get("/policies/{policy_id}", response_model=Policy)
def get_policy(policy_id: str) -> Policy:
    for policy in POLICIES:
        if policy.policy_id == policy_id.upper():
            return policy
    raise HTTPException(status_code=404, detail="Policy not found")


class AgentRequest(BaseModel):
    case_id: str
    question: str = "What should the baggage operations team do next?"


@app.post("/agent/analyze", tags=["AI agent"])
def analyze(request: AgentRequest, store: ProposalStore = Depends(get_store)):
    from app.agent import AgentError, OpenAIClient, analyze_case

    case = get_case(request.case_id)
    if not request.question.strip() or len(request.question) > 500:
        raise HTTPException(status_code=422, detail="Question must contain 1 to 500 characters.")
    client = None
    try:
        client = OpenAIClient()
        recommendation = analyze_case(
            client, case.model_dump(),
            [policy.model_dump() for policy in POLICIES],
            request.question,
        )
        proposal = store.create(recommendation, case.status)
        return {**recommendation, "proposal_id": proposal["proposal_id"],
                "proposal_status": proposal["status"], "planned_action": proposal["planned_action"]}
    except AgentError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from None
    finally:
        if client is not None:
            client.close()


ProposalStatus = Literal["pending", "approved", "rejected", "executed"]


class DecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    reviewer: str = Field(min_length=1, max_length=80, examples=["demo-reviewer"])
    note: str = Field(default="", max_length=500)


class ExecuteRequest(BaseModel):
    operator: str = Field(min_length=1, max_length=80, examples=["demo-operator"])


@app.get("/proposals", tags=["Approval workflow"])
def list_proposals(status: ProposalStatus | None = None, store: ProposalStore = Depends(get_store)):
    return store.list(status)


@app.get("/proposals/{proposal_id}", tags=["Approval workflow"])
def get_proposal(proposal_id: str, store: ProposalStore = Depends(get_store)):
    try:
        return store.get(proposal_id)
    except WorkflowError as exc:
        raise HTTPException(exc.status_code, str(exc)) from None


@app.post("/proposals/{proposal_id}/decision", tags=["Approval workflow"])
def decide_proposal(proposal_id: str, request: DecisionRequest, store: ProposalStore = Depends(get_store)):
    try:
        return store.decide(proposal_id, request.decision, request.reviewer, request.note)
    except WorkflowError as exc:
        raise HTTPException(exc.status_code, str(exc)) from None


@app.post("/proposals/{proposal_id}/execute", tags=["Approval workflow"])
def execute_proposal(proposal_id: str, request: ExecuteRequest, store: ProposalStore = Depends(get_store)):
    try:
        return store.execute(proposal_id, request.operator)
    except WorkflowError as exc:
        raise HTTPException(exc.status_code, str(exc)) from None


@app.get("/proposals/{proposal_id}/audit", tags=["Approval workflow"])
def proposal_audit(proposal_id: str, store: ProposalStore = Depends(get_store)):
    try:
        return store.audit(proposal_id)
    except WorkflowError as exc:
        raise HTTPException(exc.status_code, str(exc)) from None


# Serve the lightweight operations console from the same origin as the API.
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(STATIC_DIR / "index.html")
