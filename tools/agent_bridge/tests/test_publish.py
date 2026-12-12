from __future__ import annotations

import json
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import pytest
from agent_bridge import core, delivery, delivery_docs, diagnostics, mcp_server, publish
from agent_bridge.errors import DeliveryError


FAKE_CLAUDE = """#!/usr/bin/env python3
import json
import sys

sys.stdin.read()
print(json.dumps({"type": "result", "subtype": "success", "is_error": False,
                  "result": "ok", "session_id": "fake"}), flush=True)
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

if args[:2] == ["pr", "create"]:
    head = args[args.index("--head") + 1]
    pr = {
        "number": 7,
        "url": "https://example.test/pull/7",
        "headRefOid": os.environ.get("FAKE_GH_HEAD", "f" * 40),
        "headRefName": head,
        "baseRefName": "main",
        "isDraft": True,
        "state": "OPEN",
        "mergeable": "MERGEABLE",
        "statusCheckRollup": [],
        "mergeCommit": None,
    }
    state["pr"] = pr
    save(state)
    print(pr["url"])
    sys.exit(0)

if args[:2] == ["pr", "view"]:
    pr = state.get("pr")
    if not pr:
        print("no pull requests found", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(pr))
    sys.exit(0)

if args[:2] == ["pr", "edit"]:
    pr = state.get("pr")
    if not pr:
        sys.exit(1)
    if "--title" in args:
        pr["title"] = args[args.index("--title") + 1]
    pr["isDraft"] = True
    save(state)
    sys.exit(0)

if args[:2] == ["pr", "merge"]:
    pr = state.get("pr")
    if not pr:
        sys.exit(1)
    pr["state"] = "MERGED"
    pr["isDraft"] = False
    pr["mergeCommit"] = {"oid": "1" * 40}
    save(state)
    print("merged")
    sys.exit(0)

print("unexpected gh invocation: " + " ".join(args), file=sys.stderr)
sys.exit(1)
"""

FAKE_CODEX = """#!/usr/bin/env python3
import os
import sys

with open(os.environ["FAKE_CODEX_LOG"], "a", encoding="utf-8") as handle:
    handle.write(" ".join(sys.argv[1:]) + "\\n")

args = sys.argv[1:]
if args[:2] == ["mcp", "list"]:
    print("agent_bridge  python  mcp_server.py")
    sys.exit(0)
if args[:2] == ["mcp", "add"] and os.environ.get("FAKE_CODEX_ADD_FAIL"):
    print("add failed", file=sys.stderr)
    sys.exit(1)
sys.exit(0)
"""


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


def make_repo(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.email", "tester@example.com")
    git(repo, "config", "user.name", "Tester")
    (repo / "README.md").write_text("init\n", encoding="utf-8")
    (repo / "protected.txt").write_text("keep\n", encoding="utf-8")
    git(repo, "add", "README.md", "protected.txt")
    git(repo, "commit", "-m", "init")
    remote = tmp_path / "remote.git"
    subprocess.run(
        ["git", "init", "--bare", str(remote)], capture_output=True, check=True
    )
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "push", "-u", "origin", "main")
    return repo, remote


