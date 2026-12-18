"""Traffic scenarios: arrival rates (vehicles per second) on the external approaches.

Network layout (west to east):

        A.N           B.N
         |             |
  A.W -> A  ==link==>  B <- B.E
         |  <==link==  |
        A.S           B.S

Vehicles go straight through. Eastbound traffic leaving A (from A.W) drives the link
to B and joins B.W; westbound traffic leaving B (from B.E) joins A.E. So A.E and B.W
have no external arrivals: they are fed only by the other intersection.

Fixed-time capacity of one approach = 30 s green / 64 s cycle x 0.5 veh/s ~ 0.23 veh/s,
so a rate above ~0.23 builds a queue under fixed timing.
"""

SCENARIOS: dict[str, dict] = {
    "normal": {
        "label": "Normal",
        "rates": {
            ("A", "N"): 0.10, ("A", "S"): 0.10, ("A", "W"): 0.18,
            ("B", "N"): 0.10, ("B", "S"): 0.10, ("B", "E"): 0.18,
        },
        "incidents": [],
    },
    "peak": {
        "label": "Peak hour (heavy east-west)",
        "rates": {
            ("A", "N"): 0.06, ("A", "S"): 0.06, ("A", "W"): 0.32,
            ("B", "N"): 0.06, ("B", "S"): 0.06, ("B", "E"): 0.30,
        },
        "incidents": [],
    },
    "uneven": {
        "label": "Uneven (heavy side road at A)",
        "rates": {
            ("A", "N"): 0.28, ("A", "S"): 0.08, ("A", "W"): 0.12,
            ("B", "N"): 0.08, ("B", "S"): 0.08, ("B", "E"): 0.12,
        },
        "incidents": [],
    },
    "incident": {
        "label": "Incident (lane blocked on A west approach)",
        "rates": {
            ("A", "N"): 0.10, ("A", "S"): 0.10, ("A", "W"): 0.18,
            ("B", "N"): 0.10, ("B", "S"): 0.10, ("B", "E"): 0.18,
        },
        "incidents": [("A", "W")],
    },
}
