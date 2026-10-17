"""Run the LLM stage on the first working backend: API chain, then GPU offload."""

import logging

from rags2riches.agents.stage import run_stage
from rags2riches.llm.client import LLMClient, LLMUnavailable

log = logging.getLogger(__name__)


def run_llm_stage(bundle: dict, cfg: dict) -> dict | None:
    llm = LLMClient(cfg)
    if llm.providers():
        try:
            llm.chat([{"role": "user", "content": "Reply with the single word OK."}],
                     max_tokens=1000, agent="health")
            out = run_stage(bundle, llm)
            out["backend"] = "api:" + ",".join(sorted(out["usage"]["by_provider"]))
            return out
        except LLMUnavailable as e:
            log.warning("no API provider available: %s", e)
    from rags2riches.llm.offload import offload_stage   # imported lazily: only needed on failure
    for target in cfg["offload"]["order"]:
        try:
            out = offload_stage(target, bundle, cfg)
            if out:
                out["backend"] = f"offload:{target}"
                return out
        except Exception as e:   # an offload failure must never break the daily report
            log.warning("offload to %s failed: %s", target, e)
    return None
