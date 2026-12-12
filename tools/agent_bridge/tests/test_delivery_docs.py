from __future__ import annotations

import json
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
from agent_bridge import bridge, core, delivery, delivery_docs
from agent_bridge.errors import ApprovalError, ConcurrencyLimitError, DeliveryError


FAKE_CLAUDE = """#!/usr/bin/env python3
import json
import sys

prompt = sys.stdin.read()
print(json.dumps({"type": "result", "subtype": "success", "is_error": False,
                  "result": "ok", "session_id": "fake"}), flush=True)
"""


def contract_text(
    task_id: str,
    *,
    role: str = "pm",
    phase: str = "requirements",
    allowed_paths: list[str] | None = None,
) -> str:
    paths = allowed_paths if allowed_paths is not None else ["docs/"]
    allowed = ", ".join(f'"{item}"' for item in paths)
    metadata = (
        f'task_id = "{task_id}"\n'
        'spec = "MGR"\n'
        f'role = "{role}"\n'
        f'phase = "{phase}"\n'
        'base_branch = "main"\n'
        f"allowed_paths = [{allowed}]\n"
        "forbidden_paths = []\n"
        "depends_on = []\n"
        'allowed_tools = ["Read", "Write", "Edit", "Glob", "Grep"]\n'
        "timeout_seconds = 60\n"
        "verification = []\n"
    )
    return f"<!--\n{metadata}-->\n\n## 背景\n"


def write_contract(
    path: Path,
    task_id: str,
    **kwargs: str | list[str] | None,
) -> Path:
    path.write_text(contract_text(task_id, **kwargs), encoding="utf-8")
    return path


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


def make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.email", "tester@example.com")
    git(repo, "config", "user.name", "Tester")
    (repo / "README.md").write_text("init\n", encoding="utf-8")
    git(repo, "add", "README.md")
    git(repo, "commit", "-m", "init")
    return repo


