"""A small, safe expression language for alpha factors.

Expressions are parsed with `ast` and evaluated against wide frames (date x ticker).
Only the variables, functions and operators listed here are allowed, so model-written
factors can never run arbitrary code. Time-series windows must be integer literals in
[1, 252], and there is no way to look into the future (no negative shifts).

Example: "cs_rank(ts_pct(close, 63)) - cs_rank(ts_std(ret, 20))"
"""

import ast

import numpy as np
import pandas as pd

VARIABLES = ("open", "high", "low", "close", "volume", "ret", "vwap", "dollar_volume")
MAX_NODES = 40
MAX_WINDOW = 252

SPEC = """變數：open, high, low, close, volume, ret（日報酬）, vwap（(high+low+close)/3）, dollar_volume（close*volume）
運算子：+ - * /、一元負號、數字常數
時間序列函數（n 為 1-252 的整數常數）：
  ts_mean(x,n) ts_std(x,n) ts_sum(x,n) ts_max(x,n) ts_min(x,n) ts_delta(x,n)=x-x[n天前]
  ts_pct(x,n)=x/x[n天前]-1  shift(x,n)=n天前的值  ts_rank(x,n)=x 在過去 n 天的百分位
  ts_zscore(x,n) ema(x,n) ts_corr(x,y,n)
橫斷面函數（每天跨股票）：cs_rank(x) 百分位、cs_zscore(x)
逐元素函數：log(x) abs(x) sign(x) sqrt(x) max(x,y) min(x,y)
限制：最多 40 個節點；不能使用未來資料。"""


class FactorError(ValueError):
    pass


def _window(node: ast.AST) -> int:
    if not (isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool)):
        raise FactorError("window must be an integer literal")
    if not 1 <= node.value <= MAX_WINDOW:
        raise FactorError(f"window {node.value} outside [1, {MAX_WINDOW}]")
    return node.value


def _cs(x: pd.DataFrame, fn: str) -> pd.DataFrame:
    if fn == "rank":
        return x.rank(axis=1, pct=True)
    return x.sub(x.mean(axis=1), axis=0).div(x.std(axis=1), axis=0)


_TS = {
    "ts_mean": lambda x, n: x.rolling(n).mean(),
    "ts_std": lambda x, n: x.rolling(n).std(),
    "ts_sum": lambda x, n: x.rolling(n).sum(),
    "ts_max": lambda x, n: x.rolling(n).max(),
    "ts_min": lambda x, n: x.rolling(n).min(),
    "ts_delta": lambda x, n: x - x.shift(n),
    "ts_pct": lambda x, n: x / x.shift(n) - 1,
    "shift": lambda x, n: x.shift(n),
    "ts_rank": lambda x, n: x.rolling(n).rank(pct=True),
    "ts_zscore": lambda x, n: (x - x.rolling(n).mean()) / x.rolling(n).std(),
    "ema": lambda x, n: x.ewm(span=n, adjust=False).mean(),
}
_UNARY = {
    "log": lambda x: np.log(x.where(x > 0)),
    "abs": lambda x: x.abs(),
    "sign": lambda x: np.sign(x),
    "sqrt": lambda x: np.sqrt(x.where(x >= 0)),
    "cs_rank": lambda x: _cs(x, "rank"),
    "cs_zscore": lambda x: _cs(x, "zscore"),
}
_BINARY_FN = {"max": np.maximum, "min": np.minimum}
FUNCTIONS = set(_TS) | set(_UNARY) | set(_BINARY_FN) | {"ts_corr"}


def validate(expr: str) -> ast.Expression:
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as e:
        raise FactorError(f"syntax error: {e.msg}") from None
    nodes = list(ast.walk(tree))
    if len(nodes) > MAX_NODES * 2:   # ast adds context nodes; this is roughly MAX_NODES user nodes
        raise FactorError("expression too complex")
    for n in nodes:
        if isinstance(n, (ast.Expression, ast.Load, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.USub, ast.UAdd)):
            continue
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            continue
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            continue
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            continue
        if isinstance(n, ast.Name) and (n.id in VARIABLES or n.id in FUNCTIONS):
            continue
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNCTIONS and not n.keywords:
            continue
        raise FactorError(f"not allowed: {ast.dump(n)[:60]}")
    return tree


def make_data(prices: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    c = prices["Close"]
    cols = c.columns
    h, lo, o, v = (prices[k].reindex(columns=cols) for k in ("High", "Low", "Open", "Volume"))
    return {"open": o, "high": h, "low": lo, "close": c, "volume": v, "ret": c.pct_change(),
            "vwap": (h + lo + c) / 3, "dollar_volume": c * v}


def evaluate(expr: str, data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    tree = validate(expr)

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.Name):
            if n.id not in VARIABLES:
                raise FactorError(f"{n.id} is a function, not a variable")
            return data[n.id]
        if isinstance(n, ast.UnaryOp):
            v = ev(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Add):
                return a + b
            if isinstance(n.op, ast.Sub):
                return a - b
            if isinstance(n.op, ast.Mult):
                return a * b
            return a / b
        if isinstance(n, ast.Call):
            fn, args = n.func.id, n.args
            if fn in _TS:
                if len(args) != 2:
                    raise FactorError(f"{fn}(x, n) takes 2 arguments")
                return _TS[fn](ev(args[0]), _window(args[1]))
            if fn == "ts_corr":
                if len(args) != 3:
                    raise FactorError("ts_corr(x, y, n) takes 3 arguments")
                return ev(args[0]).rolling(_window(args[2])).corr(ev(args[1]))
            if fn in _UNARY:
                if len(args) != 1:
                    raise FactorError(f"{fn}(x) takes 1 argument")
                return _UNARY[fn](ev(args[0]))
            if fn in _BINARY_FN:
                if len(args) != 2:
                    raise FactorError(f"{fn}(x, y) takes 2 arguments")
                return _BINARY_FN[fn](ev(args[0]), ev(args[1]))
        raise FactorError("unsupported expression")

    out = ev(tree)
    if not isinstance(out, pd.DataFrame):
        raise FactorError("expression must depend on market data")
    return out.replace([np.inf, -np.inf], np.nan)
