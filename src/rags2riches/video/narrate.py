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
BUDGET = {"open": 110, "market": 190, "debate": 300, "others": 110, "committee": 190, "decision": 170,
          "watch": 170, "performance": 150}
MAX_LINE = 46        # a longer line is split at a clause boundary instead of being rejected
MAX_HEADLINE = 22
FORBIDDEN = ["保證", "穩賺", "必漲", "必跌", "一定會漲", "一定會跌", "無風險", "跟著買", "建議買進", "建議賣出", "梭哈"]
# strong claims that are only allowed when the day's material says the same
CLAIMS = ["創新高", "新高", "新低", "歷史", "首次", "史上", "暴漲", "暴跌", "崩盤", "全面"]
FIXED = {"outro"}    # legal text and the day's headline: never rewritten
ALLOWED_WORDS = {"AI", "CIO", "SPY", "QQQ", "VIX", "ETF", "RSI", "MACD", "PE", "PEG", "ATR", "EPS", "Beta", "HBM",
                 "SMA", "PS", "CPI", "GDP", "FOMC", "IPO", "CEO", "CFO", "NAV", "TTS"}

STYLE = """你是一個每天更新的美股研究影片的編劇，要把「素材」改寫成給耳朵聽的旁白，由 AI 語音念出來，並為每個畫面寫一句標題。
觀眾是對投資有興趣、但沒看過這份報告的人。看完要記得三件事：今天做了什麼決定、為什麼、什麼情況會改變決定。

口吻與格式
- 台灣口語中文，像一位冷靜的研究員向朋友說明；不要書面語、不要條列、不要念表格、不要客套話。
- 一句話一個重點，每句 12 到 32 個字，最多 40 字；一個長句請拆成 lines 裡的多個項目，cue 相同。
- 先講結論再講原因，用「因為、但是、所以」把前後句接起來；畫面上已經有的數字，只挑最關鍵的一兩個念，並說出它代表什麼。
- 第一次出現的術語用半句話解釋（例如「VIX，也就是市場的恐慌指數」）；一般人聽不懂又非必要的指標就不要提。
- 數字用阿拉伯數字，取概數（例如 878.84 寫成 879），百分比寫成「5.5%」。
- 公司名稱用台灣常見中文譯名，不確定就用素材裡的原名。
- 辯論要像對話：多方、空方用第一人稱，各舉一個最有力的證據，空方要直接回應多方的論點。

標題 headline
- 一句完整的結論，不是欄目名稱（寫「大盤反彈，但利率是壓力」，不要寫「市場環境」）；22 個字以內，結尾不加句號。

事實規則（程式會逐項檢查，違反就要整段重寫）
- 只能使用素材裡出現過的事實、數字與英文詞，不得新增、不得推測素材沒說的事。
- 部位比例、現金比例以「畫面資料」裡的數字為準。
- 畫面資料有 rule_note 時，那才是實際會執行的動作：必須說清楚投資長原本想怎麼做、為什麼規則改成賣出；標題不得把那檔說成加碼。觸發賣出的是 rule_note 裡「先前設定」的價位；target、stop 是今天新訂的，不可以說成先前的價位。
- 不給投資建議：不說「建議買進／賣出」，改說「研究結論是…」。禁用「保證、穩賺、必漲、必跌」。
- 這是紙上交易實驗，不是真實資金。

輸出：只輸出 JSON：{"headline": "...", "lines": [{"speaker": "...", "cue": "...", "text": "..."}]}。
speaker 只能是 host / bull / bear / manager / cio。cue 要沿用「結構」裡指定的名稱與順序。"""

SCENE_HINT = {
    "open": ("開場，前 5 秒就要說出今天最重要的事，不要先問候。hook：日期（月日）和今天的決定；numbers：最關鍵的調整與原因；"
             "agenda：一句話預告等一下會看到什麼。headline 是整支影片的標題，要讓人想看下去但不誇大。"),
    "market": "市場環境。index：大盤最近怎麼走；risk：波動、利率、廣度透露的風險；sectors：哪些產業強、哪些弱；read：總經分析師的結論與對操作的含意。",
    "debate": ("一檔股票的焦點辯論。intro：這家公司做什麼（素材有才說）、為什麼今天看它；case：三位分析師的共識或分歧，一到兩句；"
               "bull：多方 1 到 2 句；bear：空方 1 到 2 句，回應多方；verdict：研究主管宣布評等，說出是哪個論點決定了結果；"
               "action：風控之後，組合實際怎麼做。"),
    "others": "其餘標的。board：整體傾向與共同原因，不逐檔念；有 fired 才說哪幾檔觸發觀察條件，觸發的原因只能照 trigger 欄位說。",
    "committee": "風險委員會。intro：初稿長什麼樣；aggressive、conservative、neutral：各一句，用該委員的立場轉述最尖銳的批評；change：最後改了什麼、沒採納什麼、為什麼；override（有才寫）：哪幾檔其實會因為基金規則賣出，不照這個配置。",
    "decision": "投資決策。CIO 用第一人稱。orders：明天開盤調整什麼、為什麼；override（有才寫）：哪幾檔是碰到目標價或停損價、依規則賣出；mix：調整後的持股與現金，以及留這麼多現金或曝險的理由。",
    "watch": "什麼會改變計畫。rules：把「如果…就…」說成白話；dates：下一個要留意的日期與原因。",
    "performance": "成績單，誠實面對好壞。nav：AI 基金和 SPY 的比較；record：到期預測的命中率代表什麼。成立不到半年時，要說樣本還少。",
}

