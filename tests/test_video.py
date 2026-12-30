"""Offline tests for the video pipeline: PYTHONPATH=src python -m unittest tests.test_video"""

import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from rags2riches.paths import ROOT
from rags2riches.video import narrate, render, run, storyboard, timeline, youtube

FIXTURE = json.loads((ROOT / "video/fixtures/storyboard.json").read_text(encoding="utf-8"))
CFG = {"youtube": {"enabled": True, "privacy": "unlisted"}}
SECRETS = {k: "x" for k in youtube.ENV}


class Storyboard(unittest.TestCase):
    def test_order_side_comes_from_the_weights(self):
        got = storyboard.orders({"pending": [{"ticker": "SPY", "from": 0.14, "to": 0.18, "reason": ""},
                                             {"ticker": "MSI", "from": 0.03, "to": 0.015, "reason": ""}]})
        self.assertEqual([(x["ticker"], x["side"]) for x in got], [("SPY", "buy"), ("MSI", "sell")])

    def test_rule_exit_explains_why_it_overrides_the_cio(self):
        ai = {"pending": [{"ticker": "OKTA", "from": 0.015, "to": 0.0, "reason": "達到目標價（收盤 242.50 ≥ 238.00）"},
                          {"ticker": "PANW", "from": 0.01, "to": 0.025, "reason": "維持原部位；意見兩極"}]}
        cio = {"target_portfolio": [{"ticker": "OKTA", "weight": 0.04}, {"ticker": "PANW", "weight": 0.025}]}
        got = {x["ticker"]: x for x in storyboard.orders(ai, cio, {"target_portfolio": [{"ticker": "PANW", "reason": "資安需求穩定，適度加碼"}]})}
        self.assertEqual((got["OKTA"]["rule"], got["OKTA"]["wanted"]), ("目標價", 0.04))
        self.assertEqual(got["OKTA"]["reason"], "收盤 242.5 觸及先前設定的目標價 238，依規則全數賣出")
        self.assertNotIn("維持", got["PANW"]["reason"])
        self.assertIn("OKTA碰到先前設定的目標價", storyboard.rule_note(list(got.values())))
        self.assertEqual(storyboard.rule_note([got["PANW"]]), "")

    def test_the_new_target_is_not_the_level_that_was_hit(self):
        scene = {"type": "debate", "visual": {"target": 253.0, "stop": 222.0, "rule_note": "收盤 242.5 觸及先前設定的目標價 238，依規則全數賣出"},
                 "lines": [{"speaker": "host", "cue": "action", "text": ""}]}
        source = json.dumps(scene["visual"], ensure_ascii=False)

        def errs(text):
            return narrate.validate(scene, {"headline": "依規則出場", "lines": [{"speaker": "host", "cue": "action", "text": text}]}, source, 100)

        self.assertTrue(errs("收盤價觸及先前設定的目標價253元，依規則賣出。"))
        self.assertEqual(errs("收盤價觸及先前設定的目標價238元，依規則賣出。"), [])
        self.assertEqual(errs("研究主管把新目標訂在253元。"), [])

    def test_empty_reply_is_tried_again(self):
        scene = FIXTURE["scenes"][1]
        good = {"headline": "大盤反彈，利率是壓力", "lines": [{k: ln[k] for k in ("speaker", "cue", "text")} for ln in scene["lines"]]}
        with mock.patch.object(narrate, "_ask", side_effect=[narrate.LLMUnavailable("empty reply"), good]) as ask, \
                mock.patch.object(narrate, "validate", return_value=[]):
            self.assertEqual(narrate.narrate_scene(None, "2026-12-28", scene)[1]["source"], "llm")
            self.assertEqual(ask.call_count, 2)

    def test_hold_shows_the_doubt_not_the_praise(self):
        thesis = "基本面強勁，但股價已逼近高點，風險不對稱"
        self.assertEqual(storyboard.reason(thesis, "hold", 26), "股價已逼近高點，風險不對稱")
        self.assertTrue(storyboard.reason(thesis, "buy", 26).startswith("基本面強勁"))

    def test_exposure_rules(self):
        rules = storyboard.exposure_rules({"market_view": "若QQQ站穩SMA200（再漲1%），總曝險提高至45-50%（增加SPY）；"
                                                          "若殖利率突破5.2%，則降至20-25%。若HUM財報不佳，則減碼。"})
        self.assertEqual([(r["if"], r["tone"]) for r in rules], [("QQQ站穩200日均線", "up"), ("殖利率突破5.2%", "down")])

    def test_no_nan_reaches_remotion(self):
        self.assertEqual(storyboard._finite({"a": [float("nan"), 1.0], "b": float("inf")}), {"a": [None, 1.0], "b": None})


