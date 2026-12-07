from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from self_healing_cicd.incident_store import IncidentStore


def test_claim_and_final_status_persist(tmp_path: Path) -> None:
    path = tmp_path / "incidents.sqlite3"
    store = IncidentStore(path)

    assert store.claim("github:123") is True
    assert store.claim("github:123") is False
    store.finish("github:123", "escalated")
    assert IncidentStore(path).get_status("github:123") == "escalated"
    assert IncidentStore(path).claim("github:123") is False


def test_concurrent_claims_have_one_winner(tmp_path: Path) -> None:
    store = IncidentStore(tmp_path / "incidents.sqlite3")
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: store.claim("github:123"), range(8)))

    assert results.count(True) == 1
    assert results.count(False) == 7
    assert store.get_status("github:123") == "in_progress"


def test_cannot_finish_an_unclaimed_or_already_finished_incident(tmp_path: Path) -> None:
    store = IncidentStore(tmp_path / "incidents.sqlite3")
    with pytest.raises(ValueError, match="not in progress"):
        store.finish("github:123", "resolved")

    assert store.claim("github:123") is True
    store.finish("github:123", "resolved")
    with pytest.raises(ValueError, match="not in progress"):
        store.finish("github:123", "escalated")


def test_failed_incident_can_be_released_and_retried(tmp_path: Path) -> None:
    store = IncidentStore(tmp_path / "incidents.sqlite3")
    assert store.claim("github:123") is True

    store.release("github:123")

    assert store.get_status("github:123") is None
    assert store.claim("github:123") is True
    store.release("github:123")
    assert store.get_status("github:123") is None