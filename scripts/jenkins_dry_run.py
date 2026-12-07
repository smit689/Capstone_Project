import argparse
from pathlib import Path

from self_healing_cicd.adapters.jenkins import JenkinsAdapter
from self_healing_cicd.audit import AuditLog
from self_healing_cicd.guard import authorize_and_audit
from self_healing_cicd.preconditions import jenkins_build_is_failed
from self_healing_cicd.runbook import load_runbook
from self_healing_cicd.settings import Settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only Jenkins guard demonstration")
    parser.add_argument("job_name", help="Top-level Jenkins job name")
    parser.add_argument("build_number", type=int, help="Build number to inspect")
    args = parser.parse_args()

    runbook = load_runbook(Path("config/runbook.yaml"))
    audit = AuditLog(Path("data/audit.sqlite3"))
    with JenkinsAdapter(Settings()) as adapter:
        decision = authorize_and_audit(
            runbook,
            audit,
            f"jenkins:{args.job_name}:{args.build_number}",
            "rebuild_jenkins_after_flaky_test",
            prior_attempts=0,
            precondition_checkers={
                "build_is_failed": lambda: jenkins_build_is_failed(
                    adapter, args.job_name, args.build_number
                ),
            },
            execution_enabled=False,
        )

    print("Authorized:", decision.allowed)
    print("Reason:", decision.reason)
    print("Audit file: data/audit.sqlite3")


if __name__ == "__main__":
    main()