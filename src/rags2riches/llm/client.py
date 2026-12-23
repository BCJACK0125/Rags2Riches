"""OpenAI-compatible chat client with a provider fallback chain and a budget guard."""

import json
import logging
import os
import re
import threading
import time

import requests

from rags2riches.llm import kaggle_proxy

log = logging.getLogger(__name__)


class LLMUnavailable(RuntimeError):
    """No provider could serve the request."""


class BudgetExceeded(RuntimeError):
    """The daily LLM budget would be exceeded."""


def _expand(value: str) -> str:
    return re.sub(r"\$\{(\w+)\}", lambda m: os.getenv(m.group(1), ""), value or "")


def _provider_endpoint(name: str) -> tuple[str, str] | None:
    """(base_url, api_key) or None when the provider is not configured."""
    if name == "kaggle":
        if not (os.getenv("KAGGLE_USERNAME") or os.path.exists(os.path.expanduser("~/.kaggle/kaggle.json"))
                or os.getenv("MODEL_PROXY_API_KEY")):
            return None
        if not kaggle_proxy.ensure_credentials():
            return None
        return os.environ["MODEL_PROXY_URL"].rstrip("/") + "/openapi", os.environ["MODEL_PROXY_API_KEY"]
    if name == "gemini":
        key = os.getenv("GEMINI_API_KEY")
        return ("https://generativelanguage.googleapis.com/v1beta/openai", key) if key else None
    if name == "local":
        base = os.getenv("LLM_BASE_URL")
        return (base.rstrip("/"), os.getenv("LLM_API_KEY", "none")) if base else None
    raise ValueError(f"unknown provider {name}")


