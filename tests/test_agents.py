"""Offline tests: PYTHONPATH=src python -m unittest discover tests"""

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

from rags2riches import pipeline
from rags2riches.agents import prompts, stage
from rags2riches.agents.context import relative_strength
from rags2riches.llm.client import extract_json
from rags2riches.memory import store
from rags2riches.memory.apply import apply_updates


def verdict(rating, conviction=4, **kw):
    return stage._clean_verdict({"rating": rating, "conviction": conviction, **kw}, 100.0)


class FakeLLM:
    """Records every prompt; answers JSON agents with canned objects."""

    def __init__(self):
        self.seen, self.usage, self.remaining = [], [], 3.0
        self.repeats = iter([0.7, 0.4])

    def chat(self, messages, agent="", ticker=None, **kw):
        self.seen.append((agent, messages[1]["content"]))
        return f"{agent} says hi"

    def chat_json(self, messages, agent="", ticker=None, **kw):
        self.seen.append((agent, messages[1]["content"]))
        if agent == "manager_repeat":
            p = next(self.repeats)
            if isinstance(p, Exception):
                raise p
            return {"rating": "buy" if p > 0.5 else "avoid", "p_outperform": p, "thesis": f"P{p}"}
        cio = {"market_view": "", "target_portfolio": [{"ticker": "AAA", "weight": 0.03}], "commentary": ""}
        return {"manager": {"rating": "buy", "conviction": 4, "p_outperform": 0.6, "thesis": "THESIS-AAA"},
                "second_opinion": {"rating": "strong_buy", "conviction": 4, "p_outperform": 0.7},
                "risk": {"approved": True, "max_weight": 0.08}, "panel": {}, "cio": cio, "cio_final": cio,
                "reflect": {"lessons": ["a", "", "b", "c"]}}[agent]

    def summary(self):
        return {}


def bundle():
    tech = {"last_close": 100.0, "atr14": 2, "atr14_pct": .02, "vol_60d_annual": .3}
    return {"session": "2026-12-15", "lang": "繁體中文", "debate": {"rounds": 1, "parallel": 1},
            "packs": {"AAA": {"technical": tech, "screen": {}, "fundamentals": {"sector": "Tech"}, "news": [],
                              "relative": {"beta_60d": 1.3}}},
            "cio": {"positions": [], "lessons": ["OLD-LESSON"]}, "market": {"vix": 25},
            "agents": {"macro": True, "second_opinion": True, "portfolio_review": True, "personas": True},
            "track_record": {"hit_rate": 0.25}, "reflect": [{"ticker": "AAA"}]}


class Verdicts(unittest.TestCase):
    def test_rating_must_match_probability(self):
        self.assertEqual(verdict("buy", p_outperform=0.5)["rating"], "hold")
        self.assertEqual(verdict("avoid", p_outperform=0.5)["rating"], "hold")
        self.assertEqual(verdict("buy", p_outperform=0.6)["rating"], "buy")
        self.assertEqual(verdict("avoid")["rating"], "avoid")   # models that omit it still work

    def test_own_track_record_is_not_a_stock_risk(self):
        v = verdict("buy", key_risks=["估值過高", "基金過去命中率僅28.6%"], key_points=["毛利率上升"])
        self.assertEqual((v["key_risks"], v["key_points"]), (["估值過高"], ["毛利率上升"]))

    def test_sell_and_avoid_agree(self):
        v = verdict("avoid")
        stage.reconcile(v, verdict("sell"))
        self.assertEqual((v["agreement"], v["conviction"]), ("agree", 4))

    def test_opposite_calls_conflict(self):
        v = verdict("buy")
        stage.reconcile(v, verdict("avoid"))
        self.assertEqual((v["agreement"], v["rating"]), ("conflict", "hold"))


