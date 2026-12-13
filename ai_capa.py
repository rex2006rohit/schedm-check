"""AI CAPA suggestions using the Gemini API (google-genai).

Model names change over time. Set GEMINI_MODEL in secrets.toml if the default stops working
(check the current free model name in Google AI Studio / ai.google.dev docs).
"""
import re

DEFAULT_MODEL = "gemini-2.5-flash"

PROMPT = """Tum ek pharma GMP QA consultant ho. Sirf neeche diye gap ke basis par jawab do.

Gap (checklist question): {question}
Risk category: {category}
Unit ka jawab: {answer}
Unit ka note: {note}

Hinglish (Roman script) me, plain text me (koi markdown, star ya hash nahi), exactly ye 4 heading rakho:
Corrective action:
Preventive action:
SOP / record chahiye:
Andaza timeline:

Har heading ke neeche 2-3 chhote, practical points. Koi clause number ya regulation ka naam khud se mat banao.
Aakhri line me likho: Yeh AI suggestion hai, QA expert se verify karo."""


def _clean(text: str) -> str:
    text = re.sub(r"[*#`_]+", "", text or "")
    return text.strip()


def generate_capa(question: str, category: str, answer: str, note: str,
                  api_key: str, model: str = DEFAULT_MODEL):
    """Returns (text, error). Exactly one of them is None."""
    if not api_key:
        return None, "GEMINI_API_KEY secrets me set nahi hai."
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        prompt = PROMPT.format(question=question, category=category,
                               answer=answer, note=note or "(koi note nahi)")
        resp = client.models.generate_content(model=model or DEFAULT_MODEL, contents=prompt)
        text = _clean(getattr(resp, "text", "") or "")
        if not text:
            return None, "AI ne khali jawab diya."
        return text, None
    except Exception as e:  # network, quota, wrong model name, etc.
        return None, f"AI error: {e}"
