"""Editor agent: rewrite the template narration of a storyboard into spoken Taiwanese Mandarin.

The model only gets the day's own material and may not add facts. Everything it writes is checked by code
(structure, length, every number, every English word, forbidden phrases); a scene that cannot be fixed in
two retries keeps its template narration, so a video can always be made. (docs/VIDEO_PLAN.md section 5)
"""

import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy

from rags2riches.llm.client import LLMClient, LLMUnavailable
from rags2riches.paths import REPORTS, load_config

log = logging.getLogger(__name__)

SPEAKERS = {"host", "bull", "bear", "manager", "cio"}
BUDGET = {"open": 90, "market": 190, "quant": 90, "debate": 310, "others": 120, "committee": 200,
          "decision": 220, "memory": 90, "performance": 150, "outro": 60}
FORBIDDEN = ["保證", "穩賺", "必漲", "必跌", "一定會漲", "一定會跌", "無風險", "跟著買", "建議買進", "建議賣出", "梭哈"]
ALLOWED_WORDS = {"AI", "CIO", "SPY", "QQQ", "VIX", "ETF", "RSI", "MACD", "PE", "PEG", "ATR", "EPS", "Beta", "HBM",
                 "SMA", "PS", "CPI", "GDP", "FOMC", "IPO", "CEO", "CFO", "NAV", "TTS"}

STYLE = """你是一個每天更新的美股研究日報的編劇，要把「素材」改寫成給耳朵聽的旁白，由 AI 語音念出來。

口吻與格式
- 台灣口語中文，像一位冷靜的研究員向朋友報告；不要書面語、不要條列、不要念表格。
- 一句話一個重點，每句 12 到 30 個字，最多 40 字；先講結論再講理由。
- 數字用阿拉伯數字，取概數（例如 878.84 寫成 879），百分比寫成「5.5%」。不要念一長串小數。
- 英文縮寫（VIX、Beta、PEG…）可以保留，但不要連續出現兩個以上；公司名稱用台灣常見中文譯名，不確定就用素材裡的原名。
- 辯論要像對話：多方、空方用第一人稱（「我認為…」「我不同意…」），直接回應對方的論點。

事實規則（程式會逐項檢查，違反就要整段重寫）
- 只能使用素材裡出現過的事實、數字與英文詞，不得新增、不得推測素材沒說的事。
- 不給投資建議：不說「建議買進／賣出」，改說「研究結論是…」。禁用「保證、穩賺、必漲、必跌」。
- 這是紙上交易實驗，不是真實資金。

輸出：只輸出 JSON：{"lines": [{"speaker": "...", "cue": "...", "text": "..."}]}。
speaker 只能是 host / bull / bear / manager / cio。cue 要沿用「結構」裡指定的名稱與順序。"""

SCENE_HINT = {
    "open": "開場。第一句問候並報日期（月日即可）；第二句報 AI 基金淨值與今天的決定，並點出今天值得看的原因。",
    "market": "市場環境。三到四句：大盤與波動、市場廣度與利率、總經分析師的結論與對操作的含意。",
    "quant": "量化初篩。一到兩句：前三名是誰，這十檔交給分析師團隊辯論。",
    "debate": ("一檔股票的焦點辯論，約 60 到 75 秒。順序：intro（主持人報股票與現價）→ tech / fund / news（各一句，主持人轉述三位分析師的"
               "結論）→ bull（多方 1 到 2 句）→ bear（空方 1 到 2 句，回應多方）→ verdict（研究主管宣布評等、信心與主因，必要時提目標價與"
               "停損）→ risk（主持人報二審是否一致與風控上限）。bull 與 bear 可以交替出現多句，但 cue 順序必須是 bull 先、bear 後。"),
    "others": "其餘標的速覽。一到兩句帶過，不逐檔念細節。",
    "committee": "風險委員會。主持人說明組合診斷，再各用一句轉述積極派、保守派、中立派的批評，最後說 CIO 改了什麼。",
    "decision": "CIO 決策。CIO 用第一人稱說今天的決定與理由，主持人補一句明天開盤要做什麼。",
    "memory": "記憶與待辦。一到兩句：新增幾檔觀察名單、最近的待辦是什麼。",
    "performance": "績效。報 AI 基金、純量化基金、對標 SPY 的比較；若成立不到一個月，說明數字還太早下結論。",
    "outro": "結尾。固定說明這是紙上交易實驗、不構成投資建議、旁白為 AI 合成語音。",
}

_NUM = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
_WORD = re.compile(r"[A-Za-z][A-Za-z0-9&.\-]*")


def numbers(text: str) -> list[float]:
    return [float(x.replace(",", "")) for x in _NUM.findall(text or "")]


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= max(0.051, 0.006 * abs(b))


def source_for(session: str, scene: dict) -> str:
    """The only material the narrator may use for one scene."""
    parts = [json.dumps(scene["visual"], ensure_ascii=False)]
    parts += [f"[範本旁白·{ln['speaker']}] {ln['text']}" for ln in scene["lines"]]
    d = REPORTS / session
    if scene["type"] == "debate":
        md = d / "debate" / f"{scene['visual']['ticker']}.md"
        if md.exists():
            parts.append(md.read_text(encoding="utf-8")[:9000])
    if scene["type"] in ("market", "decision", "committee"):
        llm = json.loads((d / "llm.json").read_text(encoding="utf-8"))
        parts.append(f"[總經分析師]\n{llm.get('macro') or ''}")
        parts.append(f"[CIO]\n{(llm.get('cio') or {}).get('market_view', '')}\n{(llm.get('cio') or {}).get('commentary', '')}")
        if scene["type"] == "committee":
            parts.append(json.dumps((llm.get("portfolio_review") or {}).get("reviews"), ensure_ascii=False))
    return "\n\n".join(parts)


