"""Run the LLM stage on the first working backend: API chain, then GPU offload."""

import logging

from rags2riches.agents.stage import run_stage
from rags2riches.llm import kaggle_proxy
from rags2riches.llm.client import LLMClient, LLMUnavailable

log = logging.getLogger(__name__)


def run_llm_stage(bundle: dict, cfg: dict) -> dict:
    """Stage output; when every backend fails, {"failed": True, "diagnostics": [...]}."""
    diagnostics: list[str] = []
    llm = LLMClient(cfg)
    providers = llm.providers()
    if not providers:
        diagnostics.append("沒有可用的 API 來源" + (f"（{kaggle_proxy.last_error}）" if kaggle_proxy.last_error else
                                                  "（未設定 Kaggle / Gemini 憑證）"))
    else:
        try:
            llm.chat([{"role": "user", "content": "Reply with the single word OK."}],
                     max_tokens=1000, agent="health")
            out = run_stage(bundle, llm)
            out["backend"] = "api:" + ",".join(sorted(out["usage"]["by_provider"]))
            return out
        except LLMUnavailable as e:
            log.warning("no API provider available: %s", e)
            diagnostics.append(f"API 來源 {providers} 呼叫失敗：{str(e)[:200]}")
    from rags2riches.llm.offload import offload_stage   # imported lazily: only needed on failure
    for target in cfg["offload"]["order"]:
        try:
            out = offload_stage(target, bundle, cfg)
            if out:
                out["backend"] = f"offload:{target}"
                out.setdefault("errors", {})["diagnostics"] = "；".join(diagnostics)
                return out
            diagnostics.append(f"{target} 退路未設定")
        except Exception as e:   # an offload failure must never break the daily report
            log.warning("offload to %s failed: %s", target, e)
            diagnostics.append(f"{target} 退路失敗：{str(e)[:200]}")
    return {"failed": True, "diagnostics": diagnostics}
