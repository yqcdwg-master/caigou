from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from agent_bridge import (
    core,
    delivery,
    delivery_docs,
    delivery_gate,
    diagnostics,
    mcp_server,
    protection,
    publish,
)
from agent_bridge.errors import DeliveryError


REPO_ROOT = Path(__file__).resolve().parents[3]
EXPECTED_CHECKS = ("backend", "frontend", "agent-bridge", "delivery-gate")

FAKE_CLAUDE = """#!/usr/bin/env python3
import json
import sys

if "--version" in sys.argv:
    print("fake-claude 1.0")
    sys.exit(0)
sys.stdin.read()
print(json.dumps({"type": "result", "subtype": "success", "is_error": False,
                  "result": "ok", "session_id": "fake"}), flush=True)
"""

FAKE_CODEX = """#!/usr/bin/env python3
import os
import sys

args = sys.argv[1:]
if args[:2] == ["mcp", "list"]:
    print(os.environ.get("FAKE_CODEX_LIST", "agent_bridge  python  mcp_server.py"))
sys.exit(0)
"""

FAKE_GH = """#!/usr/bin/env python3
import json
import os
import sys

state_path = os.environ["FAKE_GH_STATE"]


def load():
    try:
        with open(state_path, encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return {}


def save(state):
    with open(state_path, "w", encoding="utf-8") as handle:
        json.dump(state, handle)


state = load()
args = sys.argv[1:]
state.setdefault("calls", []).append(args)
save(state)

if args[:2] == ["auth", "status"]:
    print("Logged in to example.test")
    sys.exit(0)

if args[:2] == ["pr", "view"]:
    pr = state.get("pr")
    if not pr:
        print("no pull requests found", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(pr))
    sys.exit(0)

if args[:2] == ["pr", "merge"]:
    if state.get("merge_fail"):
        print("merge failed", file=sys.stderr)
        sys.exit(1)
    state["merged"] = True
    save(state)
    print("merged")
    sys.exit(0)

if args[:1] == ["api"]:
    payload = None
    if "--input" in args and args[args.index("--input") + 1] == "-":
        raw = sys.stdin.read()
        if raw.strip():
            payload = json.loads(raw)
    state.setdefault("api_calls", []).append({"args": args, "payload": payload})
    save(state)
    if state.get("api_fail"):
        print("api failed", file=sys.stderr)
        sys.exit(1)
    print(json.dumps({"configured": True}))
    sys.exit(0)

print("unexpected gh invocation: " + " ".join(args), file=sys.stderr)
sys.exit(1)
"""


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


