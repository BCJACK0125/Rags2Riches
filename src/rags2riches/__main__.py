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
    from rags2riches.pipeline import backfill_possible, run_daily

    session = date.fromisoformat(args.date) if args.date else last_closed_session()
    if not is_session(session):
        logging.info("%s is not an NYSE session; nothing to do", session)
        _set_output("skipped", "true")
        return 0
    if (report_dir(session.isoformat()) / "summary.md").exists() and not args.force:
        # A session processed without the LLM stage can still get it before the next open.
        if args.no_llm or not backfill_possible(session):
            logging.info("report for %s already exists; use --force to rebuild", session)
            _set_output("skipped", "true")
            return 0
        logging.info("report for %s exists but has no LLM stage yet; running it", session)
    _set_output("session", session.isoformat())
    run_daily(session, send_email=not args.no_email, use_llm=not args.no_llm)
    return 0


def cmd_video(args: argparse.Namespace) -> int:
    """Daily video; never fails the workflow (the report and funds are already committed)."""
    from rags2riches.video.run import run, upload_existing

    if args.date:
        session = date.fromisoformat(args.date)
    else:
        from rags2riches.data.calendar import last_closed_session
        session = last_closed_session()
    if not (report_dir(session.isoformat()) / "llm.json").exists():
        logging.info("no research for %s (llm.json missing); no video", session)
        _set_output("status", "no-research")
        return 0
    try:
        res = upload_existing(session.isoformat(), args.reupload) if args.upload_only else run(
                  session.isoformat(), force=args.force, speech=not args.no_speech,
                  use_narration=not args.no_narration, send_email=not args.no_email,
                  renarrate=args.renarrate, reupload=args.reupload)
    except Exception:
        logging.exception("video pipeline failed")
        _set_output("status", "failed")
        return 1
    logging.info("video: %s", {k: v for k, v in res.items() if k != "report"})
    _set_output("status", res["status"])
    return 1 if res["status"] == "failed" else 0


def cmd_ml_push(args: argparse.Namespace) -> int:
    from rags2riches import ml
    from rags2riches.data.calendar import last_closed_session
    from rags2riches.data.universe import load_universe
    from rags2riches.paths import load_config

    session = date.fromisoformat(args.date) if args.date else last_closed_session()
    res = ml.refresh(list(load_universe()["ticker"]), session, load_config("strategy")["ml"]["queue_minutes"], args.force)
    logging.info("ML training, data as of %s: %s", session, res)
    return 0


def cmd_factor_mine(args: argparse.Namespace) -> int:
    from rags2riches.data.calendar import last_closed_session
    from rags2riches.notify.email import send_markdown
    from rags2riches.research.mining import run_mining

    session = date.fromisoformat(args.date) if args.date else last_closed_session()
    md = run_mining(session, n_candidates=args.candidates)
    _set_output("session", session.isoformat())
    if not args.no_email:
        send_markdown(f"[Rags2Riches] 每週因子挖掘 {session}", md)
    return 0


def cmd_weekly_status(args: argparse.Namespace) -> int:
    """done=true when this week's factor-mining report exists (so retries can exit early)."""
    from rags2riches.data.calendar import last_closed_session
    from rags2riches.paths import REPORTS

    session = last_closed_session()
    done = (REPORTS / "factor_mining" / f"{session.isoformat()}.md").exists()
    logging.info("weekly run for %s already done: %s", session, done)
    _set_output("done", "true" if done else "false")
    return 0


def cmd_notify_failure(args: argparse.Namespace) -> int:
    from rags2riches.notify.email import send_markdown

    send_markdown(f"[Rags2Riches] ⚠️ {args.what}失敗 {date.today()}",
                  f"# {args.what}失敗\n\n請查看 GitHub Actions 執行紀錄：\n\n{args.run_url}\n")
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

    p = sub.add_parser("video", help="make the daily video (Kaggle kernel: speech + render)")
    p.add_argument("--date", help="session (default: last closed session)")
    p.add_argument("--force", action="store_true", help="make it even on a quiet day or when it exists")
    p.add_argument("--no-speech", action="store_true", help="silent video, no GPU")
    p.add_argument("--reupload", action="store_true", help="upload to YouTube again although this day is already there")
    p.add_argument("--upload-only", action="store_true", help="put the released video of this day on YouTube; makes nothing new")
    p.add_argument("--no-narration", action="store_true", help="template narration, no editor agent")
    p.add_argument("--renarrate", action="store_true", help="ask the editor agent again even if a narrated storyboard exists")
    p.add_argument("--no-email", action="store_true")
    p.set_defaults(func=cmd_video)

    p = sub.add_parser("ml-push", help="push the weekly ML kernel to Kaggle")
    p.add_argument("--date", help="data as-of session (default: last closed session)")
    p.add_argument("--force", action="store_true", help="train again even if this week is done or running")
    p.set_defaults(func=cmd_ml_push)

    p = sub.add_parser("factor-mine", help="weekly LLM factor mining")
    p.add_argument("--date", help="session (default: last closed session)")
    p.add_argument("--candidates", type=int, default=8)
    p.add_argument("--no-email", action="store_true")
    p.set_defaults(func=cmd_factor_mine)

    p = sub.add_parser("weekly-status", help="exit flag for weekly retries")
    p.set_defaults(func=cmd_weekly_status)

    p = sub.add_parser("notify-failure", help="email a failure notice")
    p.add_argument("--run-url", default="")
    p.add_argument("--what", default="每日流程")
    p.set_defaults(func=cmd_notify_failure)

    args = parser.parse_args()
    from rags2riches.llm.kaggle_proxy import normalize_env
    normalize_env()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