def validate(scene: dict, new: dict, source: str, budget: int) -> list[str]:
    """Reasons the proposed narration is not acceptable (empty list = good)."""
    errs: list[str] = []
    lines = new.get("lines") if isinstance(new, dict) else None
    if not isinstance(lines, list) or not lines:
        return ["沒有 lines"]
    for i, ln in enumerate(lines):
        if not isinstance(ln, dict) or ln.get("speaker") not in SPEAKERS or not isinstance(ln.get("text"), str):
            return [f"第 {i + 1} 句格式錯誤（需要 speaker 與 text）"]
        if not 5 <= len(ln["text"]) <= 60:
            errs.append(f"第 {i + 1} 句長度 {len(ln['text'])} 字，需在 5–60 字之間")
    total = sum(len(ln["text"]) for ln in lines if isinstance(ln.get("text"), str))
    if total > budget * 1.15:
        errs.append(f"總字數 {total} 超過預算 {budget}")
    want = [c for c in dict.fromkeys(ln.get("cue") for ln in scene["lines"]) if c]
    got = [c for c in dict.fromkeys(ln.get("cue") for ln in lines) if c]
    if want and got != want:
        errs.append(f"cue 順序需為 {want}，目前是 {got}")
    allowed = numbers(source)
    allowed += [x * 100 for x in allowed if abs(x) < 5] + [x / 100 for x in allowed]
    low = source.lower()
    for ln in lines:
        text = ln["text"]
        for bad in FORBIDDEN:
            if bad in text:
                errs.append(f"禁用詞「{bad}」：{text}")
        for n in numbers(text):
            if n <= 10 and float(n).is_integer():
                continue   # counts and ratings such as 3 檔、信心 2
            if not any(_close(n, a) for a in allowed):
                errs.append(f"數字 {n:g} 不在素材中：{text}")
        for w in _WORD.findall(text):
            if w not in ALLOWED_WORDS and w.lower() not in low:
                errs.append(f"英文詞 {w} 不在素材中：{text}")
    return errs


def _ask(llm: LLMClient, session: str, scene: dict, feedback: str = "") -> dict:
    spec = [{"cue": ln.get("cue"), "speaker": ln["speaker"]} for ln in scene["lines"]]
    user = (f"日期：{session}\n場景：{scene['chapter']}（{scene['type']}）\n任務：{SCENE_HINT[scene['type']]}\n"
            f"字數上限：{BUDGET[scene['type']]}（所有句子加總）\n結構（cue 與預設說話者，順序固定）：{json.dumps(spec, ensure_ascii=False)}\n\n"
            f"=== 素材 ===\n{source_for(session, scene)}\n=== 素材結束 ===")
    if feedback:
        user += f"\n\n上一版被程式退回，原因如下，請全部修正後重寫：\n{feedback}"
    return llm.chat_json([{"role": "system", "content": STYLE}, {"role": "user", "content": user}],
                         tier="deep", agent="narrator", ticker=scene["id"], max_tokens=3000)


def narrate_scene(llm: LLMClient, session: str, scene: dict, retries: int = 2) -> tuple[dict, dict]:
    """(scene, report): the scene with new lines, or the untouched template scene on failure."""
    source = source_for(session, scene)
    feedback, errs = "", ["not tried"]
    for attempt in range(retries + 1):
        try:
            new = _ask(llm, session, scene, feedback)
        except (LLMUnavailable, ValueError, json.JSONDecodeError) as e:
            errs = [f"LLM 失敗：{e}"]
            if isinstance(e, LLMUnavailable):
                break
            feedback = "輸出必須是單一 JSON 物件。"
            continue
        errs = validate(scene, new, source, BUDGET[scene["type"]])
        if not errs:
            out = deepcopy(scene)
            out["lines"] = [{"speaker": ln["speaker"], **({"cue": ln["cue"]} if ln.get("cue") else {}),
                             "text": ln["text"].strip(), "subtitle": ln["text"].strip()} for ln in new["lines"]]
            return out, {"scene": scene["id"], "source": "llm", "attempts": attempt + 1}
        feedback = "\n".join(f"- {e}" for e in errs[:8])
        log.warning("narration for %s rejected (attempt %d): %s", scene["id"], attempt + 1, errs[:3])
    return scene, {"scene": scene["id"], "source": "template", "problems": errs[:5]}


def narrate(sb: dict, budget_usd: float = 1.0, workers: int = 4) -> tuple[dict, list[dict]]:
    session = sb["date"]
    llm = LLMClient(load_config("llm"), budget_usd=budget_usd)
    out = deepcopy(sb)
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(lambda s: narrate_scene(llm, session, s), sb["scenes"]))
    out["scenes"] = [r[0] for r in results]
    out["narration"] = {"reports": [r[1] for r in results], "usage": llm.summary()}
    return out, out["narration"]["reports"]


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    day = sys.argv[1]
    base = REPORTS / day / "video"
    story = json.loads((base / "storyboard.json").read_text(encoding="utf-8"))
    new, rep = narrate(story)
    (base / "storyboard.narrated.json").write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in rep:
        print(r)
    print(json.dumps(new["narration"]["usage"], ensure_ascii=False)[:300])
