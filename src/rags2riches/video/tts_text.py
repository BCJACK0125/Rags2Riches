"""Written narration -> text a TTS model reads correctly (numbers, percentages, symbols, acronyms).

Stdlib only: it also runs inside the Kaggle speech kernel. The subtitles keep the written form.
"""

import re

_D = "零一二三四五六七八九"
_UNITS = ["", "十", "百", "千"]
_BIG = ["", "萬", "億", "兆"]

LEXICON = {   # acronyms that TTS models mangle; spaced letters are read as letters
    "VIX": "威克斯", "SPY": "S P Y", "QQQ": "Q Q Q", "PEG": "P E G", "ATR": "A T R", "RSI": "R S I",
    "MACD": "M A C D", "CIO": "C I O", "AI": "A I", "ETF": "E T F", "EPS": "E P S", "HBM": "H B M",
    "PE": "本益比", "Beta": "貝塔", "BETA": "貝塔", "CPI": "C P I", "GDP": "G D P", "FOMC": "F O M C",
    "NAV": "淨值", "IPO": "I P O",
}


def _int_zh(n: int) -> str:
    if n == 0:
        return "零"
    parts, zero_pending = [], False
    for g in range(3, -1, -1):          # groups of 4 digits, 兆 億 萬 個
        chunk = (n // 10 ** (4 * g)) % 10000
        if chunk == 0:
            zero_pending = bool(parts)
            continue
        text = ""
        for i in range(3, -1, -1):
            d = (chunk // 10 ** i) % 10
            if d == 0:
                text += "零" if text and not text.endswith("零") and chunk % 10 ** i else ""
                continue
            text += _D[d] + _UNITS[i]
        if text.startswith("一十") and not parts:
            text = text[1:]
        if zero_pending or (parts and chunk < 1000):
            text = "零" + text
        parts.append(text + _BIG[g])
        zero_pending = False
    out = "".join(parts)
    return out.replace("零零", "零").rstrip("零") or "零"


def number_zh(s: str) -> str:
    """'878.84' -> 八百七十八點八四; '2.0' -> 二點零; '1,200' -> 一千二百."""
    s = s.replace(",", "")
    whole, _, frac = s.partition(".")
    out = _int_zh(int(whole)) if whole else "零"
    if frac:
        out += "點" + "".join(_D[int(c)] for c in frac)
    return out


def _digits_zh(s: str) -> str:
    return "".join(_D[int(c)] for c in s)


def speak(text: str) -> str:
    t = text
    t = re.sub(r"(\d{4})年", lambda m: _digits_zh(m.group(1)) + "年", t)                     # 2026年 -> 二零二六年
    t = re.sub(r"(\d+(?:\.\d+)?)\s*[-~–]\s*(\d+(?:\.\d+)?)", r"\1到\2", t)                # 235-245 -> 235到245
    t = re.sub(r"(\d+)\s*/\s*(\d+)", lambda m: f"{number_zh(m.group(2))}分之{number_zh(m.group(1))}", t)
    t = re.sub(r"[-−﹣]\s*(\d+(?:[.,]\d+)*)\s*%", lambda m: f"負百分之{number_zh(m.group(1))}", t)
    t = re.sub(r"\+?\s*(\d+(?:[.,]\d+)*)\s*%", lambda m: f"百分之{number_zh(m.group(1))}", t)
    t = re.sub(r"\$\s*(\d+(?:[.,]\d+)*)", lambda m: f"{number_zh(m.group(1))}美元", t)
    t = re.sub(r"(\d+(?:[.,]\d+)*)\s*([億萬])", lambda m: f"{number_zh(m.group(1))}{m.group(2)}", t)
    t = re.sub(r"(?<![A-Za-z])(SMA|EMA)\s*(\d+)", lambda m: f"{number_zh(m.group(2))}日均線", t)
    t = re.sub(r"[-−﹣](\d+(?:\.\d+)?)", lambda m: "負" + number_zh(m.group(1)), t)
    t = re.sub(r"\d+(?:,\d{3})*(?:\.\d+)?", lambda m: number_zh(m.group(0)), t)
    for word in sorted(LEXICON, key=len, reverse=True):
        t = re.sub(rf"(?<![A-Za-z]){word}(?![a-z])", LEXICON[word], t)
    t = re.sub(r"(?<![十零])二(?=[百千萬億個檔天週位倍筆家項次名張條隻間])", "兩", t)   # 兩百、兩檔 (Taiwan usage)
    t = t.replace("%", "百分比").replace("&", "和").replace("~", "到")
    return re.sub(r"[ \t]+", " ", t).strip()


if __name__ == "__main__":
    for sample in ["SPY五日跌2%，QQQ更重摔5.5%", "現價452元，目標價 878.84", "信心2/5，風控上限2.0%", "VIX彈到20，十年期殖利率5.10%",
                   "支撐313元，跌破235-245元", "AI基金淨值100,000元，成長57.7%，自由現金流92億美元", "10月16號", "-0.184 與 2026年 3,400",
                   "SMA200正乖離率高達73.66%", "2026年10月16日，淨值$100,000"]:
        print(sample, "→", speak(sample))
