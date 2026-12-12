from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from agent_bridge import core, delivery, delivery_gate, diagnostics, protection, publish
    from agent_bridge.contract import ROLES
    from agent_bridge.errors import BridgeError
else:
    from . import core, delivery, delivery_gate, diagnostics, protection, publish
    from .contract import ROLES
    from .errors import BridgeError


def _read_prompt(args: argparse.Namespace) -> str:
    if args.prompt_file:
        path = Path(str(args.prompt_file)).expanduser()
        return path.read_text(encoding="utf-8")
    if args.prompt:
        return str(args.prompt)
    raise SystemExit("必须提供 --prompt 或 --prompt-file。")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Claude Code 本地任务桥")
    subparsers = parser.add_subparsers(dest="command", required=True)

    submit = subparsers.add_parser("submit", help="提交任务并立即返回任务号")
    submit.add_argument("--title", required=True)
    submit.add_argument("--prompt")
    submit.add_argument("--prompt-file")
    submit.add_argument("--cwd")
    submit.add_argument("--model")
    submit.add_argument("--max-budget-usd", type=float)
    submit.add_argument("--allowed-tools", nargs="+")
    submit.add_argument("--permission-mode", default="acceptEdits")
    submit.add_argument("--resume-session-id")
    submit.add_argument("--no-start", action="store_true", help="只创建任务，不启动 runner")
    submit.add_argument("--json", action="store_true")

    status = subparsers.add_parser("status", help="查询任务状态")
    status.add_argument("job_id")
    status.add_argument("--json", action="store_true")

    result = subparsers.add_parser("result", help="获取任务结果全文")
    result.add_argument("job_id")

    listing = subparsers.add_parser("list", help="列出最近任务")
    listing.add_argument("--limit", type=int, default=20)
    listing.add_argument("--json", action="store_true")

    cancel = subparsers.add_parser("cancel", help="取消任务")
    cancel.add_argument("job_id")

    wait = subparsers.add_parser("wait", help="有上限地等待任务结束")
    wait.add_argument("job_id")
    wait.add_argument("--timeout", type=float, default=60.0)
    wait.add_argument("--interval", type=float, default=2.0)
    wait.add_argument("--json", action="store_true")

    create = subparsers.add_parser("create-delivery", help="按任务契约创建交付与 worktree")
    create.add_argument("--task-file", required=True)
    create.add_argument("--repo-root")
    create.add_argument("--json", action="store_true")

    dispatch = subparsers.add_parser("dispatch", help="按任务契约异步分派角色员工")
    dispatch.add_argument("--task-file", required=True)
    dispatch.add_argument("--repo-root")
    dispatch.add_argument("--model")
    dispatch.add_argument("--max-budget-usd", type=float)
    dispatch.add_argument("--json", action="store_true")

    delivery_status = subparsers.add_parser("delivery-status", help="查询交付状态")
    delivery_status.add_argument("task_id")
    delivery_status.add_argument("--json", action="store_true")

    record = subparsers.add_parser(
        "record-approval", help="记录用户审批并绑定产物 SHA-256"
    )
    record.add_argument("task_id")
    record.add_argument("--gate", required=True, choices=["requirements", "design", "release"])
    record.add_argument("--statement", required=True, help="用户原话，不得改写")
    record.add_argument("--reason", default="")
    record.add_argument("--json", action="store_true")

    close = subparsers.add_parser("close-delivery", help="关闭交付并释放并发配额")
    close.add_argument("task_id")
    close.add_argument("--reason", required=True)
    close.add_argument("--json", action="store_true")

    publish_stage = subparsers.add_parser(
        "publish-stage", help="校验路径后以角色身份提交并推送 task 分支"
    )
    publish_stage.add_argument("task_id")
    publish_stage.add_argument("--role", required=True, choices=list(ROLES))
    publish_stage.add_argument("--message", required=True)
    publish_stage.add_argument("--json", action="store_true")

    publish_pr = subparsers.add_parser(
        "publish-dev-pr", help="以 Dev 身份创建或更新 Draft PR"
    )
    publish_pr.add_argument("task_id")
    publish_pr.add_argument("--title", required=True)
    publish_pr.add_argument("--message", required=True)
    publish_pr.add_argument("--body")
    publish_pr.add_argument("--json", action="store_true")

    task_diff = subparsers.add_parser("get-task-diff", help="查看 base SHA 到当前的 diff")
    task_diff.add_argument("task_id")
    diff_mode = task_diff.add_mutually_exclusive_group()
    diff_mode.add_argument("--stat", action="store_true")
    diff_mode.add_argument("--name-only", action="store_true")
    task_diff.add_argument("--json", action="store_true")

    merge = subparsers.add_parser("merge-delivery", help="通过 gh squash merge 交付 PR")
    merge.add_argument("task_id")
    merge.add_argument("--message", required=True)
    merge.add_argument("--json", action="store_true")

    cleanup = subparsers.add_parser("cleanup-delivery", help="清理终态交付的 worktree 与分支")
    cleanup.add_argument("task_id")
    cleanup.add_argument("--force", action="store_true")
    cleanup.add_argument("--json", action="store_true")

    doctor_parser = subparsers.add_parser("doctor", help="检查本机依赖与 MCP 注册状态")
    doctor_parser.add_argument("--json", action="store_true")

    install = subparsers.add_parser("install-mcp", help="幂等注册 Codex MCP")
    install.add_argument("--json", action="store_true")

    gate = subparsers.add_parser(
        "delivery-gate", help="CI 只读交付门禁：校验契约、产物、审批与 head"
    )
    gate.add_argument("task_id")
    gate.add_argument("--head-sha", required=True)
    gate.add_argument("--repo-root")
    gate.add_argument("--json", action="store_true")

    release = subparsers.add_parser(
        "run-release-check", help="经理合并前只读 release dry-run 检查"
    )
    release.add_argument("task_id")
    release.add_argument("--json", action="store_true")

    protect = subparsers.add_parser(
        "protect-main", help="通过 gh api 配置 main 分支保护"
    )
    protect.add_argument("--repo-root")
    protect.add_argument("--json", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.command == "submit":
            status = core.submit_task(
                title=args.title,
                prompt=_read_prompt(args),
                cwd=args.cwd,
                model=args.model,
                max_budget_usd=args.max_budget_usd,
                allowed_tools=args.allowed_tools,
                permission_mode=args.permission_mode,
                resume_session_id=args.resume_session_id,
                start=not args.no_start,
            )
        elif args.command == "status":
            status = core.get_status(args.job_id)
        elif args.command == "result":
            payload = core.get_result(args.job_id)
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0 if payload["status"].get("status") == "SUCCEEDED" else 1
        elif args.command == "list":
            statuses = core.list_tasks(limit=args.limit)
            if args.json:
                print(json.dumps(statuses, ensure_ascii=False, indent=2))
            else:
                print("\n".join(core.format_status(item) for item in statuses) or "暂无任务")
            return 0
        elif args.command == "cancel":
            status = core.cancel_task(args.job_id)
        elif args.command == "wait":
            status = core.wait_until_terminal(
                args.job_id, timeout_seconds=args.timeout, interval_seconds=args.interval
            )
        elif args.command == "create-delivery":
            record = delivery.create_delivery(args.task_file, repo_root=args.repo_root)
            if args.json:
                print(json.dumps(record, ensure_ascii=False, indent=2))
            else:
                print(delivery.format_delivery(record))
            return 0
        elif args.command == "dispatch":
            dispatched = delivery.dispatch(
                args.task_file,
                repo_root=args.repo_root,
                model=args.model,
                max_budget_usd=args.max_budget_usd,
            )
            if args.json:
                print(json.dumps(dispatched, ensure_ascii=False, indent=2))
            else:
                print(delivery.format_delivery(dispatched["delivery"]))
                print()
                print(core.format_status(dispatched["job"]))
            return 0
        elif args.command == "delivery-status":
            record = delivery.delivery_status(args.task_id)
            if args.json:
                print(json.dumps(record, ensure_ascii=False, indent=2))
            else:
                print(delivery.format_delivery(record))
            return 0
        elif args.command == "record-approval":
            payload = delivery.record_approval(
                args.task_id,
                args.gate,
                args.statement,
                reason=args.reason,
            )
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                manifest = payload["manifest"]
                print(
                    f"{args.task_id} {args.gate} approved -> "
                    f"{manifest.get('status')}  statement={args.statement}"
                )
            return 0
        elif args.command == "close-delivery":
            payload = delivery.close_delivery(args.task_id, args.reason)
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print(f"{args.task_id} CLOSED  reason={args.reason}")
            return 0
        elif args.command == "publish-stage":
            payload = publish.publish_stage(
                args.task_id, args.role, args.message
            )
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print(
                    f"{payload['task_id']} {payload['role']} -> "
                    f"{payload['commit_sha'][:12]} on {payload['branch']}"
                )
            return 0
        elif args.command == "publish-dev-pr":
            payload = publish.publish_dev_pr(
                args.task_id,
                args.title,
                args.message,
                body=args.body,
            )
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print(
                    f"{payload['task_id']} Draft PR #{payload['pr_number']} "
                    f"{payload['pr_url']}"
                )
            return 0
        elif args.command == "get-task-diff":
            payload = publish.get_task_diff(
                args.task_id, stat=args.stat, name_only=args.name_only
            )
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print(payload["diff"] or "无差异")
            return 0
        elif args.command == "merge-delivery":
            payload = publish.merge_delivery(args.task_id, args.message)
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print(
                    f"{payload['task_id']} MERGED commit={payload['merge_commit'] or '-'} "
                    f"pr=#{payload['pr_number']}"
                )
            return 0
        elif args.command == "cleanup-delivery":
            payload = publish.cleanup_delivery(args.task_id, force=args.force)
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print(
                    f"{payload['task_id']} cleaned worktree={payload['removed_worktree']} "
                    f"local={payload['deleted_local_branch']} "
                    f"remote={payload['deleted_remote_branch']}"
                )
            return 0
        elif args.command == "doctor":
            payload = diagnostics.doctor()
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                for check in payload["checks"]:
                    marker = "OK" if check["ok"] else "FAIL"
                    print(f"[{marker}] {check['name']}: {check['detail']}")
                print("doctor: " + ("ok" if payload["ok"] else "缺失依赖"))
            return 0 if payload["ok"] else 1
        elif args.command == "install-mcp":
            payload = diagnostics.install_mcp()
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print(
                    f"MCP {payload['server']} registered -> "
                    f"{payload['mcp_server']} ({payload['python']})"
                )
            return 0
        elif args.command == "delivery-gate":
            payload = delivery_gate.delivery_gate(
                args.task_id,
                args.head_sha,
                repo_root=args.repo_root,
            )
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print(delivery_gate.format_gate_result(payload))
            return 0 if payload["ok"] else 1
        elif args.command == "run-release-check":
            payload = delivery_gate.run_release_check(args.task_id)
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print(delivery_gate.format_release_check(payload))
            return 0 if payload["ok"] else 1
        elif args.command == "protect-main":
            payload = protection.protect_main(repo_root=args.repo_root)
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print(protection.format_protect_main(payload))
            return 0 if payload["ok"] else 1
        else:
            raise SystemExit(f"未知命令: {args.command}")
    except KeyError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except BridgeError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(status, ensure_ascii=False, indent=2))
    else:
        print(core.format_status(status))
    if args.command in {"status", "wait"}:
        return 0 if status.get("status") in core.TERMINAL_STATUSES else 3
    return 0 if status.get("status") != "FAILED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