def prepare(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    fake_claude = tmp_path / "fake_claude"
    fake_claude.write_text(FAKE_CLAUDE, encoding="utf-8")
    fake_claude.chmod(0o755)
    fake_gh = tmp_path / "fake_gh"
    fake_gh.write_text(FAKE_GH, encoding="utf-8")
    fake_gh.chmod(0o755)
    fake_codex = tmp_path / "fake_codex"
    fake_codex.write_text(FAKE_CODEX, encoding="utf-8")
    fake_codex.chmod(0o755)
    state = tmp_path / "gh-state.json"
    monkeypatch.setenv("AGENT_BRIDGE_HOME", str(tmp_path / "bridge"))
    monkeypatch.setenv("AGENT_BRIDGE_WORKTREE_ROOT", str(tmp_path / "worktrees"))
    monkeypatch.setenv("AGENT_BRIDGE_CLAUDE_BIN", str(fake_claude))
    monkeypatch.setenv("AGENT_BRIDGE_GH_BIN", str(fake_gh))
    monkeypatch.setenv("AGENT_BRIDGE_CODEX_BIN", str(fake_codex))
    monkeypatch.setenv("FAKE_GH_STATE", str(state))
    return make_repo(tmp_path), state


def contract_text(task_id: str, verification: list[str] | None = None) -> str:
    commands = verification or []
    rendered = ", ".join(json.dumps(item, ensure_ascii=False) for item in commands)
    metadata = (
        f'task_id = "{task_id}"\n'
        'spec = "MGR"\n'
        'role = "dev"\n'
        'phase = "implementation"\n'
        'base_branch = "main"\n'
        'allowed_paths = ["tools/"]\n'
        "forbidden_paths = []\n"
        "depends_on = []\n"
        'allowed_tools = ["Read", "Write", "Edit", "Glob", "Grep"]\n'
        "timeout_seconds = 60\n"
        f"verification = [{rendered}]\n"
    )
    return f"<!--\n{metadata}-->\n\n## 背景\n"


def seed_delivery(
    repo: Path,
    task_id: str,
    *,
    verification: list[str] | None = None,
) -> tuple[Path, str]:
    """写入契约与交付产物并提交，返回交付目录和 HEAD。"""
    tasks_dir = repo / "docs" / "tasks"
    tasks_dir.mkdir(parents=True)
    (tasks_dir / f"{task_id}-slug.md").write_text(
        contract_text(task_id, verification), encoding="utf-8"
    )
    docs = repo / "docs" / "delivery" / task_id
    docs.mkdir(parents=True)
    for name in (
        "requirements.md",
        "design.md",
        "implementation.md",
        "code-review.md",
        "test-report.md",
        "release.md",
    ):
        (docs / name).write_text(f"{name}\n", encoding="utf-8")
    git(repo, "checkout", "-b", f"task/{task_id}")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", f"seed {task_id}")
    return docs, git(repo, "rev-parse", "HEAD")


def write_manifest_and_approvals(
    repo: Path,
    task_id: str,
    head: str,
    *,
    release_mode: str = "dry-run",
    required_checks: list[str] | None = None,
    release_action: str = "approved",
    status: str = "RELEASE_APPROVED",
    quality_gates: dict[str, str] | None = None,
    release_commit: str | None = None,
) -> None:
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "task_id": task_id,
        "title": task_id,
        "spec": "MGR",
        "status": status,
        "branch": f"task/{task_id}",
        "base_branch": "main",
        "pr_number": 1,
        "pr_url": "https://example.test/pull/1",
        "head_sha": head,
        "merged_commit": "",
        "release_mode": release_mode,
        "created_at": "2026-12-12",
        "updated_at": "2026-12-12",
        "bridge_job_ids": [],
        "required_checks": required_checks or list(EXPECTED_CHECKS),
        "artifacts": dict(delivery_docs.ARTIFACT_FIELDS),
        "quality_gates": quality_gates
        or {
            "code_review": "passed",
            "tests": "passed",
            "delivery_gate": "passed",
        },
    }
    delivery_docs.save_manifest(repo, task_id, manifest)
    for gate, artifacts in (
        ("requirements", ["requirements.md"]),
        ("design", ["design.md"]),
        ("release", ["test-report.md", "release.md"]),
    ):
        action = release_action if gate == "release" else "approved"
        hashes = [
            delivery_docs.sha256_file(repo / "docs" / "delivery" / task_id / name)
            for name in artifacts
        ]
        delivery_docs.append_approval_event(
            repo,
            task_id,
            gate=gate,
            action=action,
            statement="" if action != "approved" else gate,
            artifacts=artifacts,
            artifact_sha256=hashes,
            commit_sha=(
                (release_commit if release_commit is not None else head)
                if gate == "release" and action == "approved"
                else ""
            ),
            reason="" if action == "approved" else "撤销",
        )


def commit_all(repo: Path, message: str) -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def register_delivery(repo: Path, task_id: str, head: str) -> None:
    delivery.save_delivery(
        {
            "task_id": task_id,
            "job_ids": [],
            "status": "ACTIVE",
            "repo_root": str(repo),
            "worktree": str(repo),
            "branch": f"task/{task_id}",
            "base_sha": head,
            "created_at": core.now(),
            "updated_at": core.now(),
        }
    )


def gate_check(payload: dict[str, Any], name: str) -> dict[str, Any]:
    for entry in payload["checks"]:
        if entry["name"] == name:
            return entry
    raise AssertionError(f"未找到检查项: {name}")


# ---------------------------------------------------------------------------
# workflow 静态检查
# ---------------------------------------------------------------------------