class Stage(unittest.TestCase):
    def setUp(self):
        self.llm = FakeLLM()
        self.out = stage.run_stage(bundle(), self.llm)
        self.seen = dict(self.llm.seen)

    def test_macro_reaches_sizing_but_not_the_debate(self):
        for agent in ("bull", "bear"):
            self.assertNotIn("macro says hi", self.seen[agent])
        for agent in ("manager", "risk", "cio", "cio_final"):
            self.assertIn("macro says hi", self.seen[agent])

    def test_cio_revision_sees_the_research(self):
        self.assertIn("THESIS-AAA", self.seen["cio_final"])

    def test_reviewer_sees_old_lessons_and_is_capped(self):
        self.assertIn("OLD-LESSON", self.seen["reflect"])
        self.assertEqual(self.out["lessons"], ["a", "b"])

    def test_no_errors(self):
        self.assertEqual(self.out["errors"], {})


class MedianOfThree(unittest.TestCase):
    def run_one(self, repeats, remaining=3.0, samples=3):
        llm, b = FakeLLM(), bundle()
        llm.repeats, llm.remaining = iter(repeats), remaining
        b["debate"] |= {"manager_samples": samples, "repeat_reserve_usd": 0.8}
        return stage._manager(llm, b, "AAA", "x", 100.0), [a for a, _ in llm.seen]

    def test_takes_the_whole_median_verdict(self):
        v, _ = self.run_one([0.58, 0.4])          # the required verdict says 0.6
        self.assertEqual((v["p_outperform"], v["thesis"], v["rating"]), (0.58, "P0.58", "buy"))
        self.assertEqual(v["votes"], [0.4, 0.58, 0.6])
        self.assertEqual(self.run_one([0.5, 0.4])[0]["rating"], "hold")

    def test_failed_repeats_are_tolerated(self):
        v, _ = self.run_one([ValueError("x"), 0.52])
        self.assertEqual((v["p_outperform"], v["votes"]), (0.52, [0.52, 0.6]))
        v, _ = self.run_one([ValueError("x"), stage.LLMUnavailable("y")])
        self.assertEqual((v["p_outperform"], v["votes"]), (0.6, [0.6]))

    def test_one_verdict_when_money_is_short_or_switched_off(self):
        for kw in ({"remaining": 0.5}, {"samples": 1}):
            v, seen = self.run_one([], **kw)
            self.assertEqual((seen, "votes" in v), (["manager"], False))


class Pipeline(unittest.TestCase):
    def test_todo_tickers(self):
        due = [{"task": "檢視HUM是否止穩且CMS監管新規放緩，VIX<20、PEG 下降、站上 200MA"}, {"task": "追蹤TGT/VLO"}]
        self.assertEqual(pipeline._todo_tickers(due, {"HUM", "CMS", "PEG", "MA", "TGT", "VLO"}), ["HUM", "TGT", "VLO"])

    def test_revisits_do_not_crowd_out_the_screen(self):
        ranked = pd.DataFrame(index=[f"S{i}" for i in range(20)])
        ai = mock.Mock(shares=lambda: {"HELD": 1})
        fired = [{"ticker": f"W{i}"} for i in range(15)]
        out = pipeline._debate_list(ranked, ai, fired, {"top_screen": 10, "max_tickers": 16}, ["SPY"])
        self.assertEqual(out[0], "HELD")
        self.assertEqual(len(out), 16)
        self.assertEqual(sum(t.startswith("S") for t in out), 7)

    def test_video_inputs_create_the_folder(self):
        idx = pd.bdate_range("2026-01-01", periods=5)
        prices = {"Close": pd.DataFrame({"AAA": range(5)}, index=idx, dtype=float)}
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(pipeline, "report_dir", lambda s: Path(tmp) / s):
                pipeline.write_video_inputs("2026-01-07", prices, ["AAA"], {"x": 1}, {})
            self.assertEqual(len(json.loads((Path(tmp) / "2026-01-07" / "chart_data.json").read_text())["dates"]), 5)


