"""AI integration package using Google Gemini API with local analytics fallback."""

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any


def call_gemini_json(prompt: str) -> tuple[dict[str, Any] | None, str]:
    """Call Google Gemini API and parse JSON response. Returns (parsed_dict, model_label)."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model_name = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"

    if not api_key or "your-google-gemini-api-key" in api_key:
        return None, "market-analytics-engine"

    # Try official google-genai SDK first if installed
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(model=model_name, contents=prompt)
        raw_text = (response.text or "").strip()
        parsed = _extract_json_block(raw_text)
        if parsed is not None:
            return parsed, model_name
    except ImportError:
        pass
    except Exception:
        pass

    # Standard library HTTP fallback to Gemini REST API
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.3,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = _extract_json_block(text)
        if parsed is not None:
            return parsed, model_name
    except (urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError, TimeoutError):
        pass

    return None, "market-analytics-engine"


def _extract_json_block(text: str) -> dict[str, Any] | None:
    """Extract JSON object from plain or markdown-fenced Gemini text."""
    if not text:
        return None
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        brace_match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if brace_match:
            try:
                obj = json.loads(brace_match.group(0))
                return obj if isinstance(obj, dict) else None
            except json.JSONDecodeError:
                return None
        return None
