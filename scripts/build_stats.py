#!/usr/bin/env python3
"""Build Football DNA's key-free recent-match snapshot from AllSportsAPI V2."""
import json, os, time, urllib.parse, urllib.request, urllib.error
from datetime import date, datetime, timedelta, timezone

BASE = "https://apiv2.allsportsapi.com/football/"
KEY = os.environ.get("ALLSPORTS_API_KEY", "").strip()
DAYS = max(30, min(int(os.getenv("FOOTBALL_LOOKBACK_DAYS", "120")), 365))
FIXTURES_PER_LEAGUE = max(5, min(int(os.getenv("FIXTURES_PER_LEAGUE", "30")), 100))
TARGETS = [
    ("Premier League", ["premier league"], "England"),
    ("Championship", ["championship"], "England"),
    ("La Liga", ["la liga", "laliga"], "Spain"),
    ("Bundesliga", ["bundesliga"], "Germany"),
    ("Serie A", ["serie a"], "Italy"),
    ("Ligue 1", ["ligue 1"], "France"),
    ("PSL", ["premier soccer league", "south african premier division", "psl"], "South Africa"),
    ("Champions League", ["uefa champions league", "champions league"], "World"),
    ("Europa League", ["uefa europa league", "europa league"], "World"),
]
STAT_ALIASES = {
    "corners": ["corners", "corner kicks", "corner"],
    "shotsOnTarget": ["shots on goal", "shots on target"],
    "totalShots": ["shots total", "total shots"],
    "fouls": ["fouls", "fouls committed"],
    "yellowCards": ["yellow cards"],
    "redCards": ["red cards"],
}

def norm(v):
    return " ".join(str(v or "").casefold().replace("-", " ").split())

def api(params):
    params = dict(params)
    params["APIkey"] = KEY
    url = BASE + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "FootballDNA/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=45) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if payload.get("success") != 1:
                raise RuntimeError(str(payload.get("error") or payload.get("message") or "Provider returned success != 1"))
            return payload.get("result") or []
        except urllib.error.HTTPError as exc:
            body = exc.read(500).decode("utf-8", "replace")
            if exc.code == 429 and attempt < 2:
                time.sleep(3 * (attempt + 1)); continue
            raise RuntimeError(f"AllSportsAPI HTTP {exc.code}: {body}") from exc
    return []

def number(v):
    try: return float(str(v).replace("%", "").strip()) if v not in (None, "", "-") else 0.0
    except (ValueError, TypeError): return 0.0

def score(value):
    bits = str(value or "").replace("–", "-").split("-")
    if len(bits) != 2: return None
    try: return int(bits[0].strip()), int(bits[1].strip())
    except ValueError: return None

def new_team(team, league):
    return {"teamId": str(league["id"]) + "-" + str(team["id"]), "team": team["name"],
      "league": league["name"], "country": league["country"], "matches": 0, "wins": 0,
      "draws": 0, "losses": 0, "goalsFor": 0, "goalsAgainst": 0, "corners": 0,
      "yellowCards": 0, "redCards": 0, "shotsOnTarget": 0, "totalShots": 0, "fouls": 0,
      "cornerMatches": 0, "cardMatches": 0, "scoredMatches": 0, "over15Matches": 0,
      "over25Matches": 0, "under25Matches": 0, "bttsMatches": 0, "cleanSheets": 0,
      "failedToScore": 0, "home": {"matches":0,"goalsFor":0,"goalsAgainst":0,"wins":0},
      "away": {"matches":0,"goalsFor":0,"goalsAgainst":0,"wins":0}, "matchLog": []}

