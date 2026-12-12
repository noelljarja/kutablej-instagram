"""Ask a language model for JSON that matches a schema.

Providers (config.yaml -> llm.provider):
  gemini  Google Gemini API, free tier. Needs GEMINI_API_KEY (from Google AI Studio).
  claude  Anthropic Claude API. Needs ANTHROPIC_API_KEY.
"""
from __future__ import annotations

import json
import re
import sys
import time


def complete_json(cfg: dict, system: str, user: str, schema: dict) -> dict:
    llm = cfg.get("llm", {})
    provider = llm.get("provider", "gemini")
    if provider == "gemini":
        return _gemini(llm, system, user, schema)
    if provider == "claude":
        return _claude(llm, system, user, schema)
    raise ValueError(f"Unknown llm.provider {provider!r} (use 'gemini' or 'claude')")


# ---------------------------------------------------------------- Gemini
def _strip_unsupported(schema):
    """Gemini's schema support is a subset of JSON Schema; drop keys it may reject."""
    if isinstance(schema, dict):
        return {k: _strip_unsupported(v) for k, v in schema.items() if k != "additionalProperties"}
    if isinstance(schema, list):
        return [_strip_unsupported(v) for v in schema]
    return schema


def _flash_models(client) -> list[str]:
    """Flash text models this key can call, newest first (used if the configured one fails)."""
    found = []
    for m in client.models.list():
        name = (m.name or "").removeprefix("models/")
        actions = m.supported_actions or []
        if ("flash" in name and "generateContent" in actions
                and not re.search(r"image|tts|audio|live|embed|thinking-exp", name)):
            found.append(name)

    def key(n):
        v = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
        stable = "preview" not in n and "exp" not in n
        return (stable, "lite" not in n, float(v.group(1)) if v else 0)  # stable, full Flash, newest
    return sorted(found, key=key, reverse=True)


def _gemini(llm: dict, system: str, user: str, schema: dict) -> dict:
    from google import genai
    from google.genai import errors, types

    client = genai.Client()  # reads GEMINI_API_KEY
    config = types.GenerateContentConfig(
        system_instruction=system,
        response_mime_type="application/json",
        response_json_schema=_strip_unsupported(schema),
        temperature=1.0,
    )
    configured = llm.get("gemini_model", "auto")
    models = list(dict.fromkeys(
        ([configured] if configured and configured != "auto" else []) + _flash_models(client)))
    if not models:
        raise RuntimeError("This GEMINI_API_KEY can't use any Gemini Flash model.")
    print(f"Gemini models to try: {models}", file=sys.stderr)

    last_err = None
    for attempt in (1, 2):
        if attempt == 2:
            print("Every Gemini model failed; waiting 60 s and trying once more.", file=sys.stderr)
            time.sleep(60)
        for model in models:
            print(f"Trying gemini model {model}", file=sys.stderr)
            try:
                response = client.models.generate_content(model=model, contents=user, config=config)
                if not response.text:
                    raise RuntimeError(f"Gemini ({model}) returned no text: {response.prompt_feedback}")
                print(f"LLM: gemini {model}", file=sys.stderr)
                return json.loads(response.text)
            except errors.APIError as e:
                # 404 retired/unknown model, 429 no (free) quota on this model, 400 unsupported
                # feature, 5xx overloaded: all worth trying another model. Bad key: stop.
                last_err = e
                print(f"  failed ({e.code}): {str(e)[:200]}", file=sys.stderr)
                if e.code in (401, 403) or "API_KEY_INVALID" in str(e) or "API key not valid" in str(e):
                    raise RuntimeError(f"Gemini rejected the API key; check the GEMINI_API_KEY secret. ({e})")
            except (RuntimeError, json.JSONDecodeError) as e:
                last_err = e
                print(f"  unusable answer: {str(e)[:200]}", file=sys.stderr)
    raise RuntimeError(f"No Gemini model worked (tried {models}): {last_err}")


# ---------------------------------------------------------------- Claude
def _claude(llm: dict, system: str, user: str, schema: dict) -> dict:
    import anthropic

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    response = client.beta.messages.create(
        model=llm.get("claude_model", "claude-opus-5-5"),
        max_tokens=16000,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_config={"effort": llm.get("claude_effort", "medium"),
                       "format": {"type": "json_schema", "schema": schema}},
        # If the main model declines, the API retries on a fallback model in the same call.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        raise RuntimeError(f"Claude declined to write this post: {response.stop_details}")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Claude's answer was cut off (max_tokens)")
    print(f"LLM: claude {response.model}", file=sys.stderr)
    return json.loads(next(b.text for b in response.content if b.type == "text"))
