from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from self_healing_cicd.attempts import AttemptStore


def test_attempt_limit_persists_across_store_instances(tmp_path: Path) -> None:
    path = tmp_path / "attempts.sqlite3"
    first = AttemptStore(path)
    assert first.get_attempts("github:123", "rerun_test") == 0
    assert first.reserve("github:123", "rerun_test", 2) == 1
    assert first.get_attempts("github:123", "rerun_test") == 1
    assert AttemptStore(path).reserve("github:123", "rerun_test", 2) == 2
    assert first.get_attempts("github:123", "rerun_test") == 2
    assert first.reserve("github:123", "rerun_test", 2) is None
    assert first.reserve("github:456", "rerun_test", 2) == 1


def test_concurrent_reservations_cannot_exceed_limit(tmp_path: Path) -> None:
    store = AttemptStore(tmp_path / "attempts.sqlite3")
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: store.reserve("github:123", "rerun_test", 3), range(8)))

    assert sorted(result for result in results if result is not None) == [1, 2, 3]
    assert results.count(None) == 5


@pytest.mark.parametrize("limit", [0, -1, True])
def test_invalid_attempt_limits_are_rejected(tmp_path: Path, limit) -> None:
    store = AttemptStore(tmp_path / "attempts.sqlite3")
    with pytest.raises(ValueError, match="positive integer"):
        store.reserve("github:123", "rerun_test", limit)