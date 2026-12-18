# Backend: Intelligent Traffic Management and Coordination System

Traffic simulator for two connected junctions (A and B), three cooperating SPADE agents
that negotiate the signal plan, and a FastAPI REST API used by the Next.js dashboard.

## Folder structure

```
backend/
├── app/
│   ├── main.py              FastAPI app: database, default run, CORS, routes
│   ├── config.py            All parameters (timings, limits, ports, paths)
│   ├── db.py                SQLite storage (runs, incidents, agent_messages)
│   ├── api/
│   │   ├── routes.py        REST endpoints (/simulation, /incidents, /agents, /evaluation)
│   │   └── schemas.py       Pydantic request bodies
│   ├── services/
│   │   └── runtime.py       The live run: reset, step, incidents, fixed vs adaptive compare
│   ├── agents/
│   │   ├── monitoring_agent.py   Agent 1: monitors traffic, reads incidents, applies the plan
│   │   ├── congestion_agent.py   Agent 2: analyses congestion, reviews proposals
│   │   ├── signal_agent.py       Agent 3: proposes and revises signal plans
│   │   ├── logic.py              Congestion score, prediction, green split, review rules
│   │   ├── incident_analysis.py  Gemini incident reading with keyword fallback
│   │   ├── base.py               Shared agent class and FIPA-ACL message helper
│   │   └── platform.py           Starts the XMPP server and the three agents
│   └── simulation/
│       ├── simulator.py     Queues, signals, link between A and B, statistics
│       └── scenarios.py     normal, peak, uneven, incident
├── tests/                   Pytest tests
├── scripts/                 Evaluation, smoke test, Gemini check, first SPADE spike
├── data/                    SQLite database (created at run time)
├── results/                 Evaluation output (evaluation.md)
├── dev.ps1                  Sets up the terminal (temp folders on D:, venv)
├── requirements.txt
└── .env.example             Copy to .env and add GEMINI_API_KEY (optional)
```

## Run

From the `backend` folder in PowerShell:

```powershell
. .\dev.ps1
uvicorn app.main:app --port 8000
```

The dashboard (in `../frontend`) runs with `npm run dev` on port 3000.

## Test

```powershell
. .\dev.ps1
pytest
```

## Scripts

```powershell
python scripts\run_evaluation.py --ticks 1800 --seed 42   # fixed vs adaptive, all scenarios
python scripts\agents_smoke.py                            # agents negotiate on the peak scenario
python scripts\check_gemini.py                            # Gemini reads the sample incident reports
```

Gemini is optional: without `GEMINI_API_KEY` incident reports are read by the keyword fallback.
