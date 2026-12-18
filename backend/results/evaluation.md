# Fixed-time vs adaptive signal control

Each run: 1800 simulated seconds, random seed 42 (same traffic for both modes).

| Scenario | Avg wait fixed (s) | Avg wait adaptive (s) | Change | Waiting at end fixed / adaptive | Max queue fixed / adaptive | Throughput fixed / adaptive | Decisions | Rejected proposals |
|---|---|---|---|---|---|---|---|---|
| Normal | 14.76 | 12.97 | -12% | 10 / 9 | 31 / 29 | 1376 / 1375 | 73 | 0 |
| Peak hour (heavy east-west) | 129.68 | 21.48 | -83% | 319 / 52 | 329 / 60 | 1222 / 1487 | 58 | 15 |
| Uneven (heavy side road at A) | 37.64 | 17.5 | -54% | 51 / 17 | 64 / 36 | 1274 / 1307 | 67 | 0 |
| Incident (lane blocked on A west approach) | 84.51 | 40.9 | -52% | 162 / 61 | 170 / 77 | 1224 / 1322 | 65 | 2 |
