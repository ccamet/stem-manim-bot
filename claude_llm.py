"""Claude in the place of Gemini (Caleb, 2026-12-26: use the monthly Claude API credits for everything).

`make_client()` gives Claude when ANTHROPIC_API_KEY is set, else Gemini. SCRIPT_PROVIDER=gemini or claude picks one by hand. The Claude client takes the
same call as Gemini's (`client.interactions.create(...)` -> `.output_text`), so the code around it works with both. When the credits are used up or the key
is refused, it goes on with Gemini if there is a GEMINI_API_KEY. Every call prints what it cost, and a run stops before its next call once it has used
CLAUDE_RUN_LIMIT dollars (default 3). The same file is in all four video bots: change it in all of them.
`python claude_llm.py` = one tiny call that shows the key works (well under a cent).
"""
from __future__ import annotations

import os
import threading
from types import SimpleNamespace

DEFAULT_MODEL = "claude-opus-5-6"
PRICES = {"claude-opus-5-6": (4.0, 20.0), "claude-sonnet-5-6": (2.0, 10.0)}   # dollars per million tokens, in and out (2026-12)
SEARCH_PRICE = 0.01        # dollars per web search
MAX_SEARCHES = 10          # what earlier searches found is read from the cache: five cost $0.29, but gave only 3 topics instead of 12
CACHE_READ = 0.05          # share of the normal price for what was read before


class ClaudeClient:
    def __init__(self, sdk=None):
        import anthropic
        self.sdk = sdk or anthropic.Anthropic(timeout=600)
        self.model = os.environ.get("CLAUDE_MODEL") or DEFAULT_MODEL
        self.limit = float(os.environ.get("CLAUDE_RUN_LIMIT") or 3)
        self.spent = 0.0
        self.backup = None             # Gemini, once Claude's credits are gone
        self.lock = threading.Lock()   # some bots ask two things at once
        self.interactions = SimpleNamespace(create=self.create)

    def create(self, **asked):
        """Takes Gemini's arguments. The model (a Gemini name), temperature and timeout are only used if Gemini has to take over."""
        import anthropic
        if not self.backup:
            try:
                return self._ask(**asked)
            except (anthropic.AuthenticationError, anthropic.PermissionDeniedError, anthropic.BadRequestError) as e:
                if isinstance(e, anthropic.BadRequestError) and "credit balance" not in str(e).lower():
                    raise
                if not os.environ.get("GEMINI_API_KEY"):
                    raise
                print(f"  [CLAUDE] can't be used ({str(e)[:160]}), going on with Gemini")
                self.backup = _gemini()
        return self.backup.interactions.create(**asked)

    def _ask(self, *, input: str, system_instruction: str = "", generation_config: dict | None = None, response_format: dict | None = None,
             tools: list | None = None, **_gemini_only):
        from anthropic import transform_schema
        if self.spent >= self.limit:
            raise SystemExit(f"[CLAUDE] this run already used ${self.spent:.2f}, the limit is ${self.limit:.2f} (CLAUDE_RUN_LIMIT)")
        output = {"effort": (generation_config or {}).get("thinking_level", "medium")}
        if response_format:
            output["format"] = {"type": "json_schema", "schema": transform_schema(response_format["schema"])}
        ask = {"model": self.model, "max_tokens": 32000, "output_config": output, "messages": [{"role": "user", "content": input}],
               "betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
        if system_instruction:
            ask["system"] = system_instruction
        if tools:
            ask["tools"] = [{"type": "web_search_20260318", "name": "web_search", "max_uses": MAX_SEARCHES}]
            ask["cache_control"] = {"type": "ephemeral"}
        text = ""
        for _ in range(6):   # a long search can pause; sending the answer so far back lets it go on
            with self.sdk.beta.messages.stream(**ask) as stream:
                r = stream.get_final_message()
            self._count(r)
            parts = [b.text for b in r.content if b.type == "text"]
            text = (parts[-1] if parts else "") if response_format else text + "".join(parts)
            if r.stop_reason != "pause_turn":
                break
            ask["messages"] = [*ask["messages"], {"role": "assistant", "content": r.content}]
            if getattr(r, "container", None):
                ask["container"] = r.container.id
        if r.stop_reason != "end_turn":
            raise RuntimeError(f"Claude gave no usable answer ({r.stop_reason})")
        return SimpleNamespace(output_text=text)

    def _count(self, r) -> None:
        u, (inp, out) = r.usage, PRICES.get(self.model, PRICES[DEFAULT_MODEL])
        searches = getattr(getattr(u, "server_tool_use", None), "web_search_requests", 0) or 0
        cost = ((u.input_tokens + 1.25 * (u.cache_creation_input_tokens or 0) + CACHE_READ * (u.cache_read_input_tokens or 0)) * inp + u.output_tokens * out) / 1e6 + searches * SEARCH_PRICE
        with self.lock:
            self.spent += cost
            print(f"  [CLAUDE] {u.input_tokens} in, {u.cache_read_input_tokens or 0} from cache, {u.output_tokens} out{f', {searches} searches' if searches else ''}: about ${cost:.3f}, run so far ${self.spent:.2f}")


def _gemini():
    from google import genai
    return genai.Client()


def provider() -> str:
    """claude, gemini, or whatever SCRIPT_PROVIDER says (some bots also know "template")."""
    return (os.environ.get("SCRIPT_PROVIDER") or "").strip().lower() or ("claude" if os.environ.get("ANTHROPIC_API_KEY") else "gemini")


_shared = None


def make_client():
    """One Claude client per run, so the spending limit counts every call."""
    global _shared
    if provider() != "claude":
        print("[LLM] Gemini")
        return _gemini()
    if _shared is None:
        _shared = ClaudeClient()
        print(f"[LLM] Claude ({_shared.model}), limit ${_shared.limit:.2f} for this run")
    return _shared


if __name__ == "__main__":
    print(ClaudeClient().interactions.create(input="Say in five words or fewer that you are ready to write jokes about basketball.", generation_config={"thinking_level": "low"}).output_text)
