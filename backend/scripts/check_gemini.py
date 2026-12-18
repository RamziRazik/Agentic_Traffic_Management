"""Checks that Gemini reads incident reports (run before the demo).

Run from the backend folder:  .venv\\Scripts\\python.exe scripts\\check_gemini.py
Each report shows the result and whether it came from Gemini or the keyword fallback.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.incident_analysis import IncidentParseError, analyse  # noqa: E402

REPORTS = [
    "Lorry broken down on the east side of junction A, one lane blocked",
    "Serious crash with injuries at the northern entrance of junction B",
    "A bus has stopped coming into the first junction from the west",          # no "A": Gemini must infer
    "Eastbound traffic at the second junction is held up by road works",       # eastbound -> W, second -> B
    "Something happened somewhere",                                             # nothing usable
]


def main() -> None:
    for text in REPORTS:
        start = time.time()
        try:
            result = analyse(text)
            inc = result["incident"]
            print(f"[{result['source']:8}] {inc.intersection}.{inc.approach} lanes={inc.lanes_blocked} "
                  f"{inc.severity:6} ({time.time() - start:.1f} s) <- {text}")
            print(f"           note: {result['note']}; summary: {inc.summary}")
        except IncidentParseError as error:
            print(f"[rejected] {error} ({time.time() - start:.1f} s) <- {text}")


if __name__ == "__main__":
    main()
