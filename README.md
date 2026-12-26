# Football DNA

Football DNA is an installable, mobile-first football statistics dashboard for exploring team patterns.

## Competitions
Premier League, Championship, La Liga, Bundesliga, Serie A, Ligue 1, South African PSL, UEFA Champions League and UEFA Europa League.

## Statistics and features
- Recent form and win/draw/loss record
- Corners, yellow cards, red cards, shots on target, total shots and fouls (where supplied by the provider)
- Goals scored and conceded per match
- Scoring frequency, both-teams-to-score, over/under 2.5 goals and clean sheets
- Home/away scoring profile, team comparison and recent match history
- Daily DNA Radar: classifies teams scheduled on a selected matchday as high-scoring, likely to fail to score, card-heavy or corner-heavy
- Daily classifications use each team's latest ten available completed matches (minimum five) and compare thresholds within the same competition
- Upcoming fixtures are refreshed alongside recent results for the next seven days

## Data pipeline
- AllSportsAPI Football API V2 is the data provider.
- GitHub Actions uses the repository secret `ALLSPORTS_API_KEY` to retrieve the league catalogue and recent fixtures.
- The workflow analyses the latest completed fixtures in a rolling 120-day window and publishes a key-free snapshot at `data/football-data.json`.
- The workflow also publishes upcoming fixtures for the next seven days for the Daily DNA Radar.
- Only the configured competitions matched by both competition name and country are included; unrelated leagues are excluded.
- Scheduled refresh runs daily; manual refresh is available in Actions.
- The manual **Verify AllSportsAPI connection** workflow checks whether the key is accepted and reports which selected competitions appear in the subscription catalogue.

## Coverage and data quality
AllSportsAPI documents its league catalogue and fixtures endpoints as subscription-dependent. Actual league and statistic coverage must be verified against the connected account. Some match statistics may be absent; missing values are not confirmed zero. The app shows the sample size used for each team. The current snapshot is recent form within the configured rolling date window, not a complete historical archive.

## Security
The API key is used only inside GitHub Actions. The provider requires the key as an `APIkey` request parameter; it must never be placed in browser code, published JSON, logs, or committed files. Keep it stored only as the GitHub Actions secret `ALLSPORTS_API_KEY`.

## Responsible use
Statistics describe past matches and do not guarantee future outcomes. Check sample size, provider coverage, opponent strength and data availability before drawing conclusions.

## Deploy
GitHub Pages → Settings → Pages → Deploy from a branch → main → /(root).