def extract_json(text: str) -> dict:
    """Parse the first JSON object in a model reply (tolerates code fences and prose)."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.S)
    if fence:
        text = fence.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object in reply")
    return json.loads(text[start:end + 1], strict=False)   # allow raw newlines inside strings


class LLMClient:
    def __init__(self, cfg: dict, budget_usd: float | None = None):
        self.cfg = cfg
        self.budget = budget_usd if budget_usd is not None else cfg["daily_budget_usd"]
        self.spent = 0.0
        self.usage: list[dict] = []
        self.dead: set[str] = set()
        self._streak: dict[str, int] = {}        # consecutive failed calls per provider
        self._optional_fail: dict[str, int] = {}  # consecutive failures per optional agent
        self._lock = threading.Lock()
        self._endpoints: dict[str, tuple[str, str] | None] = {}

    # ------------------------------------------------------------ helpers
    def _endpoint(self, provider: str) -> tuple[str, str] | None:
        if provider == "kaggle" or provider not in self._endpoints:
            # Kaggle keys expire after an hour; refresh lazily.
            self._endpoints[provider] = _provider_endpoint(provider)
        return self._endpoints[provider]

    def _price(self, model: str) -> dict:
        prices = self.cfg.get("prices", {})
        return prices.get(model, prices.get("default", {"input": 0.0, "output": 0.0}))

    def providers(self) -> list[str]:
        return [p for p in self.cfg["providers"] if p not in self.dead and self._endpoint(p)]

    @property
    def remaining(self) -> float:
        return self.budget - self.spent

    # ------------------------------------------------------------ calls
    def _post(self, base: str, key: str, body: dict, timeout: float = 300) -> dict:
        r = requests.post(f"{base}/chat/completions", json=body, timeout=timeout,
                          headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        if r.status_code >= 400:
            raise requests.HTTPError(f"{r.status_code}: {r.text[:300]}", response=r)
        return r.json()

    def chat(self, messages: list[dict], tier: str = "quick", agent: str = "", ticker: str | None = None,
             max_tokens: int | None = None, optional: bool = False) -> str:
        """One completion. `optional` agents fail fast (one attempt, no other provider) and can never
        mark a provider dead; after 3 failures in a row an optional agent is switched off for the run."""
        max_tokens = max_tokens or self.cfg["max_tokens"][tier]
        timeout = self.cfg.get("timeouts", {}).get(tier, 300)
        attempts = 1 if optional else 3
        if optional and self._optional_fail.get(agent, 0) >= 3:
            raise LLMUnavailable(f"{agent} switched off after repeated failures")
        last_error = None
        for provider in self.cfg["providers"]:
            if provider in self.dead:
                continue
            endpoint = self._endpoint(provider)
            if not endpoint:
                continue
            model = _expand(self.cfg["tiers"][tier].get(provider, ""))
            if not model:
                continue
            reserve = max_tokens * self._price(model)["output"] / 1e6
            with self._lock:
                if self.spent + reserve > self.budget:
                    raise BudgetExceeded(f"spent ${self.spent:.2f} of ${self.budget:.2f}")
            body = {"model": model, "messages": messages, "max_tokens": max_tokens}
            request_problem = False
            for attempt in range(attempts):
                t0 = time.time()
                try:
                    data = self._post(*endpoint, body, timeout)
                    text = (data["choices"][0].get("message") or {}).get("content") or ""   # message can be null (refusal, length)
                    self._record(provider, model, tier, agent, ticker, data.get("usage") or {}, time.time() - t0)
                    if not text.strip():
                        raise ValueError("empty reply")
                    self._streak[provider] = 0
                    self._optional_fail[agent] = 0
                    return re.sub(r"<think>.*?</think>\s*", "", text, flags=re.S).strip()
                except requests.HTTPError as e:
                    last_error = e
                    status = e.response.status_code if e.response is not None else 0
                    if status in (401, 403) and provider == "kaggle" and attempt == 0:
                        os.environ.pop("MODEL_PROXY_EXPIRY_TIME", None)   # force a fresh key
                        endpoint = self._endpoint(provider) or endpoint
                        continue
                    if status == 429 or status >= 500:
                        if attempt + 1 < attempts:
                            time.sleep(5 * (attempt + 1) ** 2)
                        continue
                    request_problem = status not in (401, 403)
                    break   # other 4xx: this request is the problem; try the next provider
                except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as e:
                    last_error = e
                    if attempt + 1 < attempts:
                        time.sleep(3 * (attempt + 1))
            log.warning("provider %s failed for %s/%s: %s", provider, agent, ticker, last_error)
            if optional:
                with self._lock:
                    self._optional_fail[agent] = self._optional_fail.get(agent, 0) + 1
                raise LLMUnavailable(str(last_error))
            if not request_problem:
                with self._lock:
                    self._streak[provider] = self._streak.get(provider, 0) + 1
                    if self._streak[provider] >= 2:   # one bad call is not an outage
                        self.dead.add(provider)
        raise LLMUnavailable(str(last_error))

    def chat_json(self, messages: list[dict], **kw) -> dict:
        text = self.chat(messages, **kw)
        try:
            return extract_json(text)
        except ValueError:
            retry = messages + [{"role": "assistant", "content": text},
                                {"role": "user", "content": "上一則回覆不是有效的 JSON。請只輸出一個符合要求格式的 JSON 物件，不要其他文字。"}]
            return extract_json(self.chat(retry, **kw))

    def _record(self, provider, model, tier, agent, ticker, usage, seconds) -> None:
        cost_info = usage.get("cost") or {}
        if cost_info:
            cost = (cost_info.get("input_tokens_cost_nanodollars", 0)
                    + cost_info.get("output_tokens_cost_nanodollars", 0)) / 1e9
        else:
            p = self._price(model)
            cost = (usage.get("prompt_tokens", 0) * p["input"] + usage.get("completion_tokens", 0) * p["output"]) / 1e6
        with self._lock:
            self.spent += cost
            self.usage.append({"provider": provider, "model": model, "tier": tier, "agent": agent, "ticker": ticker,
                               "input_tokens": usage.get("prompt_tokens", 0),
                               "output_tokens": usage.get("completion_tokens", 0),
                               "cost_usd": round(cost, 6), "seconds": round(seconds, 1)})

    def summary(self) -> dict:
        by_provider: dict[str, dict] = {}
        for u in self.usage:
            s = by_provider.setdefault(u["provider"], {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0})
            s["calls"] += 1
            s["input_tokens"] += u["input_tokens"]
            s["output_tokens"] += u["output_tokens"]
            s["cost_usd"] = round(s["cost_usd"] + u["cost_usd"], 4)
        return {"spent_usd": round(self.spent, 4), "budget_usd": self.budget, "calls": len(self.usage),
                "by_provider": by_provider}