def _workflow(name: str) -> str:
    return (REPO_ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")


def test_workflow_check_names_are_static() -> None:
    backend = _workflow("backend.yml")
    frontend = _workflow("frontend.yml")
    bridge = _workflow("agent-bridge.yml")
    gate = _workflow("delivery-gate.yml")

    assert re.search(r"^\s{4}name: backend$", backend, re.MULTILINE)
    assert "quality-and-migrations" not in backend
    assert re.search(r"^\s{4}name: frontend$", frontend, re.MULTILINE)
    assert "lint-typecheck-test-build" not in frontend
    assert re.search(r"^\s{4}name: agent-bridge$", bridge, re.MULTILINE)
    assert re.search(r"^\s{4}name: delivery-gate$", gate, re.MULTILINE)
    # release_binding_valid 比较 H1->H2，CI 必须取完整历史。
    assert re.search(r"^\s+fetch-depth: 0$", gate, re.MULTILINE)
    combined = backend + frontend + bridge + gate
    for check in EXPECTED_CHECKS:
        assert f"name: {check}" in combined


# ---------------------------------------------------------------------------
# delivery-gate
# ---------------------------------------------------------------------------


def test_delivery_gate_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, _state = prepare(tmp_path, monkeypatch)
    task_id = "MGR-G01"
    _docs, head = seed_delivery(repo, task_id)
    write_manifest_and_approvals(repo, task_id, head)

    payload = delivery_gate.delivery_gate(task_id, head, repo_root=repo)

    assert payload["ok"] is True, payload["errors"]
    assert payload["release_mode"] == "dry-run"
    assert payload["head_sha"] == head
    assert gate_check(payload, "contract")["ok"] is True
    assert gate_check(payload, "required_checks")["ok"] is True


def test_delivery_gate_missing_contract(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _state = prepare(tmp_path, monkeypatch)
    task_id = "MGR-G02"
    _docs, head = seed_delivery(repo, task_id)
    write_manifest_and_approvals(repo, task_id, head)
    (repo / "docs" / "tasks" / f"{task_id}-slug.md").unlink()

    payload = delivery_gate.delivery_gate(task_id, head, repo_root=repo)

    assert payload["ok"] is False
    assert gate_check(payload, "contract")["ok"] is False


def test_delivery_gate_missing_material(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _state = prepare(tmp_path, monkeypatch)
    task_id = "MGR-G03"
    docs, head = seed_delivery(repo, task_id)
    write_manifest_and_approvals(repo, task_id, head)
    (docs / "implementation.md").unlink()

    payload = delivery_gate.delivery_gate(task_id, head, repo_root=repo)

    assert payload["ok"] is False
    assert gate_check(payload, "material:implementation.md")["ok"] is False


def test_delivery_gate_release_stale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _state = prepare(tmp_path, monkeypatch)
    task_id = "MGR-G04"
    docs, head = seed_delivery(repo, task_id)
    write_manifest_and_approvals(repo, task_id, head)
    (docs / "test-report.md").write_text("changed after approval\n", encoding="utf-8")

    payload = delivery_gate.delivery_gate(task_id, head, repo_root=repo)

    assert payload["ok"] is False
    assert gate_check(payload, "gate:release")["ok"] is False


def test_delivery_gate_head_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _state = prepare(tmp_path, monkeypatch)
    task_id = "MGR-G05"
    _docs, head = seed_delivery(repo, task_id)
    write_manifest_and_approvals(repo, task_id, head)

    payload = delivery_gate.delivery_gate(task_id, "0" * 40, repo_root=repo)

    assert payload["ok"] is False
    # release 事件仍与 manifest.head_sha 一致，但 head 与审批提交不相邻。
    assert gate_check(payload, "release:commit")["ok"] is True
    assert gate_check(payload, "manifest:head")["ok"] is False


def test_delivery_gate_rejects_non_dry_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _state = prepare(tmp_path, monkeypatch)
    task_id = "MGR-G06"
    _docs, head = seed_delivery(repo, task_id)
    write_manifest_and_approvals(repo, task_id, head, release_mode="production")

    payload = delivery_gate.delivery_gate(task_id, head, repo_root=repo)

    assert payload["ok"] is False
    assert gate_check(payload, "release_mode")["ok"] is False


def test_delivery_gate_rejects_required_checks_misconfig(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _state = prepare(tmp_path, monkeypatch)
    task_id = "MGR-G07"
    _docs, head = seed_delivery(repo, task_id)
    write_manifest_and_approvals(repo, task_id, head, required_checks=["backend"])

    payload = delivery_gate.delivery_gate(task_id, head, repo_root=repo)

    assert payload["ok"] is False
    assert gate_check(payload, "required_checks")["ok"] is False


def test_delivery_gate_accepts_adjacent_metadata_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """H1 审批后仅提交 approvals.toml/manifest.toml 形成 H2 时通过。"""
    repo, _state = prepare(tmp_path, monkeypatch)
    task_id = "MGR-G08"
    _docs, h1 = seed_delivery(repo, task_id)
    write_manifest_and_approvals(repo, task_id, h1)
    h2 = commit_all(repo, "chore: record release approval")

    assert h2 != h1
    payload = delivery_gate.delivery_gate(task_id, h2, repo_root=repo)

    assert payload["ok"] is True, payload["errors"]
    assert gate_check(payload, "release:commit")["ok"] is True
    assert gate_check(payload, "manifest:head")["ok"] is True


def test_delivery_gate_rejects_metadata_commit_with_code_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _state = prepare(tmp_path, monkeypatch)
    task_id = "MGR-G09"
    docs, h1 = seed_delivery(repo, task_id)
    write_manifest_and_approvals(repo, task_id, h1)
    (docs / "test-report.md").write_text("changed after approval\n", encoding="utf-8")
    h2 = commit_all(repo, "chore: approval plus test report change")

    payload = delivery_gate.delivery_gate(task_id, h2, repo_root=repo)

    assert payload["ok"] is False
    assert gate_check(payload, "gate:release")["ok"] is False
    assert gate_check(payload, "manifest:head")["ok"] is False


def test_delivery_gate_rejects_non_adjacent_head(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _state = prepare(tmp_path, monkeypatch)
    task_id = "MGR-G10"
    docs, h1 = seed_delivery(repo, task_id)
    write_manifest_and_approvals(repo, task_id, h1)
    commit_all(repo, "chore: record release approval")
    manifest = (docs / "manifest.toml").read_text(encoding="utf-8")
    (docs / "manifest.toml").write_text(manifest + "# later note\n", encoding="utf-8")
    h3 = commit_all(repo, "chore: second metadata commit")

    payload = delivery_gate.delivery_gate(task_id, h3, repo_root=repo)

    assert payload["ok"] is False
    assert gate_check(payload, "manifest:head")["ok"] is False


def test_delivery_gate_rejects_wrong_manifest_status(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _state = prepare(tmp_path, monkeypatch)
    task_id = "MGR-G11"
    _docs, head = seed_delivery(repo, task_id)
    write_manifest_and_approvals(repo, task_id, head, status="IN_QA")

    payload = delivery_gate.delivery_gate(task_id, head, repo_root=repo)

    assert payload["ok"] is False
    assert gate_check(payload, "manifest:status")["ok"] is False


def test_delivery_gate_accepts_merged_manifest_reuse(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """合并后 manifest.head_sha 前移到 H2 时，内部复用仍按 H1->H2 校验。"""
    repo, _state = prepare(tmp_path, monkeypatch)
    task_id = "MGR-G14"
    _docs, h1 = seed_delivery(repo, task_id)
    write_manifest_and_approvals(repo, task_id, h1)
    h2 = commit_all(repo, "chore: record release approval")
    manifest = delivery_docs.load_manifest(repo, task_id)
    manifest["head_sha"] = h2
    manifest["status"] = "MERGED"
    delivery_docs.save_manifest(repo, task_id, manifest)

    payload = delivery_gate.delivery_gate(task_id, h2, repo_root=repo)

    assert payload["ok"] is True, payload["errors"]
    assert gate_check(payload, "manifest:status")["ok"] is True
    assert gate_check(payload, "release:commit")["ok"] is True


def test_delivery_gate_rejects_unpassed_quality_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _state = prepare(tmp_path, monkeypatch)
    task_id = "MGR-G12"
    _docs, head = seed_delivery(repo, task_id)
    write_manifest_and_approvals(
        repo,
        task_id,
        head,
        quality_gates={
            "code_review": "passed",
            "tests": "pending",
            "delivery_gate": "passed",
        },
    )

    payload = delivery_gate.delivery_gate(task_id, head, repo_root=repo)

    assert payload["ok"] is False
    assert gate_check(payload, "quality_gate:tests")["ok"] is False
    assert gate_check(payload, "quality_gate:code_review")["ok"] is True


def test_delivery_gate_rejects_release_commit_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _state = prepare(tmp_path, monkeypatch)
    task_id = "MGR-G13"
    _docs, head = seed_delivery(repo, task_id)
    write_manifest_and_approvals(repo, task_id, head, release_commit="f" * 40)

    payload = delivery_gate.delivery_gate(task_id, head, repo_root=repo)

    assert payload["ok"] is False
    assert gate_check(payload, "release:commit")["ok"] is False


# ---------------------------------------------------------------------------
# run-release-check
# ---------------------------------------------------------------------------


def _ready_pr(state_path: Path, head: str, branch: str, **overrides: Any) -> None:
    pr: dict[str, Any] = {
        "number": 1,
        "url": "https://example.test/pull/1",
        "headRefOid": head,
        "headRefName": branch,
        "baseRefName": "main",
        "isDraft": False,
        "state": "OPEN",
        "mergeable": "MERGEABLE",
        "statusCheckRollup": [
            {"name": name, "conclusion": "SUCCESS", "status": "COMPLETED"}
            for name in EXPECTED_CHECKS
        ],
        "mergeCommit": None,
    }
    pr.update(overrides)
    state_path.write_text(json.dumps({"pr": pr}), encoding="utf-8")


def _seed_release_delivery(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    task_id: str,
    *,
    verification: list[str] | None = None,
) -> tuple[Path, Path, str]:
    repo, state = prepare(tmp_path, monkeypatch)
    _docs, head = seed_delivery(repo, task_id, verification=verification)
    write_manifest_and_approvals(repo, task_id, head)
    register_delivery(repo, task_id, head)
    return repo, state, head


def test_run_release_check_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    task_id = "MGR-R01"
    command = f"{sys.executable} -c 'import sys; sys.exit(0)'"
    _repo, state, head = _seed_release_delivery(
        tmp_path, monkeypatch, task_id, verification=[command]
    )
    _ready_pr(state, head, f"task/{task_id}")

    payload = delivery_gate.run_release_check(task_id)

    assert payload["ok"] is True, payload["checks"]
    assert payload["head_sha"] == head
    assert gate_check(payload, "delivery_gate")["ok"] is True
    assert gate_check(payload, "required_checks")["ok"] is True
    assert gate_check(payload, "verification:1")["ok"] is True


def test_run_release_check_failed_checks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    task_id = "MGR-R02"
    _repo, state, head = _seed_release_delivery(tmp_path, monkeypatch, task_id)
    _ready_pr(state, head, f"task/{task_id}")
    data = json.loads(state.read_text(encoding="utf-8"))
    data["pr"]["statusCheckRollup"][2]["conclusion"] = "FAILURE"
    state.write_text(json.dumps(data), encoding="utf-8")

    payload = delivery_gate.run_release_check(task_id)

    assert payload["ok"] is False
    assert gate_check(payload, "required_checks")["ok"] is False


def test_run_release_check_rejects_draft(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    task_id = "MGR-R03"
    _repo, state, head = _seed_release_delivery(tmp_path, monkeypatch, task_id)
    _ready_pr(state, head, f"task/{task_id}", isDraft=True)

    payload = delivery_gate.run_release_check(task_id)

    assert payload["ok"] is False
    assert gate_check(payload, "pr_not_draft")["ok"] is False


def test_run_release_check_verification_failure_is_read_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    task_id = "MGR-R04"
    command = f"{sys.executable} -c 'import sys; sys.exit(3)'"
    _repo, state, head = _seed_release_delivery(
        tmp_path, monkeypatch, task_id, verification=[command]
    )
    _ready_pr(state, head, f"task/{task_id}")
    docs = Path(delivery.get_delivery(task_id)["worktree"]) / "docs" / "delivery" / task_id
    before = {
        name: (docs / name).read_bytes()
        for name in ("manifest.toml", "approvals.toml", "release.md")
    }

    payload = delivery_gate.run_release_check(task_id)

    assert payload["ok"] is False
    assert gate_check(payload, "verification:1")["ok"] is False
    after = {
        name: (docs / name).read_bytes()
        for name in ("manifest.toml", "approvals.toml", "release.md")
    }
    assert before == after


# ---------------------------------------------------------------------------
# merge-delivery 复用本地门禁
# ---------------------------------------------------------------------------


def test_merge_delivery_rejects_when_local_gate_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    task_id = "MGR-R05"
    repo, state, head = _seed_release_delivery(tmp_path, monkeypatch, task_id)
    _ready_pr(state, head, f"task/{task_id}")
    docs = repo / "docs" / "delivery" / task_id
    (docs / "implementation.md").unlink()

    with pytest.raises(DeliveryError, match="交付门禁"):
        publish.merge_delivery(task_id, "merge")

    calls = json.loads(state.read_text(encoding="utf-8")).get("calls", [])
    assert not [call for call in calls if call[:2] == ["pr", "merge"]]


def _seed_metadata_commit_delivery(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    task_id: str,
    *,
    change_report: bool = False,
) -> tuple[Path, Path, str]:
    repo, state = prepare(tmp_path, monkeypatch)
    docs, h1 = seed_delivery(repo, task_id)
    write_manifest_and_approvals(repo, task_id, h1)
    if change_report:
        (docs / "test-report.md").write_text("changed\n", encoding="utf-8")
    h2 = commit_all(repo, "chore: record release approval")
    register_delivery(repo, task_id, h1)
    return repo, state, h2


def test_merge_delivery_accepts_adjacent_metadata_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    task_id = "MGR-R06"
    _repo, state, h2 = _seed_metadata_commit_delivery(tmp_path, monkeypatch, task_id)
    _ready_pr(state, h2, f"task/{task_id}")

    result = publish.merge_delivery(task_id, "merge")

    assert result["merged"] is True
    calls = json.loads(state.read_text(encoding="utf-8")).get("calls", [])
    assert [call for call in calls if call[:2] == ["pr", "merge"]]


def test_merge_delivery_rejects_non_metadata_commit_without_gh_merge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    task_id = "MGR-R07"
    _repo, state, h2 = _seed_metadata_commit_delivery(
        tmp_path, monkeypatch, task_id, change_report=True
    )
    _ready_pr(state, h2, f"task/{task_id}")

    with pytest.raises(DeliveryError):
        publish.merge_delivery(task_id, "merge")

    calls = json.loads(state.read_text(encoding="utf-8")).get("calls", [])
    assert not [call for call in calls if call[:2] == ["pr", "merge"]]


# ---------------------------------------------------------------------------
# protect-main
# ---------------------------------------------------------------------------


def test_protect_main_payload(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, state = prepare(tmp_path, monkeypatch)

    payload = protection.protect_main(repo_root=repo)

    assert payload["ok"] is True
    stored = json.loads(state.read_text(encoding="utf-8"))
    call = stored["api_calls"][-1]
    assert call["args"][:1] == ["api"]
    assert "PUT" in call["args"]
    assert call["args"][-1] == "repos/{owner}/{repo}/branches/main/protection"
    body = call["payload"]
    assert body["required_status_checks"]["strict"] is True
    assert body["required_status_checks"]["contexts"] == list(EXPECTED_CHECKS)
    assert body["enforce_admins"] is True
    assert body["required_pull_request_reviews"]["required_approving_review_count"] == 0
    assert body["allow_force_pushes"] is False
    assert body["allow_deletions"] is False
    assert body["required_linear_history"] is True


def test_protect_main_returns_structured_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, state = prepare(tmp_path, monkeypatch)
    state.write_text(json.dumps({"api_fail": True}), encoding="utf-8")

    payload = protection.protect_main(repo_root=repo)

    assert payload["ok"] is False
    assert payload["branch"] == "main"
    assert "api failed" in payload["error"]


# ---------------------------------------------------------------------------
# doctor / MCP 工具面
# ---------------------------------------------------------------------------


def test_doctor_requires_exact_agent_bridge_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _repo, _state = prepare(tmp_path, monkeypatch)
    monkeypatch.setenv("FAKE_CODEX_LIST", "agent_bridge_extra  python  other.py")

    report = diagnostics.doctor()

    checks = {check["name"]: check["ok"] for check in report["checks"]}
    assert checks["mcp_registration"] is False
    assert report["ok"] is False

    monkeypatch.setenv("FAKE_CODEX_LIST", "agent_bridge  python  mcp_server.py")
    report = diagnostics.doctor()
    checks = {check["name"]: check["ok"] for check in report["checks"]}
    assert checks["mcp_registration"] is True


def test_mcp_tools_include_gate_and_protection() -> None:
    names = {tool["name"] for tool in mcp_server.TOOLS}
    assert {"delivery_gate", "run_release_check", "protect_main"} <= names


def test_mcp_delivery_gate_tool_returns_error_for_missing_task() -> None:
    response = mcp_server._handle(
        {
            "jsonrpc": "2.0",
            "id": 9,
            "method": "tools/call",
            "params": {
                "name": "delivery_gate",
                "arguments": {"task_id": "MGR-MISSING", "head_sha": "0" * 40},
            },
        }
    )
    assert response is not None
    assert response["result"]["isError"] is False
    payload = json.loads(response["result"]["content"][0]["text"])
    assert payload["ok"] is False
