# Football DNA

Football DNA is an installable, mobile-first football statistics dashboard for exploring team patterns.

## Competitions
Premier League, Championship, La Liga, Bundesliga, Serie A, Ligue 1, South African PSL, UEFA Champions League and UEFA Europa League.

## Statistics and features
- Recent form and win/draw/loss record
- Corners, yellow cards, red cards, shots on target, total shots and fouls
- Goals scored and conceded per match
- Scoring frequency, both-teams-to-score, over/under 2.5 goals and clean sheets
- Home/away scoring profile
- Team comparison and recent match history

## Data pipeline
- GitHub Actions runs `scripts/build_stats.py` with the `API_FOOTBALL_KEY` repository secret.
- It retrieves recent completed fixtures and fixture statistics from API-Football.
- A key-free JSON snapshot is published at `data/football-data.json`.
- Scheduled refresh runs daily; a manual refresh is available in Actions.

## Important season limitation
The current API-Football plan responded that the 2026 season is not available and that Free plans can access seasons 2022–2024. The workflow therefore currently requests season 2024 so it can return data on this plan. This is a historical dataset, not current 2026/27 form. Upgrade the API plan if you need current-season coverage, then update `FOOTBALL_SEASON` in the workflow.

The dashboard displays the season and sample size. A team may have fewer matches than the competition-wide fixture count because only the most recent selected fixtures are analysed. Missing provider statistics must not be treated as confirmed zero.

## Security
The API key is used only inside GitHub Actions and is never sent to the browser or included in the published JSON. Never commit or share the key.

## Responsible use
Statistics describe past matches and do not guarantee future outcomes. Check the sample size, season, opponent strength and data coverage before drawing conclusions.

## Deploy
GitHub Pages → Settings → Pages → Deploy from a branch → main → /(root).


## Sportradar secondary provider (coverage discovery)
- Sportradar Soccer API v4 is being added as a secondary data source; API-Football remains the existing statistics provider.
- Add the repository Actions secret `SPORTRADAR_API_KEY` before running the manual **Check Sportradar football coverage** workflow.
- The workflow discovers the selected competitions, finds an enabled season, checks its Season Info coverage, and publishes a key-free report to `data/sportradar-coverage.json`.
- Coverage differs by competition and season. The report must be reviewed before enabling Sportradar match-stat ingestion or merging provider figures.
- Sportradar authentication uses the `x-api-key` HTTP header. Never place the key in browser code, a URL, or a committed file.
