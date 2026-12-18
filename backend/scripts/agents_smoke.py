"""Quick check that the three SPADE agents run the peak scenario and negotiate.

Run from the backend folder:  .venv\\Scripts\\python.exe scripts\\agents_smoke.py
"""
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.platform import get_platform  # noqa: E402
from app.simulation import Simulator  # noqa: E402


def main() -> None:
    start = time.time()
    platform = get_platform()
    print(f"platform started in {time.time() - start:.1f} s")
    sim = Simulator("peak", mode="adaptive")
    start = time.time()
    platform.run_adaptive(sim, 600)
    print(f"600 s simulated in {time.time() - start:.1f} s: {sim.summary()}")
    print(Counter(m["message_type"] for m in platform.messages))
    for m in platform.messages[:6]:
        print(m["id"], m["sender"], "->", m["receiver"], m["performative"], m["message_type"], m["conversation_id"])
    rejects = [m for m in platform.messages if m["message_type"] == "REJECT"]
    if rejects:
        print("first reject:", rejects[0]["content"]["reason"])
    platform.stop()


if __name__ == "__main__":
    main()
