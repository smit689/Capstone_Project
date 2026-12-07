import httpx
import pytest

from self_healing_cicd.adapters.github import GitHubAdapter, GitHubAdapterError
from self_healing_cicd.approval import ApprovalError, issue_approval, verify_approval
from self_healing_cicd.escalation import escalate_to_github
from self_healing_cicd.incidents import Incident
from self_healing_cicd.policy import PolicyDecision
from self_healing_cicd.proposal import Proposal
from self_healing_cicd.settings import Settings

SECRET = "x" * 24
SHA = "b" * 40


def adapter(handler) -> GitHubAdapter:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return GitHubAdapter(
        Settings(_env_file=None, github_repo="example/project", github_token=None), client=client
    )


def test_approval_round_trip_and_binding() -> None:
    token = issue_approval(SECRET, incident_id="i1", action_id="a", approver="alice", now=1000)
    assert verify_approval(SECRET, token, incident_id="i1", action_id="a", now=1100) == "alice"
    assert verify_approval(SECRET, token, incident_id="i2", action_id="a", now=1100) is None
    assert verify_approval(SECRET, token, incident_id="i1", action_id="b", now=1100) is None
    assert verify_approval(SECRET, token, incident_id="i1", action_id="a", now=5000) is None
    assert verify_approval("y" * 24, token, incident_id="i1", action_id="a", now=1100) is None
    assert verify_approval(
        SECRET, token, incident_id="i1", action_id="a",
        allowed_approvers=frozenset({"bob"}), now=1100,
    ) is None


def test_approval_rejects_tampering_and_weak_secret() -> None:
    token = issue_approval(SECRET, incident_id="i1", action_id="a", approver="alice", now=1000)
    assert verify_approval(SECRET, token[:-1] + "0", incident_id="i1", action_id="a", now=1) is None
    assert verify_approval(SECRET, "garbage", incident_id="i1", action_id="a") is None
    with pytest.raises(ApprovalError):
        issue_approval("short", incident_id="i", action_id="a", approver="alice")


def test_escalation_creates_issue_assigned_to_commit_author() -> None:
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path))
        if request.method == "GET":
            return httpx.Response(200, json={"author": {"login": "dev1"}})
        body = request.read().decode()
        assert "dev1" in body and "token=[REDACTED]" in body and "abc123" not in body
        return httpx.Response(201, json={"html_url": "https://github.com/example/project/issues/1"})

    proposal = Proposal(
        action="escalate", root_cause="bad config token=abc123", evidence=["log"],
        explanation="needs human", confidence=0.4,
    )
    result = escalate_to_github(
        adapter(handler), Incident("github_actions", "9", "Failed workflow: CI"),
        proposal=proposal, decision=PolicyDecision(False, "precondition_failed:x"), commit_sha=SHA,
    )
    assert result.assignee == "dev1" and result.issue_url.endswith("/issues/1")
    assert seen == [("GET", f"/repos/example/project/commits/{SHA}"),
                    ("POST", "/repos/example/project/issues")]


def test_rerun_failed_jobs_posts_and_surfaces_errors() -> None:
    def ok(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/repos/example/project/actions/runs/7/rerun-failed-jobs"
        return httpx.Response(201, json={})

    adapter(ok).rerun_failed_jobs(7)
    with pytest.raises(GitHubAdapterError, match="HTTP 403"):
        adapter(lambda r: httpx.Response(403)).rerun_failed_jobs(7)
