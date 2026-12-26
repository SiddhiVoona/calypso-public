# hub/
`current.json` is the only place facts are edited. `build_hub.py` checks it and writes `CURRENT.md`, which people and agents read.

Each entry in `open` has:

| Field | Meaning |
|---|---|
| `area` | Which project it belongs to |
| `sev` | `now`, `soon` or `later` |
| `title`, `detail` | What it is |
| `added` | ISO date it was written |
| `due` | ISO date, or `null` |

## Pruning
1. Archive finished or stale items with a one-line reason. Do not delete them.
2. Keep at most 10 items marked `now`. If everything is urgent, nothing is.
3. Keep each fact in one place.