def prepare(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[Path, Path, Path]:
    fake_claude = tmp_path / "fake_claude"
    fake_claude.write_text(FAKE_CLAUDE, encoding="utf-8")
    fake_claude.chmod(0o755)
    fake_gh = tmp_path / "fake_gh"
    fake_gh.write_text(FAKE_GH, encoding="utf-8")
    fake_gh.chmod(0o755)
    repo, remote = make_repo(tmp_path)
    state = tmp_path / "gh-state.json"
    monkeypatch.setenv("AGENT_BRIDGE_HOME", str(tmp_path / "bridge"))
    monkeypatch.setenv("AGENT_BRIDGE_WORKTREE_ROOT", str(tmp_path / "worktrees"))
    monkeypatch.setenv("AGENT_BRIDGE_CLAUDE_BIN", str(fake_claude))
    monkeypatch.setenv("AGENT_BRIDGE_GH_BIN", str(fake_gh))
    monkeypatch.setenv("FAKE_GH_STATE", str(state))
    return repo, remote, state


def contract_text(
    task_id: str,
    *,
    role: str = "dev",
    phase: str = "implementation",
    allowed_paths: list[str] | None = None,
    forbidden_paths: list[str] | None = None,
) -> str:
    allowed = allowed_paths if allowed_paths is not None else ["src/"]
    forbidden = forbidden_paths or []
    allowed_text = ", ".join(f'"{item}"' for item in allowed)
    forbidden_text = ", ".join(f'"{item}"' for item in forbidden)
    metadata = (
        f'task_id = "{task_id}"\n'
        'spec = "MGR"\n'
        f'role = "{role}"\n'
        f'phase = "{phase}"\n'
        'base_branch = "main"\n'
        f"allowed_paths = [{allowed_text}]\n"
        f"forbidden_paths = [{forbidden_text}]\n"
        "depends_on = []\n"
        'allowed_tools = ["Read", "Write", "Edit", "Glob", "Grep"]\n'
        "timeout_seconds = 60\n"
        "verification = []\n"
    )
    return f"<!--\n{metadata}-->\n\n## 背景\n"


def write_contract(path: Path, task_id: str, **kwargs: Any) -> Path:
    path.write_text(contract_text(task_id, **kwargs), encoding="utf-8")
    return path


def set_job_status(job_id: str, status: str) -> None:
    path = core.jobs_dir() / job_id / "status.json"
    payload = core.read_json(path, {})
    payload["status"] = status
    payload["finished_at"] = core.now()
    core.write_json(path, payload)


def prepare_dev_delivery(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    task_id: str = "MGR-P01",
    *,
    allowed_paths: list[str] | None = None,
    forbidden_paths: list[str] | None = None,
) -> tuple[dict[str, Any], Path, Path]:
    repo, _remote, _state = prepare(tmp_path, monkeypatch)
    contract = write_contract(
        tmp_path / "task.md",
        task_id,
        allowed_paths=allowed_paths,
        forbidden_paths=forbidden_paths,
    )
    record = delivery.create_delivery(contract, repo_root=repo)
    docs = Path(record["worktree"]) / "docs" / "delivery" / task_id
    (docs / "requirements.md").write_text("requirements\n", encoding="utf-8")
    delivery.record_approval(task_id, "requirements", "确认需求")
    (docs / "design.md").write_text("design\n", encoding="utf-8")
    delivery.record_approval(task_id, "design", "确认技术方案")
    (docs / "implementation.md").write_text("implementation\n", encoding="utf-8")
    (docs / "code-review.md").write_text("结论：PASS\n", encoding="utf-8")
    worktree = Path(record["worktree"])
    tasks_dir = worktree / "docs" / "tasks"
    tasks_dir.mkdir(parents=True, exist_ok=True)
    (tasks_dir / f"{task_id}-task.md").write_text(
        contract_text(
            task_id,
            allowed_paths=allowed_paths,
            forbidden_paths=forbidden_paths,
        ),
        encoding="utf-8",
    )
    git(worktree, "add", "-A")
    git(worktree, "commit", "-m", "seed approvals")

    dispatched = delivery.dispatch(contract, repo_root=repo, start=False)
    set_job_status(dispatched["job"]["id"], "SUCCEEDED")
    return delivery.get_delivery(task_id), worktree, repo


def latest_commit_files(worktree: Path) -> list[str]:
    output = git(worktree, "show", "--name-only", "--pretty=format:", "HEAD")
    return [line for line in output.splitlines() if line.strip()]


def test_publish_stage_commits_only_allowed_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    record, worktree, repo = prepare_dev_delivery(tmp_path, monkeypatch, "MGR-P01")
    (worktree / "src").mkdir()
    (worktree / "src" / "app.py").write_text("print('ok')\n", encoding="utf-8")

    payload = publish.publish_stage("MGR-P01", "dev", "feat: add app")

    assert payload["pushed"] is True
    files = latest_commit_files(worktree)
    assert "src/app.py" in files
    assert "docs/delivery/MGR-P01/manifest.toml" in files
    assert "protected.txt" not in files
    author = git(worktree, "log", "-1", "--format=%an|%cn")
    assert "Claude Code dev" in author
    remote_heads = git(repo, "ls-remote", "--heads", "origin")
    assert "refs/heads/task/MGR-P01" in remote_heads
    assert "refs/heads/main" in remote_heads
    assert record["task_id"] == "MGR-P01"


def test_publish_stage_rejects_untracked_outside_allowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _record, worktree, _repo = prepare_dev_delivery(tmp_path, monkeypatch, "MGR-P02")
    (worktree / "other.txt").write_text("outside\n", encoding="utf-8")
    head_before = git(worktree, "rev-parse", "HEAD")

    with pytest.raises(DeliveryError, match="allowed_paths"):
        publish.publish_stage("MGR-P02", "dev", "bad")

    assert git(worktree, "rev-parse", "HEAD") == head_before


def test_publish_stage_rejects_deleted_outside_allowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _record, worktree, _repo = prepare_dev_delivery(tmp_path, monkeypatch, "MGR-P03")
    (worktree / "protected.txt").unlink()

    with pytest.raises(DeliveryError, match="allowed_paths"):
        publish.publish_stage("MGR-P03", "dev", "delete protected")


def test_publish_stage_rejects_forbidden_and_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _record, worktree, _repo = prepare_dev_delivery(
        tmp_path,
        monkeypatch,
        "MGR-P04",
        allowed_paths=["src/", "secret/"],
        forbidden_paths=["secret/"],
    )
    (worktree / "secret").mkdir()
    (worktree / "secret" / "token.txt").write_text("token\n", encoding="utf-8")
    with pytest.raises(DeliveryError, match="forbidden_paths"):
        publish.publish_stage("MGR-P04", "dev", "secret")

    (worktree / "secret" / "token.txt").unlink()
    (worktree / "src").mkdir()
    (worktree / "src" / ".env").write_text("SECRET=1\n", encoding="utf-8")
    with pytest.raises(DeliveryError, match="安全禁止项"):
        publish.publish_stage("MGR-P04", "dev", "env")


def test_publish_stage_rejects_binary_and_large_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _record, worktree, _repo = prepare_dev_delivery(tmp_path, monkeypatch, "MGR-P05")
    (worktree / "src").mkdir()
    (worktree / "src" / "blob.bin").write_bytes(b"\x00\x01\x02")
    with pytest.raises(DeliveryError, match="二进制"):
        publish.publish_stage("MGR-P05", "dev", "binary")

    (worktree / "src" / "blob.bin").unlink()
    (worktree / "src" / "huge.txt").write_text(
        "a" * (publish.MAX_FILE_BYTES + 1), encoding="utf-8"
    )
    with pytest.raises(DeliveryError, match="文件过大"):
        publish.publish_stage("MGR-P05", "dev", "large")


def test_publish_stage_rejects_employee_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _record, worktree, _repo = prepare_dev_delivery(tmp_path, monkeypatch, "MGR-P06")
    (worktree / "src").mkdir()
    (worktree / "src" / "app.py").write_text("print('x')\n", encoding="utf-8")
    git(worktree, "add", "src/app.py")
    git(worktree, "commit", "-m", "employee self commit")

    with pytest.raises(DeliveryError, match="start_sha"):
        publish.publish_stage("MGR-P06", "dev", "should fail")


def test_publish_stage_rejects_wrong_branch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _record, worktree, _repo = prepare_dev_delivery(tmp_path, monkeypatch, "MGR-P07")
    git(worktree, "checkout", "-b", "feature/other")
    (worktree / "src").mkdir()
    (worktree / "src" / "app.py").write_text("print('x')\n", encoding="utf-8")

    with pytest.raises(DeliveryError, match="分支"):
        publish.publish_stage("MGR-P07", "dev", "wrong branch")


def test_publish_dev_pr_creates_draft_and_records_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _record, worktree, repo, = prepare_dev_delivery(tmp_path, monkeypatch, "MGR-P08")
    (worktree / "src").mkdir()
    (worktree / "src" / "app.py").write_text("print('pr')\n", encoding="utf-8")

    payload = publish.publish_dev_pr(
        "MGR-P08", "feat: draft", "feat: add app", body="body"
    )
    assert payload["pr_number"] == 7
    assert payload["pr_url"] == "https://example.test/pull/7"
    assert payload["draft"] is True
    assert payload["pr_head_sha"] == "f" * 40

    manifest = tomllib.loads(
        (worktree / "docs" / "delivery" / "MGR-P08" / "manifest.toml").read_text(
            encoding="utf-8"
        )
    )
    assert manifest["pr_number"] == 7
    assert manifest["pr_url"] == "https://example.test/pull/7"
    assert manifest["head_sha"] == "f" * 40
    assert git(repo, "ls-remote", "--heads", "origin").count("task/MGR-P08") == 1

    state = json.loads((tmp_path / "gh-state.json").read_text(encoding="utf-8"))
    creates = [call for call in state["calls"] if call[:2] == ["pr", "create"]]
    assert creates and "--draft" in creates[0]


def test_publish_dev_pr_requires_dev_and_updates_existing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _record, worktree, _repo = prepare_dev_delivery(tmp_path, monkeypatch, "MGR-P09")
    (worktree / "src").mkdir()
    (worktree / "src" / "app.py").write_text("print('pr')\n", encoding="utf-8")
    publish.publish_dev_pr("MGR-P09", "first", "first message")

    record = delivery.get_delivery("MGR-P09")
    record["role"] = "pm"
    delivery.save_delivery(record)
    with pytest.raises(DeliveryError, match="仅接受 dev"):
        publish.publish_dev_pr("MGR-P09", "again", "again")

    record = delivery.get_delivery("MGR-P09")
    record["role"] = "dev"
    delivery.save_delivery(record)
    payload = publish.publish_dev_pr("MGR-P09", "second", "second message")
    assert payload["pr_number"] == 7
    state = json.loads((tmp_path / "gh-state.json").read_text(encoding="utf-8"))
    edits = [call for call in state["calls"] if call[:2] == ["pr", "edit"]]
    assert edits and "second" in edits[-1]


def _prepare_mergeable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    task_id: str,
) -> tuple[Path, Path]:
    record, worktree, repo = prepare_dev_delivery(tmp_path, monkeypatch, task_id)
    (worktree / "src").mkdir()
    (worktree / "src" / "app.py").write_text("print('merge')\n", encoding="utf-8")
    publish.publish_dev_pr(task_id, "feat: merge", "feat: merge")
    head = git(worktree, "rev-parse", "HEAD")

    state_path = tmp_path / "gh-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["pr"]["headRefOid"] = head
    state["pr"]["isDraft"] = False
    state["pr"]["statusCheckRollup"] = [
        {"name": name, "conclusion": "SUCCESS", "status": "COMPLETED"}
        for name in ("backend", "frontend", "agent-bridge", "delivery-gate")
    ]
    state_path.write_text(json.dumps(state), encoding="utf-8")

    docs = worktree / "docs" / "delivery" / task_id
    (docs / "test-report.md").write_text("tests pass\n", encoding="utf-8")
    (docs / "release.md").write_text("dry-run\n", encoding="utf-8")
    manifest = delivery_docs.load_manifest(worktree, task_id)
    manifest["quality_gates"] = {
        "code_review": "passed",
        "tests": "passed",
        "delivery_gate": "passed",
    }
    delivery_docs.save_manifest(worktree, task_id, manifest)
    delivery.record_approval(task_id, "release", "批准上线")
    return worktree, repo


