"""Fixed-time vs adaptive (SPADE agents) for every scenario, with the same seed and duration.

Run from the backend folder:  .venv\\Scripts\\python.exe scripts\\run_evaluation.py [--ticks 1800] [--seed 42]
Writes results/evaluation.md (for the report) and saves every run in the SQLite database.
"""
import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import BACKEND_DIR, config, db  # noqa: E402
from app.agents.platform import get_platform  # noqa: E402
from app.simulation import SCENARIOS, Simulator  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ticks", type=int, default=1800, help="simulated seconds per run (default 30 min)")
    parser.add_argument("--seed", type=int, default=config.DEFAULT_SEED)
    args = parser.parse_args()

    conn = db.connect()
    platform = get_platform()
    rows = []
    for name in SCENARIOS:
        fixed = Simulator(name, args.seed, "fixed")
        fixed.run(args.ticks)

        platform.new_run()
        first = len(platform.messages)
        adaptive = Simulator(name, args.seed, "adaptive")
        platform.run_adaptive(adaptive, args.ticks)
        counts = Counter(m["message_type"] for m in platform.messages[first:])

        for sim in (fixed, adaptive):
            run_id = db.create_run(conn, name, sim.mode, args.seed)
            db.save_run_summary(conn, run_id, sim.summary())
        f, a = fixed.summary(), adaptive.summary()
        change = 100 * (a["average_wait"] - f["average_wait"]) / f["average_wait"]
        rows.append((SCENARIOS[name]["label"], f, a, change, counts))
    platform.stop()
    conn.close()

    lines = [
        f"# Fixed-time vs adaptive signal control",
        "",
        f"Each run: {args.ticks} simulated seconds, random seed {args.seed} (same traffic for both modes).",
        "",
        "| Scenario | Avg wait fixed (s) | Avg wait adaptive (s) | Change | Waiting at end fixed / adaptive "
        "| Max queue fixed / adaptive | Throughput fixed / adaptive | Decisions | Rejected proposals |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for label, f, a, change, counts in rows:
        lines.append(
            f"| {label} | {f['average_wait']} | {a['average_wait']} | {change:+.0f}% "
            f"| {f['vehicles_waiting']} / {a['vehicles_waiting']} | {f['max_queue']} / {a['max_queue']} "
            f"| {f['throughput']} / {a['throughput']} | {counts['SIGNAL_PLAN']} | {counts['REJECT']} |")
    text = "\n".join(lines) + "\n"
    out = BACKEND_DIR / "results" / "evaluation.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text)
    print(f"Saved to {out} and {config.DB_PATH}")


if __name__ == "__main__":
    main()
