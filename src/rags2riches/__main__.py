"""Command line: python -m rags2riches <command>."""

import argparse
import logging
import os
import sys
from datetime import date

from rags2riches.paths import load_config, report_dir


def _set_output(key: str, value: str) -> None:
    """Expose a value to later GitHub Actions steps."""
    path = os.getenv("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{key}={value}\n")


def _report_url(session: str) -> str | None:
    server, repo = os.getenv("GITHUB_SERVER_URL"), os.getenv("GITHUB_REPOSITORY")
    if not (server and repo):
        return None
    return f"{server}/{repo}/blob/main/reports/{session}/summary.md"


def cmd_daily(args: argparse.Namespace) -> int:
    from rags2riches.data.calendar import is_session, last_closed_session
    from rags2riches.data.prices import load_prices
    from rags2riches.data.universe import load_universe
    from rags2riches.notify.email import send_markdown
    from rags2riches.report import write_report
    from rags2riches.screen.factors import compute_factors, score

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

    strategy, universe_cfg = load_config("strategy"), load_config("universe")
    universe = load_universe()
    benchmarks = universe_cfg["benchmarks"]
    tickers = sorted(set(universe["ticker"]) | set(benchmarks))
    logging.info("session %s, %d tickers", session, len(tickers))

    prices = load_prices(tickers, session, strategy["history_days"])
    factors = compute_factors(prices)
    ranked = score(factors, strategy, exclude=benchmarks)
    md = write_report(session, ranked, factors, universe, strategy, benchmarks, len(tickers))
    logging.info("report written: reports/%s", session)

    if not args.no_email:
        send_markdown(f"[Rags2Riches] 美股每日報告 {session}", md, _report_url(session.isoformat()))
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
    p.set_defaults(func=cmd_daily)

    p = sub.add_parser("notify-failure", help="email a failure notice")
    p.add_argument("--run-url", default="")
    p.set_defaults(func=cmd_notify_failure)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