def prepare(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake = tmp_path / "fake_claude"
    fake.write_text(FAKE_CLAUDE, encoding="utf-8")
    fake.chmod(0o755)
    monkeypatch.setenv("AGENT_BRIDGE_HOME", str(tmp_path / "bridge"))
    monkeypatch.setenv("AGENT_BRIDGE_WORKTREE_ROOT", str(tmp_path / "worktrees"))
    monkeypatch.setenv("AGENT_BRIDGE_CLAUDE_BIN", str(fake))
    return make_repo(tmp_path)


def docs_dir(record: dict[str, Any]) -> Path:
    return Path(str(record["worktree"])) / "docs" / "delivery" / str(record["task_id"])


def set_job_status(job_id: str, status: str) -> None:
    path = core.jobs_dir() / job_id / "status.json"
    payload = core.read_json(path, {})
    payload["status"] = status
    payload["finished_at"] = core.now()
    core.write_json(path, payload)


def approve_requirements_and_design(task_id: str, record: dict[str, Any]) -> None:
    docs = docs_dir(record)
    (docs / "requirements.md").write_text("requirements v1\n", encoding="utf-8")
    delivery.record_approval(task_id, "requirements", "确认需求")
    (docs / "design.md").write_text("design v1\n", encoding="utf-8")
    delivery.record_approval(task_id, "design", "确认技术方案")


def test_create_delivery_initializes_manifest_and_approvals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(tmp_path / "task.md", "MGR-A01")
    record = delivery.create_delivery(contract, repo_root=repo)

    docs = docs_dir(record)
    assert (docs / "manifest.toml").is_file()
    assert (docs / "approvals.toml").is_file()

    manifest = tomllib.loads((docs / "manifest.toml").read_text(encoding="utf-8"))
    assert manifest["status"] == "DRAFT"
    assert manifest["release_mode"] == "dry-run"
    assert manifest["bridge_job_ids"] == []
    assert manifest["required_checks"] == [
        "backend",
        "frontend",
        "agent-bridge",
        "delivery-gate",
    ]

    approvals = tomllib.loads((docs / "approvals.toml").read_text(encoding="utf-8"))
    assert approvals.get("event", []) == []

    gates = delivery_docs.gate_states(record["worktree"], "MGR-A01")
    assert {gate: state["status"] for gate, state in gates.items()} == {
        "requirements": "pending",
        "design": "pending",
        "release": "pending",
    }


def test_tl_rejected_without_or_with_forged_approval(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(
        tmp_path / "task.md", "MGR-A02", role="tl", phase="design"
    )
    record = delivery.create_delivery(contract, repo_root=repo)

    with pytest.raises(DeliveryError, match="requirements"):
        delivery.dispatch(contract, repo_root=repo, start=False)

    docs = docs_dir(record)
    (docs / "requirements.md").write_text("requirements v1\n", encoding="utf-8")
    delivery_docs.append_approval_event(
        record["worktree"],
        "MGR-A02",
        gate="requirements",
        action="approved",
        statement="确认需求",
        artifacts=["requirements.md"],
        artifact_sha256=["0" * 64],
    )
    gates = delivery_docs.gate_states(record["worktree"], "MGR-A02")
    assert gates["requirements"]["status"] == "stale"

    with pytest.raises(DeliveryError, match="requirements"):
        delivery.dispatch(contract, repo_root=repo, start=False)


def test_requirements_approval_allows_tl_then_stales(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    pm_contract = write_contract(tmp_path / "pm.md", "MGR-A03")
    record = delivery.create_delivery(pm_contract, repo_root=repo)
    docs = docs_dir(record)
    (docs / "requirements.md").write_text("requirements v1\n", encoding="utf-8")
    delivery.record_approval("MGR-A03", "requirements", "确认需求")

    tl_contract = write_contract(
        tmp_path / "tl.md", "MGR-A03", role="tl", phase="design"
    )
    dispatched = delivery.dispatch(tl_contract, repo_root=repo, start=False)
    manifest = tomllib.loads((docs / "manifest.toml").read_text(encoding="utf-8"))
    assert manifest["status"] == "REQUIREMENTS_APPROVED"
    assert manifest["bridge_job_ids"] == [dispatched["job"]["id"]]
    set_job_status(dispatched["job"]["id"], "SUCCEEDED")

    (docs / "requirements.md").write_text("requirements v2\n", encoding="utf-8")
    gates = delivery_docs.gate_states(record["worktree"], "MGR-A03")
    assert gates["requirements"]["status"] == "stale"
    assert gates["requirements"]["stale"] is True

    with pytest.raises(DeliveryError, match="requirements"):
        delivery.dispatch(tl_contract, repo_root=repo, start=False)


def test_design_approval_allows_dev_then_stales(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(tmp_path / "task.md", "MGR-A04")
    record = delivery.create_delivery(contract, repo_root=repo)
    approve_requirements_and_design("MGR-A04", record)

    dev_contract = write_contract(
        tmp_path / "dev.md",
        "MGR-A04",
        role="dev",
        phase="implementation",
        allowed_paths=["src/"],
    )
    dispatched = delivery.dispatch(dev_contract, repo_root=repo, start=False)
    manifest = tomllib.loads(
        (docs_dir(record) / "manifest.toml").read_text(encoding="utf-8")
    )
    assert manifest["status"] == "IN_DEVELOPMENT"
    set_job_status(dispatched["job"]["id"], "SUCCEEDED")

    (docs_dir(record) / "design.md").write_text("design v2\n", encoding="utf-8")
    with pytest.raises(DeliveryError, match="design"):
        delivery.dispatch(dev_contract, repo_root=repo, start=False)


def test_qa_requires_code_review_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(tmp_path / "task.md", "MGR-A05")
    record = delivery.create_delivery(contract, repo_root=repo)
    approve_requirements_and_design("MGR-A05", record)
    qa_contract = write_contract(
        tmp_path / "qa.md", "MGR-A05", role="qa", phase="qa", allowed_paths=["docs/"]
    )

    with pytest.raises(DeliveryError, match="code-review"):
        delivery.dispatch(qa_contract, repo_root=repo, start=False)

    (docs_dir(record) / "code-review.md").write_text(
        "结论：CHANGES_REQUESTED\n", encoding="utf-8"
    )
    with pytest.raises(DeliveryError, match="PASS"):
        delivery.dispatch(qa_contract, repo_root=repo, start=False)

    (docs_dir(record) / "code-review.md").write_text("结论：PASS\n", encoding="utf-8")
    dispatched = delivery.dispatch(qa_contract, repo_root=repo, start=False)
    manifest = tomllib.loads(
        (docs_dir(record) / "manifest.toml").read_text(encoding="utf-8")
    )
    assert manifest["status"] == "IN_QA"
    assert dispatched["job"]["role"] == "qa"


def test_release_approval_binds_hashes_and_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(tmp_path / "task.md", "MGR-A06")
    record = delivery.create_delivery(contract, repo_root=repo)
    approve_requirements_and_design("MGR-A06", record)
    docs = docs_dir(record)
    (docs / "test-report.md").write_text("tests pass\n", encoding="utf-8")
    (docs / "release.md").write_text("dry-run plan\n", encoding="utf-8")

    with pytest.raises(ApprovalError, match="批准上线"):
        delivery.record_approval("MGR-A06", "release", "确认需求")

    payload = delivery.record_approval("MGR-A06", "release", "批准上线")
    event = payload["event"]
    assert event["commit_sha"] == git(Path(record["worktree"]), "rev-parse", "HEAD")
    assert event["artifacts"] == ["test-report.md", "release.md"]
    assert event["artifact_sha256"] == [
        delivery_docs.sha256_file(docs / "test-report.md"),
        delivery_docs.sha256_file(docs / "release.md"),
    ]
    assert payload["manifest"]["status"] == "RELEASE_APPROVED"
    assert payload["manifest"]["head_sha"] == event["commit_sha"]

    gates = delivery_docs.gate_states(record["worktree"], "MGR-A06")
    assert gates["release"]["status"] == "approved"

    (docs / "test-report.md").write_text("tests changed\n", encoding="utf-8")
    gates = delivery_docs.gate_states(record["worktree"], "MGR-A06")
    assert gates["release"]["status"] == "stale"


def test_release_stales_when_head_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(tmp_path / "task.md", "MGR-A07")
    record = delivery.create_delivery(contract, repo_root=repo)
    approve_requirements_and_design("MGR-A07", record)
    docs = docs_dir(record)
    (docs / "test-report.md").write_text("tests pass\n", encoding="utf-8")
    (docs / "release.md").write_text("dry-run plan\n", encoding="utf-8")
    delivery.record_approval("MGR-A07", "release", "批准上线")
    assert (
        delivery_docs.gate_states(record["worktree"], "MGR-A07")["release"]["status"]
        == "approved"
    )

    worktree = Path(record["worktree"])
    (worktree / "extra.txt").write_text("new commit\n", encoding="utf-8")
    git(worktree, "add", "extra.txt")
    git(worktree, "commit", "-m", "change head")

    gates = delivery_docs.gate_states(record["worktree"], "MGR-A07")
    assert gates["release"]["status"] == "stale"
    assert gates["release"]["stale"] is True


def record_release(task_id: str, record: dict[str, Any]) -> dict[str, Any]:
    docs = docs_dir(record)
    (docs / "test-report.md").write_text("tests pass\n", encoding="utf-8")
    (docs / "release.md").write_text("dry-run plan\n", encoding="utf-8")
    return delivery.record_approval(task_id, "release", "批准上线")


def commit_delivery_metadata(worktree: Path, task_id: str) -> None:
    git(
        worktree,
        "add",
        f"docs/delivery/{task_id}/approvals.toml",
        f"docs/delivery/{task_id}/manifest.toml",
    )
    git(worktree, "commit", "-m", "record release approval")


def test_release_approval_survives_followup_metadata_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(tmp_path / "task.md", "MGR-R01")
    record = delivery.create_delivery(contract, repo_root=repo)
    approve_requirements_and_design("MGR-R01", record)
    record_release("MGR-R01", record)

    worktree = Path(record["worktree"])
    commit_delivery_metadata(worktree, "MGR-R01")
    gates = delivery_docs.gate_states(worktree, "MGR-R01")
    assert gates["release"]["status"] == "approved"
    assert gates["release"]["stale"] is False


def test_release_approval_stales_after_code_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(tmp_path / "task.md", "MGR-R02")
    record = delivery.create_delivery(contract, repo_root=repo)
    approve_requirements_and_design("MGR-R02", record)
    record_release("MGR-R02", record)

    worktree = Path(record["worktree"])
    commit_delivery_metadata(worktree, "MGR-R02")
    (worktree / "src").mkdir()
    (worktree / "src" / "app.py").write_text("print('x')\n", encoding="utf-8")
    git(worktree, "add", "src/app.py")
    git(worktree, "commit", "-m", "add code after approval")

    gates = delivery_docs.gate_states(worktree, "MGR-R02")
    assert gates["release"]["status"] == "stale"
    assert gates["release"]["stale"] is True


def test_release_approval_rejects_adjacent_non_metadata_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(tmp_path / "task.md", "MGR-R03")
    record = delivery.create_delivery(contract, repo_root=repo)
    approve_requirements_and_design("MGR-R03", record)
    record_release("MGR-R03", record)

    worktree = Path(record["worktree"])
    (worktree / "src").mkdir()
    (worktree / "src" / "app.py").write_text("print('adjacent')\n", encoding="utf-8")
    git(worktree, "add", "src/app.py")
    git(worktree, "commit", "-m", "adjacent code commit")

    gates = delivery_docs.gate_states(worktree, "MGR-R03")
    assert gates["release"]["status"] == "stale"
    assert gates["release"]["stale"] is True


def test_release_approval_stales_when_head_not_adjacent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(tmp_path / "task.md", "MGR-R04")
    record = delivery.create_delivery(contract, repo_root=repo)
    approve_requirements_and_design("MGR-R04", record)
    record_release("MGR-R04", record)

    worktree = Path(record["worktree"])
    commit_delivery_metadata(worktree, "MGR-R04")
    manifest = docs_dir(record) / "manifest.toml"
    manifest.write_text(
        manifest.read_text(encoding="utf-8") + "\n# second followup\n",
        encoding="utf-8",
    )
    git(worktree, "add", "docs/delivery/MGR-R04/manifest.toml")
    git(worktree, "commit", "-m", "second metadata commit")

    gates = delivery_docs.gate_states(worktree, "MGR-R04")
    assert gates["release"]["status"] == "stale"
    assert gates["release"]["stale"] is True


def test_close_delivery_requires_no_active_job_and_frees_quota(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract_a = write_contract(
        tmp_path / "a.md", "MGR-A08", allowed_paths=["srcA/"]
    )
    record_a = delivery.create_delivery(contract_a, repo_root=repo)
    pm_dispatch = write_contract(
        tmp_path / "a-pm.md",
        "MGR-A08",
        role="pm",
        phase="requirements",
        allowed_paths=["srcA/"],
    )
    dispatched = delivery.dispatch(pm_dispatch, repo_root=repo, start=False)

    with pytest.raises(DeliveryError, match="未结束的 job"):
        delivery.close_delivery("MGR-A08", "完成")

    set_job_status(dispatched["job"]["id"], "SUCCEEDED")
    payload = delivery.close_delivery("MGR-A08", "完成")
    assert payload["delivery"]["status"] == "CLOSED"
    assert payload["manifest"]["status"] == "CLOSED"
    assert record_a["task_id"] == "MGR-A08"
    assert "MGR-A08" not in {
        item["task_id"] for item in delivery.active_deliveries()
    }

    contract_b = write_contract(
        tmp_path / "b.md", "MGR-A09", allowed_paths=["srcB/"]
    )
    delivery.create_delivery(contract_b, repo_root=repo)
    contract_c = write_contract(
        tmp_path / "c.md", "MGR-A10", allowed_paths=["srcC/"]
    )
    delivery.create_delivery(contract_c, repo_root=repo)

    contract_d = write_contract(
        tmp_path / "d.md", "MGR-A11", allowed_paths=["srcD/"]
    )
    with pytest.raises(ConcurrencyLimitError):
        delivery.create_delivery(contract_d, repo_root=repo)

    delivery.close_delivery("MGR-A09", "释放配额")
    delivery.create_delivery(contract_d, repo_root=repo)


def test_legacy_delivery_status_initializes_without_forging_approvals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    worktree = tmp_path / "legacy-worktree"
    worktree.mkdir()
    record = {
        "task_id": "MGR-OLD",
        "job_ids": ["TASK-OLD-1"],
        "status": "ACTIVE",
        "repo_root": str(repo),
        "worktree": str(worktree),
        "branch": "task/MGR-OLD",
        "base_sha": git(repo, "rev-parse", "main"),
        "created_at": core.now(),
        "updated_at": core.now(),
    }
    core.write_json(delivery.delivery_path("MGR-OLD"), record)

    status = delivery.delivery_status("MGR-OLD")
    assert status["task_id"] == "MGR-OLD"
    assert status["job_ids"] == ["TASK-OLD-1"]
    assert status["manifest_status"] == "DRAFT"
    assert status["last_job_id"] is None
    assert status["stale"] is False
    assert {gate: state["status"] for gate, state in status["gates"].items()} == {
        "requirements": "pending",
        "design": "pending",
        "release": "pending",
    }

    docs = worktree / "docs" / "delivery" / "MGR-OLD"
    assert (docs / "manifest.toml").is_file()
    approvals = tomllib.loads((docs / "approvals.toml").read_text(encoding="utf-8"))
    assert approvals.get("event", []) == []


def test_cli_record_approval_and_close_delivery(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(tmp_path / "task.md", "MGR-A12")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "bridge.py",
            "create-delivery",
            "--task-file",
            str(contract),
            "--repo-root",
            str(repo),
            "--json",
        ],
    )
    assert bridge.main() == 0
    capsys.readouterr()
    record = delivery.get_delivery("MGR-A12")
    (docs_dir(record) / "requirements.md").write_text("requirements\n", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "bridge.py",
            "record-approval",
            "MGR-A12",
            "--gate",
            "requirements",
            "--statement",
            "确认需求",
            "--json",
        ],
    )
    assert bridge.main() == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["manifest"]["status"] == "REQUIREMENTS_APPROVED"
    assert payload["event"]["gate"] == "requirements"

    monkeypatch.setattr(
        sys, "argv", ["bridge.py", "delivery-status", "MGR-A12", "--json"]
    )
    assert bridge.main() == 0
    reported = json.loads(capsys.readouterr().out)
    assert reported["manifest_status"] == "REQUIREMENTS_APPROVED"
    assert reported["gates"]["requirements"]["status"] == "approved"
    assert reported["stale"] is False

    monkeypatch.setattr(
        sys,
        "argv",
        ["bridge.py", "close-delivery", "MGR-A12", "--reason", "交付完成", "--json"],
    )
    assert bridge.main() == 0
    closed = json.loads(capsys.readouterr().out)
    assert closed["delivery"]["status"] == "CLOSED"
    assert closed["manifest"]["status"] == "CLOSED"
