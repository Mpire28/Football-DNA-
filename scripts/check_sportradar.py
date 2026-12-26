#!/usr/bin/env python3
"""Discover Sportradar Soccer v4 competition seasons and their available coverage.

This deliberately publishes coverage metadata only. It does not replace or merge
API-Football match statistics until the account's actual competition coverage has
been verified.
"""
import json
import os
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timezone

BASE = "https://api.sportradar.com/soccer/trial/v4/en"
KEY = os.environ.get("SPORTRADAR_API_KEY", "").strip()
TARGETS = [
    "Premier League", "Championship", "La Liga", "Bundesliga", "Serie A",
    "Ligue 1", "PSL", "Champions League", "Europa League",
]
DELAY = float(os.getenv("SPORTRADAR_REQUEST_DELAY", "1.1"))


def request(path):
    url = BASE + path
    req = urllib.request.Request(
        url, headers={"x-api-key": KEY, "accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=40) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read(500).decode("utf-8", "replace")
        if exc.code == 403:
            raise RuntimeError("Sportradar rejected the key or trial access level (HTTP 403).") from exc
        if exc.code == 429:
            raise RuntimeError("Sportradar trial quota/rate limit reached (HTTP 429).") from exc
        raise RuntimeError(f"Sportradar HTTP {exc.code}: {body}") from exc


def items(payload, key):
    value = payload.get(key, [])
    return value if isinstance(value, list) else []


def norm(value):
    return " ".join(str(value or "").casefold().replace("-", " ").split())


def main():
    if not KEY:
        raise SystemExit("Missing GitHub Actions secret SPORTRADAR_API_KEY.")

    print("Checking Sportradar Soccer v4 trial access...")
    catalog = request("/competitions.json")
    competitions = items(catalog, "competitions")
    if not competitions:
        raise RuntimeError("Competitions feed returned no competition list.")

    results = []
    warnings = []
    for target in TARGETS:
        matches = [c for c in competitions if norm(c.get("name")) == norm(target)]
        if not matches and target == "PSL":
            matches = [c for c in competitions if "premier soccer league" in norm(c.get("name"))]
        if not matches:
            results.append({"requestedCompetition": target, "found": False,
                            "coverageStatus": "not_found_in_catalog"})
            continue

        # Prefer men's competitions when the provider lists multiple variants.
        comp = next((c for c in matches if str(c.get("gender", "men")).lower() == "men"), matches[0])
        comp_id = comp.get("id")
        record = {"requestedCompetition": target, "found": True,
                  "competition": comp.get("name"), "competitionId": comp_id}
        try:
            time.sleep(DELAY)
            season_payload = request(f"/competitions/{comp_id}/seasons.json")
            seasons = items(season_payload, "seasons")
            today = date.today().isoformat()
            available = [s for s in seasons if not s.get("disabled")]
            available.sort(key=lambda s: (s.get("start_date") or "", s.get("end_date") or ""), reverse=True)
            current = next((s for s in available
                            if (s.get("start_date") or "0000") <= today
                            and (s.get("end_date") or "9999") >= today), None)
            season = current or (available[0] if available else None)
            if not season:
                record["coverageStatus"] = "no_enabled_season"
            else:
                record["season"] = {k: season.get(k) for k in
                                    ("id", "name", "year", "start_date", "end_date", "disabled")}
                time.sleep(DELAY)
                info = request(f"/seasons/{season['id']}/info.json")
                record["coverage"] = info.get("coverage", {})
                record["seasonInfoAvailable"] = True
                record["coverageStatus"] = "checked"
        except Exception as exc:
            record["coverageStatus"] = "check_failed"
            record["warning"] = str(exc)
            warnings.append(f"{target}: {exc}")
        results.append(record)
        print(f"{target}: {record['coverageStatus']}")

    output = {
        "provider": "Sportradar Soccer API v4",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "accessLevel": "trial",
        "competitions": results,
        "warnings": warnings,
        "note": "Coverage is season-specific. Missing coverage flags must not be interpreted as confirmed zero statistics. This file contains no API key."
    }
    os.makedirs("data", exist_ok=True)
    with open("data/sportradar-coverage.json", "w", encoding="utf-8") as handle:
        json.dump(output, handle, ensure_ascii=False, separators=(",", ":"))
    checked = sum(1 for x in results if x.get("coverageStatus") == "checked")
    print(f"Coverage report saved: {checked}/{len(TARGETS)} competitions checked.")


if __name__ == "__main__":
    main()
