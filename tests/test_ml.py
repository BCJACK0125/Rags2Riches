"""Offline tests for the weekly ML training: PYTHONPATH=src python -m unittest tests.test_ml"""

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from rags2riches import kaggle_kernels, ml
from rags2riches.report import _ml_line

FRIDAY = date(2027, 1, 1)


class Kaggle:
    """Kaggle stand-in: a status and the as-of date of the output (or None) per kernel."""

    def __init__(self, gpu=("error", None), cpu=("error", None), after_push="queued"):
        self.state = {"rags2riches-ml": gpu, "rags2riches-ml-cpu": cpu}
        self.after_push, self.pushed = after_push, []

    def push(self, folder, slug, code, gpu=True, internet=True):
        assert "__AS_OF__" not in code.split("AS_OF = ")[1].splitlines()[0]
        self.pushed.append((slug, gpu))
        self.state[slug] = (self.after_push, None)
        return f"me/{slug}"

    def status(self, kid):
        return self.state[kid.split("/")[1]][0]

    def output(self, kid, dest, attempts=3):
        dest.mkdir(parents=True, exist_ok=True)
        as_of = self.state[kid.split("/")[1]][1]
        if as_of:
            (dest / "metrics.json").write_text(json.dumps({"as_of": as_of}), encoding="utf-8")
            (dest / "ml_scores.csv").write_text("ticker,lgbm_score,kronos_ret_5d\nAAA,0.9,\n", encoding="utf-8")


class Ml(unittest.TestCase):
    def use(self, k):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for p in (mock.patch.object(ml, "CACHE", Path(tmp.name)), mock.patch.object(kaggle_kernels, "username", lambda: "me"),
                  mock.patch.object(kaggle_kernels.time, "sleep"),
                  *(mock.patch.object(kaggle_kernels, n, getattr(k, n)) for n in ("push", "status", "output"))):
            p.start()
            self.addCleanup(p.stop)
        return k

    def refresh(self, k, **kw):
        self.use(k)
        ml.refresh(["AAA"], FRIDAY, queue_minutes=0.0001, **kw)
        return k.pushed

    def test_stuck_gpu_queue_falls_back_to_cpu(self):
        self.assertEqual(self.refresh(Kaggle(gpu=("queued", None))), [("rags2riches-ml", True), ("rags2riches-ml-cpu", False)])

    def test_gpu_that_starts_is_enough(self):
        self.assertEqual(self.refresh(Kaggle(after_push="running")), [("rags2riches-ml", True)])

    def test_retry_leaves_a_done_or_running_training_alone(self):
        self.assertEqual(self.refresh(Kaggle(cpu=("complete", "2027-01-01"))), [])
        self.assertEqual(self.refresh(Kaggle(gpu=("queued", None), cpu=("running", None))), [])

    def test_last_weeks_scores_are_trained_again(self):
        self.assertEqual(len(self.refresh(Kaggle(gpu=("complete", "2026-12-24"), after_push="running"))), 1)

    def test_newest_scores_win(self):
        self.use(Kaggle(gpu=("complete", "2026-12-24"), cpu=("complete", "2026-12-31")))
        scores, info = ml.load_scores(date(2027, 1, 4), 10)
        self.assertEqual((info["as_of"], list(scores.index)), ("2026-12-31", ["AAA"]))
        self.assertIsNone(ml.load_scores(date(2027, 1, 20), 10)[0])

    def test_download_is_not_mixed_with_an_old_one(self):
        k = self.use(Kaggle(gpu=("complete", "2026-12-31")))
        self.assertIsNotNone(ml.load_scores(FRIDAY, 10)[0])
        k.state["rags2riches-ml"] = ("queued", None)
        self.assertIsNone(ml.load_scores(FRIDAY, 10)[0])

    def test_report_says_why_in_plain_words(self):
        self.use(Kaggle(gpu=("queued", None)))
        line = _ml_line(ml.load_scores(FRIDAY, 10)[1])
        self.assertIn("還在 Kaggle 排隊", line)
        self.assertNotIn("Errno", line)

    CFG = {"weights": {"ml_lgbm": 0.15, "ml_kronos": 0.05}, "min_lgbm_ic": 0.0, "record_only": ["ml_kronos"]}

    def test_gate_needs_a_positive_validation_ic(self):
        for ic, used in ((0.03, {"ml_lgbm": 0.15}), (0.0, {}), (-0.04, {}), (float("nan"), {}), (None, {})):
            self.assertEqual(ml.gate({"lgbm_valid_ic_mean": ic, "kronos_last_week_ic": 0.3}, self.CFG), used)
        line = _ml_line({"as_of": "2026-12-31", "lgbm_valid_ic_mean": -0.04, "kronos_last_week_ic": -0.17, "used": []})
        self.assertIn("未採用", line)
        self.assertNotIn("獲利品質", line)
        self.assertIn("獲利品質近 21 日 IC 0.02（只記錄）", _ml_line({"as_of": "2026-12-31", "used": [], "quality_ic_21d": 0.02}))

    def test_each_training_is_recorded_once(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(ml, "METRICS_LOG", Path(t) / "m.csv"):
            for day, ic in (("2026-12-31", 0.1), ("2026-12-24", 0.2), ("2026-12-31", 0.3)):
                ml.record({"as_of": day, "kronos_last_week_ic": ic, "runtime_s": 5})
            rows = (Path(t) / "m.csv").read_text().splitlines()
            self.assertEqual(rows[1:], ["2026-12-24,,,,,0.2,,", "2026-12-31,,,,,0.3,,"])


if __name__ == "__main__":
    unittest.main()
