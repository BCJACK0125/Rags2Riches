"""Command line: python -m rags2riches <command>."""

import argparse
import logging
import os
import sys
from datetime import date

from rags2riches.paths import report_dir


def _set_output(key: str, value: str) -> None:
    """Expose a value to later GitHub Actions steps."""
    path = os.getenv("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{key}={value}\n")


def cmd_daily(args: argparse.Namespace) -> int:
    from rags2riches.data.calendar import is_session, last_closed_session
    from rags2riches.pipeline import run_daily

    session = date.fromisoformat(args.date) if args.date else last_closed_session()
    if not is_session(session):
        logging.info("%s is not an NYSE session; nothing to do", session)
        _set_output("skipped", "true")
        return 0
    if (report_dir(session.isoformat()) / "summary.md").exists() and not args.force:
        logging.info("report for %s already exists; use --force to rebuild", session)
        _set_output("skipped", "true")
        return 0
    _set_output("session", session.isoformat())
    run_daily(session, send_email=not args.no_email, use_llm=not args.no_llm)
    return 0


def cmd_notify_failure(args: argparse.Namespace) -> int:
    from rags2riches.notify.email import send_markdown

    send_markdown(f"[Rags2Riches] ⚠️ 每日流程失敗 {date.today()}",
                  f"# 每日流程失敗\n\n請查看 GitHub Actions 執行紀錄：\n\n{args.run_url}\n")
    return 0


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(prog="rags2riches")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("daily", help="run the daily pipeline")
    p.add_argument("--date", help="NYSE session to analyse (default: last closed session)")
    p.add_argument("--force", action="store_true", help="rebuild an existing report")
    p.add_argument("--no-email", action="store_true")
    p.add_argument("--no-llm", action="store_true", help="skip the LLM stage (AI fund holds)")
    p.set_defaults(func=cmd_daily)

    p = sub.add_parser("notify-failure", help="email a failure notice")
    p.add_argument("--run-url", default="")
    p.set_defaults(func=cmd_notify_failure)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
