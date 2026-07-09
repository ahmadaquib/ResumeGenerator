import os
import re
from typing import List, Optional

OpenAI = None

LLM_ENABLED = os.getenv("LLM_ENABLED", "false").lower() in ("true", "1", "yes")
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()

_BULLET_RE = re.compile(r'^(?:\d+[.)]|[-*\u2022])\s*')

def _clean_bullet(line: str) -> str:
    """Strip leading bullet markers like *, -, 1., 2)."""
    return _BULLET_RE.sub('', line).strip()

def get_llm_suggestions(text: str) -> Optional[List[str]]:
    """
    Returns LLM-generated resume improvement suggestions.
    Returns None (not an error) when the feature is disabled or unconfigured.
    """
    if not LLM_ENABLED or not LLM_API_KEY:
        return None

    global OpenAI
    if OpenAI is None:
        try:
            from openai import OpenAI as _OAI
            OpenAI = _OAI
        except ImportError:
            return None

    try:
        client = OpenAI(api_key=LLM_API_KEY)
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "You are a helpful career advisor."},
                {"role": "user", "content": (
                    "Analyze the following resume text and suggest 3-5 specific improvements. "
                    "Focus on stronger action verbs, quantified achievements, and tighter phrasing. "
                    "Keep each suggestion short.\n\n" + text
                )},
            ],
            max_tokens=300,
            temperature=0.7,
        )
        raw = response.choices[0].message.content.strip()
        suggestions = [_clean_bullet(l) for l in raw.splitlines() if _clean_bullet(l)]
        return suggestions or [raw]

    except Exception as exc:
        print(f"LLM error: {exc}")
        return [
            "Could not load automatic suggestions. Try adding more quantified results.",
            "Use active verbs (e.g., 'Designed', 'Spearheaded', 'Optimized') at the start of each point.",
        ]