class Todos(unittest.TestCase):
    KNOWN = {"DELL", "CBOE", "HUM", "MU", "TGT", "CNC"}
    DAY = date(2026, 12, 23)

    def todo(self, i, task, due="2026-12-22", **kw):
        return {"id": i, "due": due, "task": task, "status": "open", **kw}

    def apply(self, todos, debates=(), cio=None, day=DAY):
        out = {"debates": {t: {"verdict": {"rating": "hold"}} for t in debates}, "cio": cio or {}}
        return apply_updates(out, [], todos, day, None, self.KNOWN)

    def test_unresearched_stock_stays_open_and_goes_first(self):
        todos = [self.todo("a", "取得DELL研究結論"), self.todo("b", "檢視HUM")]
        cio = {"todos_done": [{"id": "a"}, {"id": "b"}], "todos_add": [{"due": "2027-01-05", "task": "DELL 取得研究"}]}
        self.apply(todos, ["HUM"], cio)
        self.assertEqual([(t["id"], t["status"]) for t in todos], [("a", "open"), ("b", "done")])
        todos = [self.todo(str(i), f"檢視{t}", "2026-12-01") for i, t in enumerate(("HUM", "MU", "TGT", "CNC"))] + todos
        self.assertEqual(pipeline._todo_tickers(todos, self.KNOWN)[0], "DELL")
        self.apply(todos, ["DELL"], {"todos_done": [{"id": "a"}]}, date(2026, 12, 24))
        self.assertEqual(todos[4]["status"], "done")

    def test_every_overdue_stock_is_reached(self):
        todos, seen = [self.todo(t, f"檢視{t}") for t in sorted(self.KNOWN)], set()
        for d in (23, 24):
            day = date(2026, 12, d)
            names = pipeline._todo_tickers(store.due_todos(todos, day), self.KNOWN)
            seen |= set(names)
            self.apply(todos, names, {"todos_done": [{"id": t} for t in self.KNOWN]}, day)
        self.assertEqual(seen, self.KNOWN)
        self.assertEqual({t["status"] for t in todos}, {"done"})

    def test_etf_research_is_closed_and_not_reopened(self):
        todos = [self.todo("x", "XLP（必需消費ETF）取得正式研究與風控審查結果", "2027-01-05"),
                 self.todo("y", "追蹤SPY/QQQ是否重新站回200日均線", "2027-01-05")]
        self.apply(todos, cio={"todos_add": [{"due": "2027-01-10", "task": "QQQ 取得正式研究結論"}]})
        self.assertEqual([(t["id"], t["status"]) for t in todos], [("x", "done"), ("y", "open")])


class Prompts(unittest.TestCase):
    def test_revision_carries_the_cio_rules(self):
        text = prompts.CIO_REVISE.format(lang="繁體中文", session="2026-12-23")
        self.assertIn("也不需要個股研究結論或風控核准", text)
        self.assertIn('"target_portfolio"', text)


class Data(unittest.TestCase):
    def test_relative_strength(self):
        idx = pd.bdate_range("2026-01-01", periods=200)
        spy = pd.Series(100 * np.cumprod(1 + np.sin(np.arange(200)) / 100), index=idx)
        r = spy.pct_change().fillna(0)
        close = pd.DataFrame({"SPY": spy, "AAA": 100 * (1 + 2 * r).cumprod()})
        out = relative_strength({"Close": close}, "AAA", [])
        self.assertAlmostEqual(out["beta_60d"], 2.0, places=2)
        self.assertEqual(relative_strength({"Close": close}, "NOPE", []), {})

    def test_json_with_raw_newlines(self):
        self.assertEqual(extract_json('```json\n{"a": "x\ny"}\n```'), {"a": "x\ny"})

    def test_predictions_round_trip(self):
        df = store.load_predictions()
        n = len(df)
        d = {"AAA": {"close": 1.0, "verdict": {**verdict("buy", p_outperform=0.6), "horizon_days": 5}, "risk": {}}}
        df = store.add_predictions(df, d, date(2026, 12, 15))
        self.assertEqual(len(df), n + 1)
        self.assertEqual(df.iloc[-1]["p_outperform"], 0.6)
        df.loc[df.index[-1], ["status", "excess_return", "hit"]] = ["resolved", 0.01, True]
        self.assertAlmostEqual(store.prediction_stats(df)["brier"]["score"], 0.16)


if __name__ == "__main__":
    unittest.main()
