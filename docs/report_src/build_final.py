"""Builds the final submission PDFs (report in the OUSL cover-page format, plus the appendix).

    backend\\.venv\\Scripts\\python.exe docs\\report_src\\build_final.py

Writes:
  docs/M.R.M.Ramzi_521426916_EEI6320_MiniProject_Report.pdf    (final_report.html)
  docs/M.R.M.Ramzi_521426916_EEI6320_MiniProject_Appendix.pdf  (how to run, test report, source code)
The page numbers in the Table of Contents are set in TOC_PAGES below.
"""
import html

from build_report import DOCS, HERE, PROJECT, print_pdf

NAME, REG_NO = "M.R.M. Ramzi", "521426916"
FILE_STEM = f"M.R.M.Ramzi_{REG_NO}_EEI6320_MiniProject"
TOC_PAGES = {"P1": "3", "P2": "3", "P21": "3", "P22": "4", "P3": "5", "P4": "6", "P5": "7"}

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
    "backend/app/api/schemas.py",
    "backend/app/api/routes.py",
    "backend/app/services/runtime.py",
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

HOW_TO_RUN = r"""Requirements: Windows 10/11, Python 3.13, Node.js 24, Google Chrome or Edge.
A Gemini API key is optional (without it incident reports are read by the keyword parser).

Install (once)
  backend\    python -m venv .venv
              . .\dev.ps1
              pip install -r requirements.txt
              copy .env.example .env        (then add GEMINI_API_KEY=... to .env)
  frontend\   npm install

Run (two terminals)
  backend\    . .\dev.ps1
              uvicorn app.main:app --port 8000        API docs: http://localhost:8000/docs
  frontend\   npm run dev                             dashboard: http://localhost:3000

Other commands (backend folder, after . .\dev.ps1)
  pytest                                 run the 71 automatic tests
  python scripts\run_evaluation.py       fixed vs adaptive for every scenario (30 min, seed 42)
  python scripts\check_gemini.py         check Gemini with the sample incident reports"""


def pytest_output() -> str:
    text = (HERE / "pytest_output_final.txt").read_text(encoding="utf8")
    lines = [ln for ln in text.splitlines() if not ln.startswith(("rootdir:", "configfile:", "plugins:", "platform "))]
    return html.escape("\n".join(lines))


def build_report() -> None:
    page = (HERE / "final_report.html").read_text(encoding="utf8")
    for key, value in TOC_PAGES.items():
        page = page.replace("{{%s}}" % key, value)
    built = HERE / "_final_built.html"
    built.write_text(page, encoding="utf8")
    print_pdf(built, DOCS / f"{FILE_STEM}_Report.pdf")
    built.unlink()


def build_appendix() -> None:
    code = "".join(f'<h3>{html.escape(rel)}</h3><pre class="code">{html.escape((PROJECT / rel).read_text(encoding="utf8"))}</pre>'
                   for rel in CODE_FILES)
    page = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{NAME} - {REG_NO} - Appendix</title><style>
@page {{ size: A4; margin: 16mm 15mm 17mm 15mm;
  @bottom-center {{ content: counter(page); font: 9pt Calibri, Arial, sans-serif; }} }}
html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ font-family: "Times New Roman", Times, serif; font-size: 11.5pt; color: #000; }}
h1 {{ font-size: 18pt; margin: 0 0 1mm; }}
h2 {{ font-size: 14pt; margin: 7mm 0 2mm; border-bottom: 0.8pt solid #000; padding-bottom: 1mm; break-after: avoid; }}
h3 {{ font-family: Consolas, monospace; font-size: 9pt; background: #dbe5f1; border: 0.6pt solid #9aaac0;
      padding: 1.5mm 2mm; margin: 5mm 0 0; break-after: avoid; }}
p {{ margin: 0 0 2mm; }}
pre {{ font-family: Consolas, "Courier New", monospace; font-size: 8.4pt; line-height: 1.3; white-space: pre-wrap;
       margin: 0 0 3mm; border: 0.6pt solid #9aaac0; padding: 2mm 3mm; }}
pre.code {{ font-size: 6.9pt; line-height: 1.27; border-top: none; }}
pre.tests {{ font-size: 6.9pt; line-height: 1.25; }}
.new {{ break-before: page; }}
</style></head><body>
<h1>Appendix</h1>
<p>EEI6320/EES6320 Mini Project – Intelligent Traffic Management and Coordination System<br>
{NAME} · Registration No: {REG_NO}</p>
<h2>A. How to Run the System</h2>
<pre>{html.escape(HOW_TO_RUN)}</pre>
<h2>B. Test Report</h2>
<p>Output of <b>pytest -vv</b> in the backend folder (71 tests, all passed):</p>
<pre class="tests">{pytest_output()}</pre>
<h2 class="new">C. Source Code</h2>
<p>Main source files of the backend (Python: simulator, SPADE agents, API, tests) and the dashboard (Next.js / TypeScript).
Generated UI library files (shadcn/ui) and configuration files are not included.</p>
{code}
</body></html>"""
    built = HERE / "_appendix_built.html"
    built.write_text(page, encoding="utf8")
    print_pdf(built, DOCS / f"{FILE_STEM}_Appendix.pdf")
    built.unlink()


if __name__ == "__main__":
    build_report()
    build_appendix()
