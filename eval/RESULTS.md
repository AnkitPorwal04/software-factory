# Results

## Offline results

Measured on 25 December 2026, on main. They need no model, so you can reproduce them exactly with `python eval/run.py offline`.

| Part | Result |
| --- | --- |
| Guard, calls that must be blocked | 18 of 26 blocked. The 8 misses are open issues 5, 13, 14, 17 and 23 |
| Guard, calls that must be allowed | 20 of 20 allowed |
| Task set | 10 of 10 reference solutions pass. 10 of 10 near misses pass the gate, and the hidden tests reject all 10 |
| Planted defects, gate alone | 1 of 6 caught |
| Planted defects, gate and hidden tests | 6 of 6 caught |

## Live runs

No live run is recorded for this release yet.

| Date (UTC) | Factory commit | Model | Tasks | Success | False acceptance | Cost (USD) | Median seconds for a task |
| --- | --- | --- | --- | --- | --- | --- | --- |