class Narration(unittest.TestCase):
    def test_long_line_is_split_not_rejected(self):
        text = "大盤最近反彈，但是那斯達克還沒有站回長期均線，加上利率在半年高點，所以整體判斷維持中性，暫時不追高，等訊號更清楚再說。"
        out = narrate.split_long([{"speaker": "host", "cue": "read", "text": text}])
        self.assertGreater(len(out), 1)
        self.assertTrue(all(len(x["text"]) <= narrate.MAX_LINE + 8 and x["cue"] == "read" for x in out))
        self.assertEqual(re.sub("[，。]", "", "".join(x["text"] for x in out)), re.sub("[，。]", "", text))

    def test_headline_is_checked_like_the_narration(self):
        scene = FIXTURE["scenes"][0]
        new = {"headline": "狂賺 777%", "lines": scene["lines"]}
        self.assertTrue(any("777" in e for e in narrate.validate(scene, new, json.dumps(scene, ensure_ascii=False), 300)))


    def test_claims_need_a_source(self):
        scene = FIXTURE["scenes"][1]
        lines = [dict(scene["lines"][0], text="十年期殖利率創新高，壓力很大。")]
        self.assertTrue(any("新高" in e for e in narrate.validate(scene, {"headline": "利率是壓力", "lines": lines}, "半年高點", 300)))
        self.assertEqual(narrate.narrate_scene(None, "2026-12-28", FIXTURE["scenes"][-1])[1]["source"], "fixed")


class Timeline(unittest.TestCase):
    def test_constants_match_remotion(self):
        ts = (ROOT / "video/src/timeline.ts").read_text(encoding="utf-8")
        for name, value in (("LINE_GAP", timeline.LINE_GAP), ("SCENE_PAD_IN", timeline.PAD_IN), ("SCENE_PAD_OUT", timeline.PAD_OUT),
                            ("MIN_LINE", timeline.MIN_LINE), ("CHARS_PER_SEC", timeline.CHARS_PER_SEC)):
            self.assertEqual(float(re.search(rf"const {name} = ([\d.]+);", ts).group(1)), value, name)

    def test_chapters_follow_youtube_rules(self):
        marks = timeline.chapters(FIXTURE, None)
        sec = [int(a.split(":")[0]) * 60 + int(a.split(":")[1]) for a, _ in marks]
        self.assertEqual(sec[0], 0)
        self.assertGreaterEqual(len(sec), 3)
        self.assertTrue(all(b - a >= 9 for a, b in zip(sec, sec[1:])))


class Reply:
    def __init__(self, status, body=None, headers=None):
        self.status_code, self.body, self.headers, self.ok = status, body or {}, headers or {}, status < 400
        self.text = json.dumps(self.body)

    def json(self):
        return self.body


