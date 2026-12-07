import pytest

from self_healing_cicd.redaction import sanitize_log


def test_redacts_assignment_bearer_and_provider_secrets() -> None:
    log = (
        "api_key=sample-secret-value password: 'another secret' "
        "Authorization: Bearer abc.def.ghi "
        "sk-12345678901234567890 ghp_123456789012345678901234567890123456"
    )

    sanitized = sanitize_log(log)

    assert "sample-secret-value" not in sanitized
    assert "another secret" not in sanitized
    assert "abc.def.ghi" not in sanitized
    assert "sk-12345678901234567890" not in sanitized
    assert "ghp_123456789012345678901234567890123456" not in sanitized
    assert sanitized.count("[REDACTED]") >= 5


def test_truncates_to_limit_and_marks_omitted_prefix() -> None:
    sanitized = sanitize_log("x" * 200, max_chars=80)

    assert len(sanitized) == 80
    assert sanitized.startswith("[earlier log content truncated]")


def test_rejects_limit_too_small_for_marker() -> None:
    with pytest.raises(ValueError, match="too small"):
        sanitize_log("log", max_chars=5)