_NUM = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
_WORD = re.compile(r"[A-Za-z][A-Za-z0-9&.\-]*")


def numbers(text: str) -> list[float]:
    return [float(x.replace(",", "")) for x in _NUM.findall(text or "")]


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= max(0.051, 0.006 * abs(b))


def source_for(session: str, scene: dict) -> str:
    """The only material the narrator may use for one scene."""
    parts = ["[畫面資料]\n" + json.dumps({k: v for k, v in scene["visual"].items() if k not in ("series", "spy", "qqq", "nav")},
                                      ensure_ascii=False)]
    parts += [f"[範本旁白·{ln['speaker']}] {ln['text']}" for ln in scene["lines"]]
    d = REPORTS / session
    if scene["type"] == "debate":
        md = d / "debate" / f"{scene['visual']['ticker']}.md"
        if md.exists():
            parts.append(md.read_text(encoding="utf-8")[:9000])
    if scene["type"] in ("open", "market", "decision", "committee", "watch"):
        llm = json.loads((d / "llm.json").read_text(encoding="utf-8"))
        parts.append(f"[總經分析師]\n{llm.get('macro') or ''}")
        parts.append(f"[CIO]\n{(llm.get('cio') or {}).get('market_view', '')}\n{(llm.get('cio') or {}).get('commentary', '')}")
        if scene["type"] == "committee":
            parts.append(json.dumps((llm.get("portfolio_review") or {}).get("reviews"), ensure_ascii=False))
    return "\n\n".join(parts)


def split_long(lines: list) -> list:
    """Break lines the speech model and the subtitles cannot carry into several lines with the same cue."""
    out = []
    for ln in lines:
        if not isinstance(ln, dict) or not isinstance(ln.get("text"), str) or len(ln["text"]) <= MAX_LINE:
            out.append(ln)
            continue
        cur = ""
        pieces = []
        for part in re.split(r"(?<=[。！？；])|(?<=，)", ln["text"].strip()):
            if cur and (len(cur + part) > MAX_LINE or (cur[-1] in "。！？；" and len(cur) >= 12)):
                pieces.append(cur)
                cur = ""
            cur += part
        if cur and pieces and len(cur) < 8:
            pieces[-1] += cur
        elif cur:
            pieces.append(cur)
        out += [{**ln, "text": re.sub(r"[，；]$", "。", p)} for p in pieces]
    return out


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
    head = new.get("headline")
    if not isinstance(head, str) or not 4 <= len(head.strip()) <= MAX_HEADLINE:
        errs.append(f"headline 需要 4–{MAX_HEADLINE} 個字")
        head = ""
    total = sum(len(ln["text"]) for ln in lines if isinstance(ln.get("text"), str))
    if total > budget * 1.2:
        errs.append(f"總字數 {total} 超過預算 {budget}")
    want = [c for c in dict.fromkeys(ln.get("cue") for ln in scene["lines"]) if c]
    got = [c for c in dict.fromkeys(ln.get("cue") for ln in lines) if c]
    if want and got != want:
        errs.append(f"cue 順序需為 {want}，目前是 {got}")
    allowed = numbers(source)
    allowed += [x * 100 for x in allowed if abs(x) < 5] + [x / 100 for x in allowed]
    low = source.lower()
    v = scene.get("visual") or {}
    note = numbers(v.get("rule_note") or "")      # the level that was hit; today's target and stop are other numbers
    fresh = [x for x in (v.get("target"), v.get("stop")) if note and x and not any(_close(x, n) for n in note)]
    for text in [head, *(ln["text"] for ln in lines)]:
        for bad in FORBIDDEN:
            if bad in text:
                errs.append(f"禁用詞「{bad}」：{text}")
        for claim in CLAIMS:
            if claim in text and claim not in source:
                errs.append(f"素材沒有說「{claim}」：{text}")
        if re.search(r"先前|原先|之前|觸及|達到|碰到", text) and any(_close(n, x) for n in numbers(text) for x in fresh):
            errs.append(f"觸發賣出的是先前設定的價位（見 rule_note），不是今天新訂的目標或停損：{text}")
        for n in numbers(text):
            if n <= 10 and float(n).is_integer():
                continue   # counts and ratings such as 3 檔、信心 2
            if not any(_close(n, abs(a)) for a in allowed):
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
    if scene["type"] in FIXED:
        return scene, {"scene": scene["id"], "source": "fixed"}
    source = source_for(session, scene)
    feedback, errs = "", ["not tried"]
    for attempt in range(retries + 1):
        try:
            new = _ask(llm, session, scene, feedback)
        except (LLMUnavailable, ValueError, json.JSONDecodeError) as e:
            errs = [f"LLM 失敗：{e}"]
            if isinstance(e, LLMUnavailable) and "empty reply" not in str(e):   # an empty reply is worth another try
                break
            feedback = "輸出必須是單一 JSON 物件。"
            continue
        if isinstance(new, dict) and isinstance(new.get("lines"), list):
            new["lines"] = split_long(new["lines"])
        errs = validate(scene, new, source, BUDGET[scene["type"]])
        if not errs:
            out = deepcopy(scene)
            out["headline"] = new["headline"].strip().rstrip("。")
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
    out["headline"] = next((s["headline"] for s in out["scenes"] if s["type"] == "open"), sb.get("headline"))
    for s in out["scenes"]:
        if s["type"] == "outro":
            s["headline"] = out["headline"]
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
