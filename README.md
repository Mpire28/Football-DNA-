# Football DNA

Football DNA is an installable, mobile-first football statistics dashboard.

## Competitions planned
Premier League, Championship, La Liga, Bundesliga, Serie A, Ligue 1, South African PSL, UEFA Champions League and UEFA Europa League.

## Current build
- Responsive dashboard foundation
- Competition, team and analysis-window selectors
- Team pattern cards for corners, cards, goals and match trends
- PWA manifest and basic offline shell

## Important data note
The current dashboard uses clearly labelled illustrative placeholder values. It does not yet fetch live match data and must not be used as a source of betting predictions.

## Next development step
Connect a licensed football data provider through a server-side API proxy. Store the provider key as a GitHub Actions secret or backend environment variable; never place API keys in browser JavaScript or commit them to this repository.

## Deploy
Enable GitHub Pages in repository Settings → Pages → Deploy from a branch → main → /(root).
