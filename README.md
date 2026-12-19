# Intelligent Traffic Management and Coordination System

Three SPADE agents (Monitoring, Congestion and Signal) control the traffic signals of two connected junctions, A and B.
The backend is Python (SPADE + FastAPI) and the dashboard is Next.js.

## Requirements

- Python 3.13
- Node.js 24
- A Gemini API key (optional: without it, incident reports are read with a simple keyword rule)

## 1. Backend (port 8000)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Put your Gemini key in `backend/.env` (`GEMINI_API_KEY=...`), then start the server:

```powershell
uvicorn app.main:app --port 8000
```

The local XMPP server that the agents use starts automatically with the backend.

## 2. Frontend (port 3000)

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:3000 in the browser.

## Using the dashboard

1. Pick a scenario (Normal, Peak hour, Uneven side road or Incident) and press Run.
2. Watch the junctions, the queues and the agent messages (FIPA-ACL) update live.
3. Report an incident in the incident panel to see the agents react.
4. Open "Fixed vs adaptive" to compare the agents with fixed-time signals.
