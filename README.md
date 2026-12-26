# Football DNA

Football DNA is an installable, mobile-first football statistics dashboard.

## Competitions
- Premier League (API-Football league 39)
- Championship (40)
- La Liga (140)
- Bundesliga (78)
- Serie A (135)
- Ligue 1 (61)
- South African PSL (288)
- UEFA Champions League (2)
- UEFA Europa League (3)

## Live data pipeline
- GitHub Actions runs `scripts/build_stats.py` using the `API_FOOTBALL_KEY` repository secret.
- The job fetches up to five recent completed matches per competition and requests fixture statistics.
- It aggregates corners, yellow/red cards, shots, fouls, goals and recurring match trends by team.
- A key-free snapshot is published to `data/football-data.json`, which the public dashboard reads.
- A scheduled refresh runs daily at 03:20 UTC; a manual refresh can be started from Actions.

## Security
The API key is used only inside the GitHub Actions runner. It is never placed in browser JavaScript, the published JSON snapshot, or the repository source. Do not paste the key into chat or commit it to Git.

## Data limitations
The dashboard currently analyses up to five recent completed matches per team. Provider coverage varies by competition and fixture; missing statistics are flagged in the snapshot warnings. These are descriptive statistics, not betting advice or guarantees of future results. Confirm sample size and source coverage before interpreting a metric.

## Deploy
Enable GitHub Pages in repository Settings → Pages → Deploy from a branch → main → /(root).