def test_merge_delivery_requires_release_approval(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _record, worktree, _repo = prepare_dev_delivery(tmp_path, monkeypatch, "MGR-P10")
    (worktree / "src").mkdir()
    (worktree / "src" / "app.py").write_text("print('x')\n", encoding="utf-8")
    publish.publish_dev_pr("MGR-P10", "feat", "feat")

    with pytest.raises(DeliveryError, match="release gate"):
        publish.merge_delivery("MGR-P10", "merge")


def test_merge_delivery_rejects_draft_pr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree, _repo = _prepare_mergeable(tmp_path, monkeypatch, "MGR-P11")
    state_path = tmp_path / "gh-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["pr"]["isDraft"] = True
    state_path.write_text(json.dumps(state), encoding="utf-8")

    with pytest.raises(DeliveryError, match="Draft"):
        publish.merge_delivery("MGR-P11", "merge")
    assert git(worktree, "rev-parse", "--abbrev-ref", "HEAD") == "task/MGR-P11"


def test_merge_delivery_rejects_failed_checks_and_head_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _worktree, _repo = _prepare_mergeable(tmp_path, monkeypatch, "MGR-P12")
    state_path = tmp_path / "gh-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["pr"]["statusCheckRollup"][0]["conclusion"] = "FAILURE"
    state_path.write_text(json.dumps(state), encoding="utf-8")

    with pytest.raises(DeliveryError, match="checks"):
        publish.merge_delivery("MGR-P12", "merge")

    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["pr"]["statusCheckRollup"][0]["conclusion"] = "SUCCESS"
    state["pr"]["headRefOid"] = "e" * 40
    state_path.write_text(json.dumps(state), encoding="utf-8")
    with pytest.raises(DeliveryError, match="PR head"):
        publish.merge_delivery("MGR-P12", "merge")


def test_merge_delivery_success_records_squash_merge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree, repo = _prepare_mergeable(tmp_path, monkeypatch, "MGR-P13")
    main_before = git(repo, "rev-parse", "main")

    payload = publish.merge_delivery("MGR-P13", "merge MGR-P13")

    assert payload["merged"] is True
    assert payload["merge_commit"] == "1" * 40
    manifest = tomllib.loads(
        (worktree / "docs" / "delivery" / "MGR-P13" / "manifest.toml").read_text(
            encoding="utf-8"
        )
    )
    assert manifest["status"] == "MERGED"
    assert manifest["merged_commit"] == "1" * 40
    assert delivery.get_delivery("MGR-P13")["status"] == "MERGED"
    state = json.loads((tmp_path / "gh-state.json").read_text(encoding="utf-8"))
    merge_calls = [call for call in state["calls"] if call[:2] == ["pr", "merge"]]
    assert merge_calls and "--squash" in merge_calls[-1]
    assert "--delete-branch" in merge_calls[-1]
    assert git(repo, "rev-parse", "main") == main_before


def test_cleanup_rejects_active_and_removes_terminal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    record, worktree, repo = prepare_dev_delivery(tmp_path, monkeypatch, "MGR-P14")
    (worktree / "src").mkdir()
    (worktree / "src" / "app.py").write_text("print('cleanup')\n", encoding="utf-8")
    publish.publish_stage("MGR-P14", "dev", "feat: cleanup")
    git(worktree, "push", "-u", "origin", "task/MGR-P14")

    with pytest.raises(DeliveryError, match="活动状态"):
        publish.cleanup_delivery("MGR-P14")

    delivery.close_delivery("MGR-P14", "完成")
    payload = publish.cleanup_delivery("MGR-P14")

    assert payload["removed_worktree"] is True
    assert payload["deleted_local_branch"] is True
    assert payload["deleted_remote_branch"] is True
    assert not worktree.exists()
    assert "task/MGR-P14" not in git(repo, "branch", "--list")
    assert "task/MGR-P14" not in git(repo, "ls-remote", "--heads", "origin")
    assert record["task_id"] == "MGR-P14"


def test_dispatch_records_start_sha(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    record, worktree, _repo = prepare_dev_delivery(tmp_path, monkeypatch, "MGR-P17")
    job_id = record["job_ids"][-1]
    status = core.get_status(job_id)
    assert status["start_sha"] == git(worktree, "rev-parse", "HEAD")
    assert status["start_sha"] != record["base_sha"]


def test_get_task_diff_returns_base_to_head(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    record, worktree, _repo = prepare_dev_delivery(tmp_path, monkeypatch, "MGR-P15")
    (worktree / "src").mkdir()
    (worktree / "src" / "app.py").write_text("print('diff')\n", encoding="utf-8")
    publish.publish_stage("MGR-P15", "dev", "feat: diff")

    payload = publish.get_task_diff("MGR-P15", name_only=True)
    assert payload["base_sha"] == record["base_sha"]
    assert payload["head_sha"] == git(worktree, "rev-parse", "HEAD")
    assert "src/app.py" in payload["changed_files"]
    assert "src/app.py" in payload["diff"]


def test_doctor_and_install_mcp_with_fake_binaries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _repo, _remote, _state = prepare(tmp_path, monkeypatch)
    log = tmp_path / "codex.log"
    fake_codex = tmp_path / "fake_codex"
    fake_codex.write_text(FAKE_CODEX, encoding="utf-8")
    fake_codex.chmod(0o755)
    monkeypatch.setenv("AGENT_BRIDGE_CODEX_BIN", str(fake_codex))
    monkeypatch.setenv("FAKE_CODEX_LOG", str(log))

    report = diagnostics.doctor()
    assert report["ok"] is True
    names = {check["name"]: check["ok"] for check in report["checks"]}
    assert names["mcp_registration"] is True
    assert names["gh_auth"] is True
    assert names["git"] is True

    first = diagnostics.install_mcp()
    second = diagnostics.install_mcp()
    assert first["registered"] is True and second["registered"] is True
    lines = log.read_text(encoding="utf-8").splitlines()
    removes = [line for line in lines if line.startswith("mcp remove agent_bridge")]
    adds = [line for line in lines if line.startswith("mcp add agent_bridge")]
    assert len(removes) == 2 and len(adds) == 2
    assert any("AGENT_BRIDGE_HOME=" in line for line in adds)

    monkeypatch.setenv("FAKE_CODEX_ADD_FAIL", "1")
    with pytest.raises(DeliveryError, match="注册 MCP 失败"):
        diagnostics.install_mcp()


def test_mcp_tools_list_and_new_tool_routing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _record, _worktree, _repo = prepare_dev_delivery(tmp_path, monkeypatch, "MGR-P16")
    log = tmp_path / "codex.log"
    fake_codex = tmp_path / "fake_codex"
    fake_codex.write_text(FAKE_CODEX, encoding="utf-8")
    fake_codex.chmod(0o755)
    monkeypatch.setenv("AGENT_BRIDGE_CODEX_BIN", str(fake_codex))
    monkeypatch.setenv("FAKE_CODEX_LOG", str(log))

    listed = mcp_server._handle(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    )
    assert listed is not None
    names = {tool["name"] for tool in listed["result"]["tools"]}
    assert {
        "submit_task",
        "get_task_status",
        "get_task_result",
        "list_tasks",
        "cancel_task",
        "wait_for_task",
        "create_delivery",
        "dispatch_role_task",
        "get_delivery_status",
        "get_task_diff",
        "record_user_approval",
        "publish_stage",
        "publish_dev_pr",
        "merge_delivery",
        "cleanup_delivery",
        "doctor",
    } <= names

    response = mcp_server._handle(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "get_delivery_status",
                "arguments": {"task_id": "MGR-P16"},
            },
        }
    )
    assert response is not None
    payload = json.loads(response["result"]["content"][0]["text"])
    assert payload["task_id"] == "MGR-P16"
    assert payload["manifest_status"] == "IN_DEVELOPMENT"

    doctor_response = mcp_server._handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "doctor", "arguments": {}},
        }
    )
    assert doctor_response is not None
    doctor_payload = json.loads(doctor_response["result"]["content"][0]["text"])
    assert doctor_payload["ok"] is True

    error_response = mcp_server._handle(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "get_delivery_status",
                "arguments": {"task_id": "MISSING"},
            },
        }
    )
    assert error_response is not None
    assert error_response["result"]["isError"] is True
