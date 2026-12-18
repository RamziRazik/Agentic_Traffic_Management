"""Agent 1's incident report analysis: plain-English text -> structured incident.
"""
from __future__ import annotations

import os
import re
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError

from app import BACKEND_DIR

load_dotenv(BACKEND_DIR / ".env")

DEFAULT_MODEL = "gemini-3.5-flash-lite"   # fastest model that read all test reports correctly (16 Dec 2026)
TIMEOUT_MS = 10_000    # per attempt; the Gemini API refuses deadlines under 10 s
ATTEMPTS = 2           # one retry: Gemini sometimes answers with a temporary server error (5xx)

Approach = Literal["N", "S", "E", "W"]
Severity = Literal["Low", "Medium", "High"]


class Incident(BaseModel):
    """A structured incident, as stored and applied to the simulator."""
    intersection: Literal["A", "B"]
    approach: Approach
    lanes_blocked: int = Field(ge=1, le=3)
    severity: Severity
    summary: str = Field(max_length=120)


class GeminiIncident(BaseModel):
    """What Gemini must return. 'unknown' lets it say the report does not tell."""
    intersection: Literal["A", "B", "unknown"]
    approach: Literal["N", "S", "E", "W", "unknown"]
    lanes_blocked: int = Field(ge=1, le=3)
    severity: Severity
    summary: str = Field(max_length=120)


class IncidentParseError(ValueError):
    pass


PROMPT = """You turn traffic incident reports into data for a traffic signal system.
The road network has two signalised junctions on one east-west road: junction A (west) and
junction B (east). Each junction has four approaches, named by the side of the junction the
traffic comes from: N (north side), S (south side), E (east side), W (west side).
Traffic described as "eastbound" comes from the west side (W); "westbound" from E;
"northbound" from S; "southbound" from N.

Return JSON only:
- intersection: "A" or "B" ("unknown" if the report does not say)
- approach: "N", "S", "E" or "W" ("unknown" if the report does not say)
- lanes_blocked: 1 to 3 (1 if not stated; 2 if the road is closed)
- severity: "Low" (minor, road works, debris), "Medium" (breakdown, minor accident),
  "High" (serious accident, injuries, fire, road closed, several lanes blocked)
- summary: at most 12 words, in English

Report: """


# ------------------------------------------------------------------ fallback parser
DIRECTIONS = {"north": "N", "south": "S", "east": "E", "west": "W"}
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}
WORD_NUMBERS = {"one": 1, "single": 1, "two": 2, "both": 2, "three": 3, "all": 3}
HIGH_WORDS = re.compile(r"\b(fatal|serious|major|overturn\w*|fire|injur\w*|closed|multiple vehicles|pile-?up)\b")
MEDIUM_WORDS = re.compile(r"\b(accidents?|crash(es)?|collisions?|breakdown|broken down|broke down|stalled"
                          r"|lorr(y|ies)|trucks?|bus(es)?|flood\w*)\b")


def fallback_parse(text: str) -> Incident:
    """Keyword rules: finds the junction, side, lanes and severity words in the report."""
    t = text.lower()
    # "junction A" in any case; "A junction" only with a capital letter ("a junction" is an article)
    m = (re.search(r"\b(?:junction|intersection|signal|jn)[\s\-]*([ab])\b", t)
         or re.search(r"\b([AB])[\s\-]*(?i:junction|intersection|jn)\b", text))
    if not m:
        raise IncidentParseError("say which junction (A or B), e.g. 'junction A'")
    intersection = m.group(1).upper()

    m = re.search(r"\b(north|south|east|west)(ern|bound)?\b", t)
    if not m:
        raise IncidentParseError("say which side of the junction (north, south, east or west)")
    approach = DIRECTIONS[m.group(1)]
    if m.group(2) == "bound":            # eastbound traffic comes from the west side
        approach = OPPOSITE[approach]

    m = re.search(r"\b(one|single|two|both|three|all|[1-3])\s+lanes?\b", t)
    if m:
        word = m.group(1)
        lanes = int(word) if word.isdigit() else WORD_NUMBERS[word]
    elif re.search(r"\b(road|street)\s+(is\s+)?(closed|fully blocked)\b", t):
        lanes = 2
    else:
        lanes = 1

    if lanes >= 2 or HIGH_WORDS.search(t):
        severity = "High"
    elif MEDIUM_WORDS.search(t):
        severity = "Medium"
    else:
        severity = "Low"

    summary = " ".join(text.split()[:12])
    return Incident(intersection=intersection, approach=approach, lanes_blocked=lanes,
                    severity=severity, summary=summary[:120])


# ------------------------------------------------------------------ Gemini
def gemini_parse(text: str, api_key: str, model: str) -> Incident:
    """Asks Gemini for the incident as JSON and validates it. Raises on any problem."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(
        timeout=TIMEOUT_MS, retry_options=types.HttpRetryOptions(attempts=ATTEMPTS)))
    response = client.models.generate_content(
        model=model,
        contents=PROMPT + text,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_json_schema=GeminiIncident.model_json_schema(),
            temperature=0,
        ),
    )
    answer = GeminiIncident.model_validate_json(response.text)
    if answer.intersection == "unknown" or answer.approach == "unknown":
        raise IncidentParseError("Gemini could not tell the junction or side from the report")
    return Incident(**answer.model_dump())


def analyse(text: str) -> dict:
    """Returns {"incident": Incident, "source": "gemini" | "fallback", "note": str}."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    if api_key:
        try:
            return {"incident": gemini_parse(text, api_key, model), "source": "gemini",
                    "note": f"analysed by {model}"}
        except (ValidationError, IncidentParseError) as error:
            note = f"Gemini answer not usable ({type(error).__name__}); keyword fallback used"
        except Exception as error:   # noqa: BLE001 - network, quota, key: any failure -> fallback
            note = f"Gemini unavailable ({type(error).__name__}); keyword fallback used"
    else:
        note = "no GEMINI_API_KEY set; keyword fallback used"
    try:
        incident = fallback_parse(text)
    except IncidentParseError as error:
        raise IncidentParseError(f"{error} ({note})") from None
    return {"incident": incident, "source": "fallback", "note": note}
