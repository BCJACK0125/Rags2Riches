"""Turn the CIO's JSON into AI-fund target weights, enforcing the risk manager's caps."""

import logging

import pandas as pd

from rags2riches.fund.manager import apply_limits
from rags2riches.fund.portfolio import Portfolio

log = logging.getLogger(__name__)


def cio_targets(cio: dict, debates: dict, port: Portfolio, close: pd.Series, sectors: dict[str, str],
                cfg: dict) -> dict[str, dict]:
    held = port.weights(close)
    pos = port.positions.set_index("ticker")
    targets: dict[str, dict] = {}
    for item in cio.get("target_portfolio") or []:
        t = str(item.get("ticker", "")).upper().strip()
        try:
            w = float(item.get("weight") or 0)
        except (TypeError, ValueError):
            continue
        if t in cfg.get("core_etfs", []):
            targets[t] = {"weight": max(w, 0.0), "reason": str(item.get("reason", "核心部位"))[:200]}
            continue
        if t not in debates and t not in held:
            log.info("CIO picked %s without research today; ignored", t)
            continue
        if t in debates:
            risk = debates[t]["risk"]
            cap = risk["max_weight"] if risk["approved"] else 0.0
            if w > cap:
                log.info("%s weight %.3f capped to risk limit %.3f", t, w, cap)
                w = cap
        stop = item.get("stop") or (debates[t]["risk"].get("stop_price") if t in debates else None)
        target = item.get("target") or (debates[t]["verdict"].get("target_price") if t in debates else None)
        price = close.get(t)
        if stop is not None and price is not None and not (0.3 * price < float(stop) < price):
            stop = None
        if target is not None and price is not None and not (price < float(target) < 3 * price):
            target = None
        targets[t] = {"weight": max(w, 0.0), "reason": str(item.get("reason", ""))[:200],
                      "stop": stop, "target": target}
    # Holdings the CIO did not mention: researched today -> exit; not researched -> keep as is.
    for t, w in held.items():
        if t in targets:
            continue
        if t in debates or t in cfg.get("core_etfs", []):
            targets[t] = {"weight": 0.0, "reason": "CIO 未列入目標組合"}
        else:
            targets[t] = {"weight": w, "reason": "維持（今日未重新研究）",
                          "stop": pos.loc[t, "stop"] if t in pos.index else None,
                          "target": pos.loc[t, "target"] if t in pos.index else None}
    for spec in targets.values():   # NaN from CSV -> None for JSON
        for k in ("stop", "target"):
            if spec.get(k) is not None and pd.isna(spec[k]):
                spec[k] = None
            elif spec.get(k) is not None:
                spec[k] = round(float(spec[k]), 2)
    return apply_limits(targets, sectors, cfg)
