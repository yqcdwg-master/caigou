from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from agent_bridge import core, delivery
    from agent_bridge.errors import BridgeError
else:
    from . import core, delivery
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
