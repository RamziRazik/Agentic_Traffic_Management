"""Builds the submission PDFs.

    backend\\.venv\\Scripts\\python.exe docs\\report_src\\build_report.py

1. Put your name and registration number in docs/report_src/student.json:
       {"name": "A. B. Perera", "reg_no": "123456786"}
2. (Optional) refresh the test output first:  cd backend ; pytest -v > ..\\docs\\report_src\\pytest_output.txt
Writes docs/Mini_Project_Report.pdf and docs/Appendix_C_Source_Code.pdf (headless Chrome).
"""
import html
import json
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent
PROJECT = DOCS.parent
TMP = PROJECT / ".tmp"
CHROME = [Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
          Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")]

CODE_FILES = [
    "backend/app/config.py",
    "backend/app/simulation/scenarios.py",
    "backend/app/simulation/simulator.py",
    "backend/app/agents/base.py",
    "backend/app/agents/logic.py",
    "backend/app/agents/monitoring_agent.py",
    "backend/app/agents/congestion_agent.py",
    "backend/app/agents/signal_agent.py",
    "backend/app/agents/incident_analysis.py",
    "backend/app/agents/platform.py",
    "backend/app/db.py",
    "backend/app/main.py",
    "backend/scripts/run_evaluation.py",
    "backend/tests/test_agent_logic.py",
    "backend/tests/test_agents_spade.py",
    "backend/tests/test_incidents.py",
    "backend/tests/test_simulator.py",
    "backend/tests/test_api.py",
    "frontend/lib/api.ts",
    "frontend/lib/traffic.ts",
    "frontend/app/page.tsx",
    "frontend/components/dashboard/road-map.tsx",
    "frontend/components/dashboard/agent-log.tsx",
    "frontend/components/dashboard/incident-panel.tsx",
    "frontend/components/dashboard/compare-panel.tsx",
    "frontend/components/dashboard/charts.tsx",
]


def student() -> dict:
    f = HERE / "student.json"
    data = json.loads(f.read_text(encoding="utf8")) if f.exists() else {}
    return {"name": data.get("name") or "[Your name]", "reg_no": data.get("reg_no") or "[Registration number]"}


def pytest_output() -> str:
    text = (HERE / "pytest_output.txt").read_text(encoding="utf8")
    lines = [ln for ln in text.splitlines() if not ln.startswith(("rootdir:", "configfile:", "plugins:"))]
    text = "\n".join(lines).replace(str(PROJECT / "backend"), r"...\backend")
    return html.escape(text)


def print_pdf(src: Path, out: Path) -> None:
    chrome = next(c for c in CHROME if c.exists())
    TMP.mkdir(exist_ok=True)
    env = {**os.environ, "TEMP": str(TMP), "TMP": str(TMP)}
    subprocess.run([str(chrome), "--headless=new", "--disable-gpu", f"--user-data-dir={TMP / 'chrome'}",
                    "--no-pdf-header-footer", f"--print-to-pdf={out}", src.as_uri()],
                   check=True, env=env, capture_output=True)
    print("wrote", out.relative_to(PROJECT))


def build_report(who: dict) -> None:
    page = (HERE / "report.html").read_text(encoding="utf8")
    page = (page.replace("{{NAME}}", html.escape(who["name"])).replace("{{REG_NO}}", html.escape(who["reg_no"]))
            .replace("{{PYTEST_OUTPUT}}", pytest_output()))
    if not who["name"].startswith("["):
        page = page.replace('class="fill"', "")      # no yellow marking once real details are in
    built = HERE / "_report_built.html"
    built.write_text(page, encoding="utf8")
    print_pdf(built, DOCS / "Mini_Project_Report.pdf")
    built.unlink()


def build_code_appendix(who: dict) -> None:
    parts = []
    for rel in CODE_FILES:
        code = (PROJECT / rel).read_text(encoding="utf8")
        parts.append(f'<h2>{html.escape(rel)}</h2><pre>{html.escape(code)}</pre>')
    footer = f"EEI6320/EES6320 Mini Project · Appendix C · {who['reg_no']} · {who['name']}"
    page = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Appendix C - Source Code</title><style>
@page {{ size: A4; margin: 13mm 12mm 15mm 12mm;
  @bottom-left {{ content: "{html.escape(footer)}"; font: 7pt Arial, sans-serif; color: #6b7a90; }}
  @bottom-right {{ content: "Page " counter(page); font: 7pt Arial, sans-serif; color: #6b7a90; }} }}
body {{ font-family: Arial, Helvetica, sans-serif; color: #26323f; }}
h1 {{ font-size: 15pt; color: #1b3350; margin: 0 0 4pt; }}
h2 {{ font-size: 9.5pt; color: #fff; background: #1b3350; padding: 3pt 6pt; margin: 10pt 0 0; page-break-after: avoid; }}
pre {{ font-family: Consolas, monospace; font-size: 6.9pt; line-height: 1.28; white-space: pre-wrap; margin: 0;
      border: 0.5pt solid #d5dde8; border-top: none; padding: 4pt 6pt; }}
p {{ font-size: 8.5pt; }}
</style></head><body>
<h1>Appendix C – Source Code</h1>
<p>Intelligent Traffic Management and Coordination System · {html.escape(who['name'])} · {html.escape(who['reg_no'])}<br>
Main source files of the backend (Python: simulator, SPADE agents, API, tests) and the dashboard (Next.js / TypeScript).
Generated UI library files (shadcn/ui) and configuration files are not included.</p>
{''.join(parts)}
</body></html>"""
    built = HERE / "_code_built.html"
    built.write_text(page, encoding="utf8")
    print_pdf(built, DOCS / "Appendix_C_Source_Code.pdf")
    built.unlink()


if __name__ == "__main__":
    who = student()
    build_report(who)
    build_code_appendix(who)
    if who["name"].startswith("["):
        print("NOTE: name / registration number not set; fill docs/report_src/student.json and run again.")
