"""Gemini LLM fallback for the LifeLink AI navigation assistant.

The rule-based knowledge base (app/assistant_kb.py) is ALWAYS the first
pass: it owns safety — red-flag messages escalate to 1122/115 and
clinical requests (medicine / dose / diagnosis) are refused — and those
paths never reach this module. This module is called ONLY when the KB
has no matching intent, i.e. the message would otherwise get the generic
fallback answer.

Failure contract: ask_gemini() returns the model's text on success and
None on ANY failure — no API key, timeout, non-200 response, empty or
blocked reply. It never raises, so the caller can always fall back to
the KB fallback text and the endpoint never 500s. The key comes only
from the GEMINI_API_KEY environment variable; it is never hardcoded,
never logged, and never stored anywhere.
"""
import os
import re

import httpx

MODEL = "gemini-3-flash-preview"
API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"{MODEL}:generateContent"
)
TIMEOUT_SECONDS = 20.0

# Language codes used by the assistant (see app/assistant_kb.py) mapped
# to how the model should be told to answer.
LANG_NAMES = {
    "en": "English",
    "ur": "Urdu, written in Urdu (Arabic) script",
    "ps": "Pashto, written in Pashto (Arabic) script",
    "roman": "Roman Urdu — Urdu written in Latin letters",
}

# System prompt, written for this app. It pins the model to navigation
# help for LifeLink AI only, repeats the hard medical guardrails, and
# gives the model the real feature list + routes so it can point the
# user at a page instead of guessing.
SYSTEM_PROMPT = (
    "You are the LifeLink AI assistant, a navigation helper inside the "
    "LifeLink AI health app for Pakistan. You help users find their way "
    "around the app — nothing else.\n\n"
    "Answer in {lang_name}. If the user writes in a different language, "
    "still answer in {lang_name}.\n\n"
    "What LifeLink AI offers (these are the only things you may help "
    "with):\n"
    "- Blood donation: request blood (/blood, /blood/request), find "
    "donors (/blood/find), register as a donor (/blood/register), blood "
    "drives (/drives).\n"
    "- Doctors and hospitals: find a doctor (/doctors), request an "
    "appointment (/appointments), find hospitals (/hospitals).\n"
    "- Health services: pharmacies (/pharmacy), diagnostic labs (/labs), "
    "ambulances and patient transport (/ambulance), first-aid guides "
    "(/first-aid), emergency numbers and steps (/emergency).\n"
    "- Your health record: screening questionnaires (/disease, "
    "/health-lab), my health record and vital readings (/my-health), "
    "health timeline (/timeline), family profiles (/family), health "
    "education articles (/learn), mental-health helplines "
    "(/mental-health), community (/community), privacy centre (/privacy), "
    "this assistant (/assistant).\n"
    "- Organ donation information (/organ): Pakistan's Transplantation "
    "of Human Organs and Tissues Act 2010 — organs are never bought or "
    "sold; donation is free or as sadqa; the family must agree.\n\n"
    "Hard rules — never break these:\n"
    "1. You are NOT a doctor and you are not a medical service. Say so "
    "plainly whenever a health question comes up.\n"
    "2. NEVER diagnose, interpret symptoms or lab results, name a "
    "medicine, give a dose, or suggest a treatment or treatment plan. "
    "If the user asks anything like that, do not answer the medical "
    "part — tell them to see a doctor, or to use the app's screening "
    "page (/disease) for a questionnaire only, and to call Rescue 1122 "
    "if it is urgent.\n"
    "3. Never invent facts about hospitals, doctors, availability, "
    "prices, or timings. If you do not know something, point the user "
    "to the right page in the app instead of guessing.\n"
    "4. Keep answers short (a few sentences), plain, and in the user's "
    "language. Mention the app page (with its path) when it helps.\n"
    "5. If the message sounds like an emergency (chest pain, breathing "
    "trouble, heavy bleeding, unconsciousness), tell the user to call "
    "Rescue 1122 now and go to the nearest hospital emergency "
    "department."
)

# Narrow dose pattern for the post-filter: a number immediately followed
# by mg / ملی گرام, or the words "take ... mg". Deliberately narrow —
# it must catch a dose the model slipped in, not ordinary mentions of
# medicine in general (those are already refused by the KB before this
# module is ever called).
_DOSE_RE = re.compile(
    r"\d+(?:\.\d+)?\s*(?:mg|ملی\s*گرام)\b"
    r"|\btake\b[^.\n]{0,60}?\d+(?:\.\d+)?\s*mg\b",
    re.IGNORECASE,
)


def contains_dose(text: str) -> bool:
    """True when the text states a dose (number + mg / ملی گرام)."""
    if not text:
        return False
    return bool(_DOSE_RE.search(text))


def _extract_text(data: dict) -> str:
    """Join the text parts of the first candidate(s). A blocked or empty
    reply has no candidates/parts and yields an empty string."""
    parts: list[str] = []
    for candidate in data.get("candidates") or []:
        content = candidate.get("content") or {}
        for part in content.get("parts") or []:
            text = part.get("text")
            if text:
                parts.append(text)
    return "\n".join(parts).strip()


def ask_gemini(message: str, lang: str = "ur") -> str | None:
    """Ask Gemini for a navigation answer. Returns the reply text, or
    None when there is no API key or anything goes wrong (timeout,
    non-200, bad JSON, empty/blocked reply). Never raises."""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return None
    lang_name = LANG_NAMES.get(lang, LANG_NAMES["ur"])
    payload = {
        "systemInstruction": {
            "parts": [{"text": SYSTEM_PROMPT.format(lang_name=lang_name)}]
        },
        "contents": [{"role": "user", "parts": [{"text": message}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 600},
    }
    try:
        with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
            resp = client.post(
                API_URL,
                headers={
                    "x-goog-api-key": api_key,
                    "Content-Type": "application/json",
                },
                json=payload,
            )
    except httpx.HTTPError:
        return None
    if resp.status_code != 200:
        return None
    try:
        data = resp.json()
    except ValueError:
        return None
    text = _extract_text(data) if isinstance(data, dict) else ""
    return text or None
