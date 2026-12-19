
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
