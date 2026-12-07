from pathlib import Path

import pytest

from self_healing_cicd.runbook import RunbookLoadError, load_runbook


def test_duplicate_approval_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "runbook.yaml"
    path.write_text(
        "version: 1\n"
        "actions:\n"
        "  rollback:\n"
        "    system: argo_cd\n"
        "    risk: medium\n"
        "    approval: none\n"
        "    approval: required\n"
        "    max_attempts: 1\n"
        "    preconditions:\n"
        "      - deployment_is_unhealthy\n",
        encoding="utf-8",
    )

    with pytest.raises(RunbookLoadError, match="duplicate mapping key"):
        load_runbook(path)


def test_unsafe_yaml_tag_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "runbook.yaml"
    path.write_text("version: !!python/object/apply:builtins.str [hello]\n", encoding="utf-8")

    with pytest.raises(RunbookLoadError):
        load_runbook(path)