def main():
    if not KEY: raise SystemExit("Missing GitHub Actions secret ALLSPORTS_API_KEY.")
    print("Connecting to AllSportsAPI V2...")
    available = api({"met": "Leagues"})
    if not isinstance(available, list) or not available:
        raise SystemExit("AllSportsAPI returned no leagues. Check API key and subscription coverage.")
    end = date.today()
    start = end - timedelta(days=DAYS)
    teams, warnings, processed = {}, [], 0
    selected, upcoming = [], []
    today = date.today()
    future_end = today + timedelta(days=7)
    # Use every competition actually returned by this API account. This keeps the
    # dashboard useful on a limited/free plan instead of assuming all nine target
    # leagues are included. Known competitions get the app's preferred display name.
    for league_row in available:
        actual_name = str(league_row.get("league_name") or "").strip()
        if not actual_name or not league_row.get("league_key"):
            continue
        actual_country = str(league_row.get("country_name") or "").strip()
        match = next(((display, country) for display, aliases, country in TARGETS
                      if norm(actual_name) in [norm(alias) for alias in aliases]
                      and (country == "World" or norm(actual_country) == norm(country))), None)
        if not match:
            continue
        display, country = match
        league = {"id": str(league_row.get("league_key")), "name": display, "country": country}
        selected.append(league)
        try:
            fixtures = api({"met":"Fixtures", "leagueId":league["id"],
                            "from":start.isoformat(), "to":end.isoformat(), "timezone":"Africa/Johannesburg"})
            if not isinstance(fixtures, list): raise RuntimeError("Fixtures response was not a list")
        except Exception as exc:
            warnings.append(f"{display}: fixture lookup failed ({exc})"); continue
        done = [f for f in fixtures if norm(f.get("event_status")) in ("finished", "ft", "after penalties", "after extra time")
                or bool(score(f.get("event_final_result")))]
        done.sort(key=lambda f:(f.get("event_date") or "", f.get("event_time") or ""), reverse=True)
        # Separate forward-looking fixture feed for the daily radar.
        try:
            future = api({"met":"Fixtures", "leagueId":league["id"],
                          "from":today.isoformat(), "to":future_end.isoformat(),
                          "timezone":"Africa/Johannesburg"})
            for f in (future if isinstance(future, list) else []):
                if (f.get("event_date") or "") < today.isoformat():
                    continue
                if score(f.get("event_final_result")):
                    continue
                upcoming.append({
                    "fixtureId": str(f.get("event_key") or ""),
                    "date": f.get("event_date") or "",
                    "time": f.get("event_time") or "",
                    "league": display,
                    "country": country,
                    "homeTeamId": str(f.get("home_team_key") or ""),
                    "awayTeamId": str(f.get("away_team_key") or ""),
                    "homeTeam": f.get("event_home_team") or "Home",
                    "awayTeam": f.get("event_away_team") or "Away"
                })
        except Exception as exc:
            warnings.append(f"{display}: upcoming fixtures unavailable ({exc})")
        for fixture in done[:FIXTURES_PER_LEAGUE]:
            result = score(fixture.get("event_final_result") or fixture.get("event_ft_result"))
            if not result: continue
            gh, ga = result
            stats = {}
            for item in fixture.get("statistics") or []:
                label = norm(item.get("type"))
                for key, aliases2 in STAT_ALIASES.items():
                    if label in [norm(a) for a in aliases2]:
                        stats[key] = (number(item.get("home")), number(item.get("away")))
            cards = fixture.get("cards") or []
            yellow = {"home":0,"away":0}; red = {"home":0,"away":0}
            for card in cards:
                kind = norm(card.get("card"))
                if "yellow" in kind:
                    if card.get("home_fault"): yellow["home"] += 1
                    if card.get("away_fault"): yellow["away"] += 1
                if "red" in kind:
                    if card.get("home_fault"): red["home"] += 1
                    if card.get("away_fault"): red["away"] += 1
            sides = [
                ("home", fixture.get("home_team_key"), fixture.get("event_home_team"), fixture.get("away_team_key"),
                 fixture.get("event_away_team"), gh, ga),
                ("away", fixture.get("away_team_key"), fixture.get("event_away_team"), fixture.get("home_team_key"),
                 fixture.get("event_home_team"), ga, gh)
            ]
            for side, tid, name, oppid, opponent, gf, gc in sides:
                if not tid or not name: continue
                key = league["id"] + "-" + str(tid)
                rec = teams.setdefault(key, new_team({"id":tid,"name":name}, league))
                rec["matches"] += 1; rec["goalsFor"] += gf; rec["goalsAgainst"] += gc
                if gf > gc: rec["wins"] += 1
                elif gf == gc: rec["draws"] += 1
                else: rec["losses"] += 1
                corners = stats.get("corners", (0,0))[0 if side=="home" else 1]
                shots = stats.get("shotsOnTarget", (0,0))[0 if side=="home" else 1]
                total = stats.get("totalShots", (0,0))[0 if side=="home" else 1]
                fouls = stats.get("fouls", (0,0))[0 if side=="home" else 1]
                yc = stats.get("yellowCards", (yellow["home"], yellow["away"]))[0 if side=="home" else 1]
                rc = stats.get("redCards", (red["home"], red["away"]))[0 if side=="home" else 1]
                rec["corners"] += corners; rec["yellowCards"] += yc; rec["redCards"] += rc
                rec["shotsOnTarget"] += shots; rec["totalShots"] += total; rec["fouls"] += fouls
                rec["cornerMatches"] += int(corners > 0); rec["cardMatches"] += int(yc+rc > 0)
                rec["scoredMatches"] += int(gf > 0); rec["failedToScore"] += int(gf == 0)
                rec["cleanSheets"] += int(gc == 0); rec["over15Matches"] += int(gf+gc > 1)
                rec["over25Matches"] += int(gf+gc > 2); rec["under25Matches"] += int(gf+gc < 3)
                rec["bttsMatches"] += int(gf > 0 and gc > 0)
                split = rec[side]; split["matches"] += 1; split["goalsFor"] += gf
                split["goalsAgainst"] += gc; split["wins"] += int(gf > gc)
                rec["matchLog"].append({"date":fixture.get("event_date"), "opponent":opponent or "Unknown",
                  "venue":side, "goalsFor":gf, "goalsAgainst":gc,
                  "result":"W" if gf>gc else "D" if gf==gc else "L",
                  "corners":corners, "yellowCards":yc, "redCards":rc,
                  "shotsOnTarget":shots, "totalShots":total, "fouls":fouls})
            processed += 1
        print(f"{display}: {min(len(done), FIXTURES_PER_LEAGUE)} completed fixtures checked")
        time.sleep(0.25)
    output = []
    for rec in teams.values():
        n = max(rec["matches"], 1)
        for k in ("corners","yellowCards","redCards","shotsOnTarget","totalShots","fouls","goalsFor","goalsAgainst"):
            rec[k+"PerMatch"] = round(rec[k]/n, 2)
        for k in ("cornerMatches","cardMatches","scoredMatches","over15Matches","over25Matches",
                  "under25Matches","bttsMatches","cleanSheets","failedToScore"):
            rec[k+"Pct"] = round(100*rec[k]/n)
        for split_name in ("home","away"):
            sp=rec[split_name]; sn=max(sp["matches"],1)
            sp["goalsForPerMatch"]=round(sp["goalsFor"]/sn,2)
            sp["goalsAgainstPerMatch"]=round(sp["goalsAgainst"]/sn,2)
            sp["winPct"]=round(100*sp["wins"]/sn)
        rec["form"]="".join(m["result"] for m in sorted(rec["matchLog"],key=lambda x:x.get("date") or "")[-5:])
        rec["matchLog"].sort(key=lambda x:x.get("date") or "", reverse=True)
        output.append(rec)
    output.sort(key=lambda x:(x["league"],x["team"]))
    result={"provider":"AllSportsAPI Football API V2","generatedAt":datetime.now(timezone.utc).isoformat(),
      "season":f"Recent {DAYS} days","dateFrom":start.isoformat(),"dateTo":end.isoformat(),
      "fixturesPerLeague":FIXTURES_PER_LEAGUE,"matchesProcessed":processed,"leagues":selected,
      "teams":output,"upcomingFixtures":sorted(upcoming,key=lambda x:(x["date"],x["time"])),
      "warnings":warnings,
      "dataNote":"Recent-match snapshot. Only the nine configured competitions matched by competition name and country are included. Coverage depends on the AllSportsAPI subscription. Missing statistics are unavailable, not confirmed zero."}
    os.makedirs("data",exist_ok=True)
    with open("data/football-data.json","w",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=False,separators=(",",":"))
    print(f"Published snapshot: {len(output)} teams, {processed} completed fixtures.")
    if warnings: print(f"{len(warnings)} warnings recorded.")
    if not processed: raise SystemExit("No completed fixtures processed; check league coverage and date-range access.")

if __name__=="__main__": main()
