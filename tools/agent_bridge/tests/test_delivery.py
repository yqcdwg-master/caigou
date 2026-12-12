from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest
from agent_bridge import bridge, core, delivery, runner
from agent_bridge.contract import parse_contract_text
from agent_bridge.errors import (
    ConcurrencyLimitError,
    ContractError,
    DeliveryError,
    PathOverlapError,
    WorktreeError,
)


FAKE_CLAUDE = """#!/usr/bin/env python3
import json
import sys

prompt = sys.stdin.read()
print(json.dumps({"type": "system", "subtype": "init", "session_id": "fake"}), flush=True)
print(json.dumps({
    "type": "result",
    "subtype": "success",
    "is_error": False,
    "duration_ms": 5,
    "num_turns": 1,
    "result": "fake result: " + prompt.strip(),
    "session_id": "fake",
    "total_cost_usd": 0.0,
}), flush=True)
"""

TIMEOUT_CLAUDE = """#!/usr/bin/env python3
import json
import sys
import time

sys.stdin.read()
print(json.dumps({"type": "system", "subtype": "init"}), flush=True)
time.sleep(60)
"""


def contract_text(
    task_id: str,
    *,
    role: str = "dev",
    allowed_paths: list[str] | None = None,
    timeout_seconds: int = 60,
    phase: str = "implementation",
    base_branch: str = "main",
) -> str:
    paths = allowed_paths if allowed_paths is not None else ["docs/delivery/"]
    allowed = ", ".join(f'"{item}"' for item in paths)
    metadata = (
        f'task_id = "{task_id}"\n'
        'spec = "MGR"\n'
        f'role = "{role}"\n'
        f'phase = "{phase}"\n'
        f'base_branch = "{base_branch}"\n'
        f"allowed_paths = [{allowed}]\n"
        "forbidden_paths = []\n"
        "depends_on = []\n"
        'allowed_tools = ["Read", "Write", "Edit", "Glob", "Grep"]\n'
        f"timeout_seconds = {timeout_seconds}\n"
        "verification = []\n"
    )
    return f"<!--\n{metadata}-->\n\n## 背景\n"


def write_contract(path: Path, task_id: str, **kwargs: object) -> Path:
    path.write_text(contract_text(task_id, **kwargs), encoding="utf-8")
    return path


def seed_design_approval(repo: Path, contract: Path, task_id: str) -> dict:
    """MGR-03 起 Dev 分派需要有效 design 审批；为 MGR-02 用例预置该状态。"""
    delivery.create_delivery(contract, repo_root=repo)
    return seed_existing_delivery(task_id)


def seed_existing_delivery(task_id: str) -> dict:
    record = delivery.get_delivery(task_id)
    docs = Path(record["worktree"]) / "docs" / "delivery" / task_id
    (docs / "requirements.md").write_text("requirements\n", encoding="utf-8")
    delivery.record_approval(task_id, "requirements", "确认需求")
    (docs / "design.md").write_text("design\n", encoding="utf-8")
    delivery.record_approval(task_id, "design", "确认技术方案")
    (docs / "code-review.md").write_text("结论：PASS\n", encoding="utf-8")
    return record


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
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


def prepare(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, script: str = FAKE_CLAUDE) -> Path:
    fake = tmp_path / "fake_claude"
    fake.write_text(script, encoding="utf-8")
    fake.chmod(0o755)
    monkeypatch.setenv("AGENT_BRIDGE_HOME", str(tmp_path / "bridge"))
    monkeypatch.setenv("AGENT_BRIDGE_WORKTREE_ROOT", str(tmp_path / "worktrees"))
    monkeypatch.setenv("AGENT_BRIDGE_CLAUDE_BIN", str(fake))
    return make_repo(tmp_path)


def test_parse_contract_validates_fields() -> None:
    data = parse_contract_text(
        contract_text("MGR-T01", allowed_paths=["src/", "docs/a.md"])
    )
    assert data["task_id"] == "MGR-T01"
    assert data["role"] == "dev"
    assert data["allowed_paths"] == ["src/", "docs/a.md"]

    with pytest.raises(ContractError, match="role"):
        parse_contract_text(contract_text("MGR-T02", role="owner"))
    with pytest.raises(ContractError, match="timeout_seconds"):
        parse_contract_text(contract_text("MGR-T03", timeout_seconds=0))
    with pytest.raises(ContractError, match="timeout_seconds"):
        parse_contract_text(contract_text("MGR-T04", timeout_seconds=-5))
    with pytest.raises(ContractError, match="相对路径"):
        parse_contract_text(contract_text("MGR-T06", allowed_paths=["/etc/passwd"]))

    missing = contract_text("MGR-T05").replace('spec = "MGR"\n', "")
    with pytest.raises(ContractError, match="缺少必填字段"):
        parse_contract_text(missing)