class YouTube(unittest.TestCase):
    def test_metadata(self):
        m = youtube.metadata({**FIXTURE, "headline": "加碼 <大盤>"}, [("0:00", "今日重點")], CFG["youtube"])
        self.assertNotIn("<", m["snippet"]["title"])
        self.assertLessEqual(len(m["snippet"]["title"]), 100)
        self.assertIn("0:00 今日重點", m["snippet"]["description"])
        self.assertIn("不構成投資建議", m["snippet"]["description"])
        self.assertEqual(m["status"]["privacyStatus"], "unlisted")

    def test_upload_resumes_where_youtube_stopped(self):
        sent = []

        def put(url, data=None, headers=None, timeout=None):
            sent.append(headers["Content-Range"])
            return [Reply(308, headers={"Range": "bytes=0-3"}), Reply(503), Reply(308, headers={"Range": "bytes=0-5"}),
                    Reply(200, {"id": "abc"})][len(sent) - 1]

        with tempfile.TemporaryDirectory() as d, mock.patch.object(youtube, "CHUNK", 4), mock.patch("time.sleep"):
            p = Path(d) / "v.mp4"
            p.write_bytes(b"0123456789")
            self.assertEqual(youtube._send(mock.Mock(put=put), "u", p, 10), {"id": "abc"})
        self.assertEqual(sent, ["bytes 0-3/10", "bytes 4-7/10", "bytes */10", "bytes 6-9/10"])

    def publish(self, reports, speech_ok=True, **kw):
        with mock.patch.object(run, "REPORTS", reports), mock.patch.dict(os.environ, SECRETS):
            return run.publish_youtube("2026-12-28", FIXTURE, reports, speech_ok, CFG, **kw)

    def test_a_day_is_uploaded_once(self):
        info = {"id": "a", "url": "https://youtu.be/a", "privacy": "unlisted"}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(youtube, "upload", return_value=info) as up:
            self.publish(Path(d))
            self.assertEqual(self.publish(Path(d))["url"], info["url"])
            self.assertEqual(up.call_count, 1)
            self.publish(Path(d), reupload=True)
            self.assertEqual(up.call_count, 2)

    def test_failure_and_silence_do_not_stop_the_run(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(youtube, "upload", side_effect=youtube.YouTubeError("quota")) as up:
            self.assertIn("quota", self.publish(Path(d))["note"])
            self.assertNotIn("url", self.publish(Path(d), speech_ok=False))
            self.assertEqual(up.call_count, 1)
            self.assertFalse((Path(d) / "2026-12-28/video/youtube.json").exists())

    def test_upload_only_uses_the_released_video(self):
        info = {"id": "a", "url": "https://youtu.be/a", "privacy": "unlisted", "thumbnail": True}

        def gh(*args):
            (Path(args[args.index("--dir") + 1]) / "daily.mp4").write_bytes(b"x")
            return mock.Mock(returncode=0, stderr="")

        with tempfile.TemporaryDirectory() as t, mock.patch.object(run, "REPORTS", Path(t)), mock.patch.object(run, "CACHE", Path(t) / "c"), \
                mock.patch.dict(os.environ, SECRETS), mock.patch.object(run, "_gh", side_effect=gh) as cmd, \
                mock.patch.object(run, "thumbnail") as thumb, mock.patch.object(youtube, "upload", return_value=info) as up:
            day = Path(t) / "2026-12-28/video"
            day.mkdir(parents=True)
            (day / "storyboard.json").write_text(json.dumps(FIXTURE), encoding="utf-8")
            (day / "index.md").write_text('- YouTube：—（x）\n- 語音檢查：{"speech_ok": true}\n', encoding="utf-8")
            self.assertEqual(run.upload_existing("2026-12-28")["status"], "done")
            self.assertIn("- YouTube：https://youtu.be/a\n", (day / "index.md").read_text(encoding="utf-8"))
            self.assertEqual((up.call_count, thumb.call_count), (1, 1))
            (day / "youtube.json").unlink()
            (day / "index.md").write_text('- YouTube：—\n- 語音檢查：無語音\n', encoding="utf-8")
            self.assertEqual(run.upload_existing("2026-12-28")["status"], "failed")     # silent video
            cmd.side_effect = lambda *a: mock.Mock(returncode=1, stderr="release not found")
            self.assertEqual(run.upload_existing("2026-12-28")["status"], "failed")
            self.assertEqual(up.call_count, 1)

    def test_nothing_happens_without_secrets(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(run, "REPORTS", Path(d)), \
                mock.patch.dict(os.environ, {k: "" for k in youtube.ENV}), mock.patch.object(youtube, "upload") as up:
            self.assertIn("YOUTUBE_SETUP", run.publish_youtube("2026-12-28", FIXTURE, Path(d), True, CFG)["note"])
            up.assert_not_called()


class Pipeline(unittest.TestCase):
    """Voice-over on Kaggle, picture on this machine."""

    def go(self, d, kernels, render_error=None):
        def fake_render(sb, voice, dest, video, minutes):
            if render_error:
                raise RuntimeError(render_error)
            dest.mkdir(parents=True, exist_ok=True)
            return {"render_s": 9}

        voice = d / "voice"
        voice.mkdir()
        (voice / "audio.json").write_text('{"scenes": {}}', encoding="utf-8")
        (voice / "report.json").write_text('{"stages": {"speech_s": 5}, "speech_ok": true}', encoding="utf-8")
        with mock.patch.object(run, "REPORTS", d), mock.patch.object(run, "CACHE", d / "cache"), \
                mock.patch.object(run.sbmod, "build", return_value=json.loads(json.dumps(FIXTURE))), \
                mock.patch.object(run, "run_kernel", side_effect=[voice if k else None for k in kernels]) as kernel, \
                mock.patch.object(run, "render", side_effect=fake_render) as rendered, \
                mock.patch.object(run, "publish_release", return_value="https://example.com/v"), \
                mock.patch.object(run, "publish_youtube", return_value={}) as yt:
            out = run.run("2026-12-28", force=True, use_narration=False, send_email=False)
        return out, kernel, rendered, yt, voice

    def test_cpu_voice_when_the_gpu_queue_stalls(self):
        with tempfile.TemporaryDirectory() as t:
            out, kernel, rendered, yt, voice = self.go(Path(t), [False, True])
            self.assertEqual([c.kwargs["gpu"] for c in kernel.call_args_list], [True, False])
            self.assertEqual(rendered.call_args.args[1], voice)
            self.assertEqual(out["report"], {"stages": {"speech_s": 5, "render_s": 9}, "speech_ok": True})
            self.assertTrue((yt.call_args.args[2] / "audio.json").exists())
            self.assertTrue(yt.call_args.args[3])

    def test_silent_video_when_there_is_no_voice(self):
        with tempfile.TemporaryDirectory() as t:
            out, _, rendered, yt, _ = self.go(Path(t), [False, False])
            self.assertEqual((out["status"], out["silent"], rendered.call_args.args[1]), ("done", True, None))
            self.assertFalse(yt.call_args.args[3])

    def test_render_failure_is_reported(self):
        with tempfile.TemporaryDirectory() as t:
            out, _, _, yt, _ = self.go(Path(t), [True], render_error="chrome")
            self.assertEqual(out["status"], "failed")
            yt.assert_not_called()

    def test_render_uses_only_todays_clips(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(render, "_run") as cmd:
            d = Path(t)
            for f in ("video/public/audio/old.wav", "voice/audio/new.wav"):
                (d / f).parent.mkdir(parents=True)
                (d / f).write_bytes(b"x")
            (d / "voice/audio.json").write_text('{"scenes": {}}', encoding="utf-8")
            render.render(FIXTURE, d / "voice", d / "out", d / "video", 5)
            self.assertEqual([p.name for p in (d / "video/public/audio").iterdir()], ["new.wav"])
            self.assertIn("ci", cmd.call_args_list[0].args)
            render.render(FIXTURE, None, d / "out", d / "video", 5)
            self.assertFalse((d / "video/public/audio").exists())


if __name__ == "__main__":
    unittest.main()
