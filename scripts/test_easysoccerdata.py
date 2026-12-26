#!/usr/bin/env python3
"""Smoke-test EasySoccerData/Sofascore coverage for Football DNA competitions.

This is deliberately separate from the production API-Football snapshot. It
writes a diagnostic JSON file and never replaces data/football-data.json.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import esd

COMPETITIONS = [
    {"name": "Premier League", "queries": ["Premier League"]},
    {"name": "Championship", "queries": ["EFL Championship", "Championship"]},
    {"name": "La Liga", "queries": ["LaLiga", "La Liga"]},
    {"name": "Bundesliga", "queries": ["Bundesliga"]},
    {"name": "Serie A", "queries": ["Serie A"]},
    {"name": "Ligue 1", "queries": ["Ligue 1"]},
    {"name": "PSL", "queries": ["South African Premiership", "Premier Soccer League"]},
    {"name": "Champions League", "queries": ["UEFA Champions League"]},
    {"name": "Europa League", "queries": ["UEFA Europa League"]},
]
MATCH_LIMIT = max(1, min(int(os.getenv("EASY_SOCCER_MATCH_LIMIT", "3")), 8))


def season_number(season):
    values = re.findall(r"\d{4}", str(getattr(season, "period", "") or getattr(season, "name", "")))
    return int(values[-1]) if values else int(getattr(season, "id", 0) or 0)


def pick_tournament(client, config):
    for query in config["queries"]:
        found = client.search(query, entity=esd.sofascore.EntityType.TOURNAMENT)
        if not found:
            continue
        wanted = config["name"].casefold()
        exact = [t for t in found if (t.name or "").casefold() == wanted]
        if exact:
            return exact[0]
        # Search result is only accepted when its name clearly matches the query.
        query_words = [w for w in query.casefold().split() if len(w) > 2]
        candidates = [
            t for t in found
            if t.name and any(w in t.name.casefold() for w in query_words)
        ]
        if candidates:
            return candidates[0]
    return None


def stat_value(item, side):
    if item is None or not getattr(item, "stat_type", ""):
        return None
    value = getattr(item, f"{side}_value", None)
    try:
        return round(float(value), 2) if value is not None else None
    except (TypeError, ValueError):
        return None


def main():
    client = esd.SofascoreClient()
    report = {
        "provider": "EasySoccerData / Sofascore",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "matchLimitPerCompetition": MATCH_LIMIT,
        "competitions": [],
        "summary": {},
    }
    try:
        for config in COMPETITIONS:
            entry = {"competition": config["name"], "status": "not_tested", "matchesFound": 0,
                     "matchesWithStats": 0, "statisticsCoverage": {}, "matches": [], "error": None}
            try:
                tournament = pick_tournament(client, config)
                if not tournament:
                    entry["status"] = "competition_not_found"
                    report["competitions"].append(entry)
                    print(f'{config["name"]}: competition not found')
                    continue

                seasons = client.get_tournament_seasons(tournament.id)
                if not seasons:
                    entry["status"] = "season_not_found"
                    entry["tournament"] = tournament.name
                    report["competitions"].append(entry)
                    print(f'{config["name"]}: no seasons returned')
                    continue

                season = max(seasons, key=season_number)
                entry["tournament"] = tournament.name
                entry["season"] = season.name
                events_by_id = {}
                # Sofascore's event endpoint is paged; inspect a few pages to
                # find recent completed games without assuming page 0 is full.
                for page in range(3):
                    page_events = client.get_tournament_events(
                        tournament.id, season.id, upcoming=False, page=page
                    )
                    if not page_events:
                        break
                    for event in page_events:
                        if event.id:
                            events_by_id[event.id] = event

                finished = [
                    event for event in events_by_id.values()
                    if getattr(getattr(event, "status", None), "type", None)
                    == esd.sofascore.StatusType.FINISHED
                ]
                finished.sort(key=lambda e: e.start_timestamp or 0, reverse=True)
                selected = finished[:MATCH_LIMIT]
                entry["matchesFound"] = len(selected)

                for event in selected:
                    match = {
                        "eventId": event.id,
                        "date": datetime.fromtimestamp(
                            event.start_timestamp, timezone.utc
                        ).isoformat() if event.start_timestamp else None,
                        "homeTeam": event.home_team.name,
                        "awayTeam": event.away_team.name,
                        "homeGoals": event.home_score.current,
                        "awayGoals": event.away_score.current,
                        "statistics": {},
                    }
                    try:
                        stats = client.get_match_stats(event.id)
                        all_stats = getattr(stats, "all", None)
                        if all_stats:
                            overview = all_stats.match_overview
                            shots = all_stats.shots
                            match["statistics"] = {
                                "homeCorners": stat_value(overview.corner_kicks, "home"),
                                "awayCorners": stat_value(overview.corner_kicks, "away"),
                                "homeYellowCards": stat_value(overview.yellow_cards, "home"),
                                "awayYellowCards": stat_value(overview.yellow_cards, "away"),
                                "homeShotsOnTarget": stat_value(shots.shots_on_goal, "home"),
                                "awayShotsOnTarget": stat_value(shots.shots_on_goal, "away"),
                                "homeTotalShots": stat_value(shots.total_shots_on_goal, "home"),
                                "awayTotalShots": stat_value(shots.total_shots_on_goal, "away"),
                                "homeFouls": stat_value(overview.fouls, "home"),
                                "awayFouls": stat_value(overview.fouls, "away"),
                                "homePossession": stat_value(overview.ball_possession, "home"),
                                "awayPossession": stat_value(overview.ball_possession, "away"),
                                "homeExpectedGoals": stat_value(overview.expected_goals, "home"),
                                "awayExpectedGoals": stat_value(overview.expected_goals, "away"),
                            }
                        if any(v is not None for v in match["statistics"].values()):
                            entry["matchesWithStats"] += 1
                    except Exception as exc:
                        match["statisticsError"] = str(exc)[:300]
                    entry["matches"].append(match)

                keys = [
                    "homeCorners", "homeYellowCards", "homeShotsOnTarget",
                    "homeFouls", "homePossession", "homeExpectedGoals",
                ]
                for key in keys:
                    entry["statisticsCoverage"][key] = sum(
                        1 for m in entry["matches"]
                        if m.get("statistics", {}).get(key) is not None
                    )
                entry["status"] = "ok" if selected else "no_completed_matches"
                print(
                    f'{config["name"]}: {entry["matchesFound"]} completed matches, '
                    f'{entry["matchesWithStats"]} with stats'
                )
            except Exception as exc:
                entry["status"] = "error"
                entry["error"] = f"{type(exc).__name__}: {str(exc)[:500]}"
                print(f'{config["name"]}: ERROR {entry["error"]}')
            report["competitions"].append(entry)
    finally:
        client.close()

    totals = {
        "competitionsTested": len(report["competitions"]),
        "competitionsWithMatches": sum(bool(x["matchesFound"]) for x in report["competitions"]),
        "completedMatchesFound": sum(x["matchesFound"] for x in report["competitions"]),
        "matchesWithStatistics": sum(x["matchesWithStats"] for x in report["competitions"]),
        "competitionsWithErrors": sum(x["status"] == "error" for x in report["competitions"]),
    }
    report["summary"] = totals
    Path("data").mkdir(exist_ok=True)
    Path("data/easysoccerdata-test.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("EasySoccerData smoke-test summary:", json.dumps(totals))
    # Fail only if the source returned no usable completed match statistics.
    if totals["matchesWithStatistics"] == 0:
        raise SystemExit("No completed-match statistics were returned; keep API-Football as primary.")


if __name__ == "__main__":
    main()