def test_paths_overlap_handles_directories_and_files() -> None:
    assert delivery.paths_overlap(["apps/web/"], ["apps/web/src/main.py"])
    assert delivery.paths_overlap(["a/"], ["a"])
    assert delivery.paths_overlap(["a/"], ["a/b/"])
    assert not delivery.paths_overlap(["a/x.py"], ["a/y.py"])
    assert not delivery.paths_overlap(["docs/"], ["src/"])
    assert not delivery.paths_overlap([], ["src/"])


def test_dispatch_creates_worktree_and_reuses_for_next_role(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(tmp_path / "task.md", "MGR-T01", allowed_paths=["src/"])
    seed_design_approval(repo, contract, "MGR-T01")

    first = delivery.dispatch(contract, repo_root=repo, start=False)
    record = first["delivery"]
    worktree_path = Path(record["worktree"])
    assert worktree_path.is_dir()
    assert record["branch"] == "task/MGR-T01"
    assert record["base_sha"] == git(repo, "rev-parse", "main")
    assert git(worktree_path, "rev-parse", "--abbrev-ref", "HEAD") == "task/MGR-T01"
    assert len(record["job_ids"]) == 1

    job = first["job"]
    assert job["role"] == "dev"
    assert job["delivery_id"] == "MGR-T01"
    assert job["worktree"] == str(worktree_path)
    assert job["branch"] == "task/MGR-T01"
    assert job["base_sha"] == record["base_sha"]

    set_job_status(job["id"], "SUCCEEDED")
    write_contract(contract, "MGR-T01", role="tl", allowed_paths=["docs/"])
    second = delivery.dispatch(contract, repo_root=repo, start=False)
    assert second["delivery"]["worktree"] == str(worktree_path)
    assert len(second["delivery"]["job_ids"]) == 2
    assert second["job"]["role"] == "tl"
    assert second["job"]["worktree"] == str(worktree_path)


def test_third_active_delivery_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    for index in (1, 2):
        contract = write_contract(
            tmp_path / f"task{index}.md",
            f"MGR-T{index:02d}",
            allowed_paths=[f"src{index}/"],
        )
        seed_design_approval(repo, contract, f"MGR-T{index:02d}")
        delivery.dispatch(contract, repo_root=repo, start=False)

    third = write_contract(tmp_path / "task3.md", "MGR-T03", allowed_paths=["src3/"])
    with pytest.raises(ConcurrencyLimitError):
        delivery.dispatch(third, repo_root=repo, start=False)


def test_overlapping_allowed_paths_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    first = write_contract(tmp_path / "task1.md", "MGR-T01", allowed_paths=["src/"])
    seed_design_approval(repo, first, "MGR-T01")
    delivery.dispatch(first, repo_root=repo, start=False)

    conflicting = write_contract(
        tmp_path / "task2.md", "MGR-T02", allowed_paths=["src/app.py"]
    )
    with pytest.raises(PathOverlapError):
        delivery.dispatch(conflicting, repo_root=repo, start=False)

    disjoint = write_contract(tmp_path / "task3.md", "MGR-T03", allowed_paths=["docs/"])
    seed_design_approval(repo, disjoint, "MGR-T03")
    delivery.dispatch(disjoint, repo_root=repo, start=False)


def test_succeeded_job_still_occupies_quota(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    first = write_contract(tmp_path / "task1.md", "MGR-T01", allowed_paths=["src1/"])
    seed_design_approval(repo, first, "MGR-T01")
    dispatched = delivery.dispatch(first, repo_root=repo, start=False)

    status = runner.run_job(dispatched["job"]["id"])
    assert status["status"] == "SUCCEEDED"
    assert delivery.get_delivery("MGR-T01")["status"] == "ACTIVE"

    second = write_contract(tmp_path / "task2.md", "MGR-T02", allowed_paths=["src2/"])
    seed_design_approval(repo, second, "MGR-T02")
    delivery.dispatch(second, repo_root=repo, start=False)

    third = write_contract(tmp_path / "task3.md", "MGR-T03", allowed_paths=["src3/"])
    with pytest.raises(ConcurrencyLimitError):
        delivery.dispatch(third, repo_root=repo, start=False)


def test_timeout_terminates_process_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch, script=TIMEOUT_CLAUDE)
    contract = write_contract(
        tmp_path / "task.md",
        "MGR-T01",
        allowed_paths=["src/"],
        timeout_seconds=1,
    )
    seed_design_approval(repo, contract, "MGR-T01")
    dispatched = delivery.dispatch(contract, repo_root=repo, start=False)

    started = time.monotonic()
    status = runner.run_job(dispatched["job"]["id"])
    elapsed = time.monotonic() - started

    assert status["status"] == "TIMED_OUT"
    assert elapsed < 20
    refreshed = core.get_status(dispatched["job"]["id"])
    assert refreshed["status"] == "TIMED_OUT"
    pid = refreshed.get("claude_pid")
    assert pid
    assert not core._pid_alive(int(pid))


def test_create_delivery_does_not_overwrite_existing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(tmp_path / "task.md", "MGR-T01", allowed_paths=["src/"])

    record = delivery.create_delivery(contract, repo_root=repo)
    assert Path(record["worktree"]).is_dir()
    with pytest.raises(DeliveryError):
        delivery.create_delivery(contract, repo_root=repo)


def test_mismatched_worktree_record_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(tmp_path / "task.md", "MGR-T01", allowed_paths=["src/"])
    record = delivery.create_delivery(contract, repo_root=repo)

    record["branch"] = "task/OTHER"
    core.write_json(delivery.delivery_path("MGR-T01"), record)
    with pytest.raises(WorktreeError):
        delivery.dispatch(contract, repo_root=repo, start=False)


def test_missing_base_branch_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(
        tmp_path / "task.md",
        "MGR-T01",
        allowed_paths=["src/"],
        base_branch="missing",
    )
    with pytest.raises(WorktreeError):
        delivery.dispatch(contract, repo_root=repo, start=False)


def set_job_status(job_id: str, status: str) -> None:
    path = core.jobs_dir() / job_id / "status.json"
    payload = core.read_json(path, {})
    payload["status"] = status
    payload["finished_at"] = core.now()
    core.write_json(path, payload)


def test_dispatch_rejected_while_previous_job_active(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(tmp_path / "task.md", "MGR-T01", allowed_paths=["src/"])
    seed_design_approval(repo, contract, "MGR-T01")
    first = delivery.dispatch(contract, repo_root=repo, start=False)
    first_job = first["job"]["id"]
    raw = core.read_json(core.jobs_dir() / first_job / "status.json", {})
    assert raw["status"] == "QUEUED"

    write_contract(contract, "MGR-T01", role="tl", allowed_paths=["src/"])
    with pytest.raises(DeliveryError, match="未结束的 job"):
        delivery.dispatch(contract, repo_root=repo, start=False)

    set_job_status(first_job, "SUCCEEDED")
    second = delivery.dispatch(contract, repo_root=repo, start=False)
    assert len(second["delivery"]["job_ids"]) == 2

    write_contract(contract, "MGR-T01", role="qa", allowed_paths=["src/"])
    with pytest.raises(DeliveryError, match="未结束的 job"):
        delivery.dispatch(contract, repo_root=repo, start=False)

    set_job_status(second["job"]["id"], "CANCELLED")
    third = delivery.dispatch(contract, repo_root=repo, start=False)
    assert len(third["delivery"]["job_ids"]) == 3


def test_cli_create_dispatch_and_delivery_status(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo = prepare(tmp_path, monkeypatch)
    contract = write_contract(tmp_path / "task.md", "MGR-T01", allowed_paths=["src/"])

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
    created = json.loads(capsys.readouterr().out)
    assert created["task_id"] == "MGR-T01"
    seed_existing_delivery("MGR-T01")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "bridge.py",
            "dispatch",
            "--task-file",
            str(contract),
            "--repo-root",
            str(repo),
            "--json",
        ],
    )
    assert bridge.main() == 0
    dispatched = json.loads(capsys.readouterr().out)
    assert dispatched["delivery"]["task_id"] == "MGR-T01"
    assert dispatched["job"]["delivery_id"] == "MGR-T01"
    core.wait_until_terminal(dispatched["job"]["id"], timeout_seconds=20, interval_seconds=0.1)

    monkeypatch.setattr(
        sys,
        "argv",
        ["bridge.py", "delivery-status", "MGR-T01", "--json"],
    )
    assert bridge.main() == 0
    reported = json.loads(capsys.readouterr().out)
    assert reported["task_id"] == "MGR-T01"
    assert len(reported["job_ids"]) == 1
