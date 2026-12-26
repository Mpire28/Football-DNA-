#!/usr/bin/env python3
"""Build a public, key-free Football DNA statistics snapshot from API-Football."""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone

BASE = "https://v3.football.api-sports.io"
SEASON = int(os.getenv("FOOTBALL_SEASON", "2026"))
MATCHES_PER_LEAGUE = max(1, min(int(os.getenv("MATCHES_PER_LEAGUE", "5")), 8))
KEY = os.environ.get("API_FOOTBALL_KEY", "").strip()
LEAGUES = [
    {"id": 39, "name": "Premier League", "country": "England"},
    {"id": 40, "name": "Championship", "country": "England"},
    {"id": 140, "name": "La Liga", "country": "Spain"},
    {"id": 78, "name": "Bundesliga", "country": "Germany"},
    {"id": 135, "name": "Serie A", "country": "Italy"},
    {"id": 61, "name": "Ligue 1", "country": "France"},
    {"id": 288, "name": "PSL", "country": "South Africa"},
    {"id": 2, "name": "Champions League", "country": "World"},
    {"id": 3, "name": "Europa League", "country": "World"},
]
FINISHED = {"FT", "AET", "PEN"}
STAT_KEYS = {
    "corners": "Corner Kicks",
    "yellowCards": "Yellow Cards",
    "redCards": "Red Cards",
    "shotsOnTarget": "Shots on Goal",
    "totalShots": "Total Shots",
    "fouls": "Fouls",
}

def api(path, params):
    query = urllib.parse.urlencode(params)
    req = urllib.request.Request(
        f"{BASE}/{path}?{query}",
        headers={"x-apisports-key": KEY, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=35) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if payload.get("errors"):
        raise RuntimeError(json.dumps(payload["errors"], ensure_ascii=False))
    return payload.get("response", [])

def number(value):
    if isinstance(value, str):
        value = value.replace("%", "").strip()
    try:
        return float(value) if value is not None else 0.0
    except (TypeError, ValueError):
        return 0.0

def main():
    if not KEY:
        raise SystemExit("Missing API_FOOTBALL_KEY secret.")
    teams = {}
    fixtures_done = 0
    warnings = []
    for league in LEAGUES:
        try:
            fixtures = api("fixtures", {
                "league": league["id"], "season": SEASON, "last": MATCHES_PER_LEAGUE + 3
            })
        except Exception as exc:
            warnings.append(f'{league["name"]}: fixture lookup failed ({exc})')
            continue
        finished = [f for f in fixtures if f.get("fixture", {}).get("status", {}).get("short") in FINISHED]
        finished.sort(key=lambda f: f.get("fixture", {}).get("timestamp", 0), reverse=True)
        for fixture in finished[:MATCHES_PER_LEAGUE]:
            fixture_id = fixture.get("fixture", {}).get("id")
            if not fixture_id:
                continue
            try:
                stat_rows = api("fixtures/statistics", {"fixture": fixture_id})
            except Exception as exc:
                warnings.append(f'{league["name"]}: match statistics unavailable for fixture {fixture_id} ({exc})')
                continue
            fixture_goals = fixture.get("goals", {})
            fixture_teams = fixture.get("teams", {})
            home = fixture_teams.get("home", {})
            away = fixture_teams.get("away", {})
            goals = {"home": number(fixture_goals.get("home")), "away": number(fixture_goals.get("away"))}
            stats_by_id = {}
            for row in stat_rows:
                tid = (row.get("team") or {}).get("id")
                values = {item.get("type"): item.get("value") for item in row.get("statistics", [])}
                if tid:
                    stats_by_id[tid] = values
            for side, team in (("home", home), ("away", away)):
                tid = team.get("id")
                if not tid:
                    continue
                record = teams.setdefault(str(tid), {
                    "teamId": tid, "team": team.get("name", "Unknown"),
                    "league": league["name"], "country": league["country"],
                    "matches": 0, "wins": 0, "draws": 0, "losses": 0,
                    "goalsFor": 0, "goalsAgainst": 0, "corners": 0,
                    "yellowCards": 0, "redCards": 0, "shotsOnTarget": 0,
                    "totalShots": 0, "fouls": 0, "cornerMatches": 0,
                    "cardMatches": 0, "scoredMatches": 0, "over25Matches": 0,
                    "matchLog": []
                })
                opponent_side = "away" if side == "home" else "home"
                gf, ga = goals[side], goals[opponent_side]
                record["matches"] += 1
                record["goalsFor"] += gf
                record["goalsAgainst"] += ga
                if gf > ga: record["wins"] += 1
                elif gf == ga: record["draws"] += 1
                else: record["losses"] += 1
                values = stats_by_id.get(tid, {})
                extracted = {key: number(values.get(label)) for key, label in STAT_KEYS.items()}
                for key, val in extracted.items():
                    record[key] += val
                record["cornerMatches"] += int(extracted["corners"] > 0)
                record["cardMatches"] += int(extracted["yellowCards"] + extracted["redCards"] > 0)
                record["scoredMatches"] += int(gf > 0)
                record["over25Matches"] += int(gf + ga > 2)
                opponent = away if side == "home" else home
                record["matchLog"].append({
                    "date": fixture.get("fixture", {}).get("date"),
                    "opponent": opponent.get("name", "Unknown"),
                    "venue": side,
                    "goalsFor": int(gf), "goalsAgainst": int(ga),
                    **{key: round(val, 1) for key, val in extracted.items()}
                })
            fixtures_done += 1
            time.sleep(0.15)
        print(f'{league["name"]}: processed {min(len(finished), MATCHES_PER_LEAGUE)} finished matches')
    output_teams = []
    for record in teams.values():
        count = max(record["matches"], 1)
        averages = ["corners", "yellowCards", "redCards", "shotsOnTarget", "totalShots", "fouls", "goalsFor", "goalsAgainst"]
        for key in averages:
            record[key + "PerMatch"] = round(record[key] / count, 2)
        for key in ("cornerMatches", "cardMatches", "scoredMatches", "over25Matches"):
            record[key + "Pct"] = round(100 * record[key] / count)
        record["matchLog"].sort(key=lambda m: m.get("date") or "", reverse=True)
        output_teams.append(record)
    output_teams.sort(key=lambda x: (x["league"], x["team"]))
    result = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "season": SEASON,
        "matchesPerLeague": MATCHES_PER_LEAGUE,
        "matchesProcessed": fixtures_done,
        "leagues": LEAGUES,
        "teams": output_teams,
        "warnings": warnings,
        "dataNote": "Statistics are based on the most recent completed matches returned by the provider. Missing provider statistics are treated as zero; check match coverage before relying on a metric."
    }
    os.makedirs("data", exist_ok=True)
    with open("data/football-data.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, separators=(",", ":"))
    print(f'Wrote data/football-data.json with {len(output_teams)} teams and {fixtures_done} fixture-stat requests.')
    if warnings:
        print(f'{len(warnings)} provider warnings recorded in snapshot.')

if __name__ == "__main__":
    main()
