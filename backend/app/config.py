from app import BACKEND_DIR

# Time and flow
TICK_SECONDS = 1                # 1 tick = 1 second
DISCHARGE_RATE = 0.5            # vehicles per second per green approach (1 every 2 s)
INCIDENT_FACTOR = 0.5           # discharge is halved when an incident blocks a lane
ALL_RED_SECONDS = 2             # clearance gap after each green phase

# Road link between intersections A and B
LINK_TRAVEL_TIME = 10           # seconds from leaving A to reaching B's stop line (and back)
LINK_CAPACITY = 20              # vehicles the link can hold (moving + queued) before spill-back

# Signal timing
FIXED_GREEN = 30                # fixed-time baseline: 30 s NS / 30 s EW
MIN_GREEN = 10
MAX_GREEN = 50
MIN_CYCLE = 40
MAX_CYCLE = 90

# Agent rules (Plan v4, Section 5)
CONGESTION_LEVELS = ((10, "Low"), (20, "Moderate"), (40, "High"))   # score below limit -> level; else Severe
HISTORY_CYCLES = 3              # moving-average window for demand prediction
SEVERE_MIN_GREEN = 20           # a Severe approach must get at least this much green
SPILLBACK_RISK = 0.8            # link occupancy share that counts as spill-back risk
MAX_NEGOTIATION_ROUNDS = 2
DECISION_TIMEOUT = 5.0          # seconds to wait for the agents before keeping the current plan

# SPADE embedded XMPP server (local only)
XMPP_HOST = "localhost"
XMPP_CLIENT_PORT = 5222
XMPP_SERVER_PORT = 5269

DEFAULT_SEED = 42
DATA_DIR = BACKEND_DIR / "data"
DB_PATH = DATA_DIR / "traffic.db"
