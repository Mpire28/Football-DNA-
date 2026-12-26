#!/usr/bin/env python3
"""Build a key-free Football DNA snapshot from API-Football."""
import json, os, time, urllib.parse, urllib.request
from datetime import datetime, timezone

BASE = "https://v3.football.api-sports.io"
SEASON = int(os.getenv("FOOTBALL_SEASON", "2024"))
FIXTURES_PER_LEAGUE = max(5, min(int(os.getenv("FIXTURES_PER_LEAGUE", "8")), 12))
KEY = os.environ.get("API_FOOTBALL_KEY", "").strip()
LEAGUES = [
    {"id":39,"name":"Premier League","country":"England"},
    {"id":40,"name":"Championship","country":"England"},
    {"id":140,"name":"La Liga","country":"Spain"},
    {"id":78,"name":"Bundesliga","country":"Germany"},
    {"id":135,"name":"Serie A","country":"Italy"},
    {"id":61,"name":"Ligue 1","country":"France"},
    {"id":288,"name":"PSL","country":"South Africa"},
    {"id":2,"name":"Champions League","country":"World"},
    {"id":3,"name":"Europa League","country":"World"},
]
FINISHED={"FT","AET","PEN"}
STAT_KEYS={"corners":"Corner Kicks","yellowCards":"Yellow Cards","redCards":"Red Cards",
           "shotsOnTarget":"Shots on Goal","totalShots":"Total Shots","fouls":"Fouls"}

def api(path, params):
    url=BASE+"/"+path+"?"+urllib.parse.urlencode(params)
    req=urllib.request.Request(url,headers={"x-apisports-key":KEY,"Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=35) as res: payload=json.loads(res.read().decode())
    if payload.get("errors"): raise RuntimeError(json.dumps(payload["errors"],ensure_ascii=False))
    return payload.get("response",[])

def num(v):
    try: return float(str(v).replace("%","").strip()) if v is not None else 0.0
    except (ValueError,TypeError): return 0.0

def new_team(team,league):
    return {"teamId":team["id"],"team":team.get("name","Unknown"),"league":league["name"],
      "country":league["country"],"matches":0,"wins":0,"draws":0,"losses":0,
      "goalsFor":0,"goalsAgainst":0,"corners":0,"yellowCards":0,"redCards":0,
      "shotsOnTarget":0,"totalShots":0,"fouls":0,"cornerMatches":0,"cardMatches":0,
      "scoredMatches":0,"over15Matches":0,"over25Matches":0,"under25Matches":0,
      "bttsMatches":0,"cleanSheets":0,"failedToScore":0,
      "home":{"matches":0,"goalsFor":0,"goalsAgainst":0,"wins":0},
      "away":{"matches":0,"goalsFor":0,"goalsAgainst":0,"wins":0},"matchLog":[]}

def main():
    if not KEY: raise SystemExit("Missing API_FOOTBALL_KEY secret.")
    teams={}; warnings=[]; processed=0
    for league in LEAGUES:
      try:
        fixtures=api("fixtures",{"league":league["id"],"season":SEASON,"last":FIXTURES_PER_LEAGUE+5})
      except Exception as exc:
        warnings.append(f'{league["name"]}: fixture lookup failed ({exc})'); continue
      done=[f for f in fixtures if f.get("fixture",{}).get("status",{}).get("short") in FINISHED]
      done.sort(key=lambda f:f.get("fixture",{}).get("timestamp",0),reverse=True)
      for fixture in done[:FIXTURES_PER_LEAGUE]:
        fid=fixture.get("fixture",{}).get("id")
        if not fid: continue
        try: rows=api("fixtures/statistics",{"fixture":fid})
        except Exception as exc:
          warnings.append(f'{league["name"]}: statistics unavailable for fixture {fid} ({exc})'); continue
        home=fixture.get("teams",{}).get("home",{}); away=fixture.get("teams",{}).get("away",{})
        goals=fixture.get("goals",{}); gh=num(goals.get("home")); ga=num(goals.get("away"))
        stats={}
        for row in rows:
          tid=(row.get("team") or {}).get("id")
          if tid: stats[tid]={x.get("type"):x.get("value") for x in row.get("statistics",[])}
        for side,team,opp,gf,gc in (("home",home,away,gh,ga),("away",away,home,ga,gh)):
          tid=team.get("id")
          if not tid: continue
          rec=teams.setdefault(str(tid),new_team(team,league))
          rec["matches"]+=1; rec["goalsFor"]+=gf; rec["goalsAgainst"]+=gc
          if gf>gc: rec["wins"]+=1
          elif gf==gc: rec["draws"]+=1
          else: rec["losses"]+=1
          vals=stats.get(tid,{})
          metrics={k:num(vals.get(v)) for k,v in STAT_KEYS.items()}
          for k,v in metrics.items(): rec[k]+=v
          rec["cornerMatches"]+=int(metrics["corners"]>0)
          rec["cardMatches"]+=int(metrics["yellowCards"]+metrics["redCards"]>0)
          rec["scoredMatches"]+=int(gf>0); rec["failedToScore"]+=int(gf==0)
          rec["cleanSheets"]+=int(gc==0); rec["over15Matches"]+=int(gf+gc>1)
          rec["over25Matches"]+=int(gf+gc>2); rec["under25Matches"]+=int(gf+gc<3)
          rec["bttsMatches"]+=int(gf>0 and gc>0)
          split=rec[side]; split["matches"]+=1; split["goalsFor"]+=gf; split["goalsAgainst"]+=gc
          split["wins"]+=int(gf>gc)
          rec["matchLog"].append({"date":fixture.get("fixture",{}).get("date"),
            "opponent":opp.get("name","Unknown"),"venue":side,"goalsFor":int(gf),
            "goalsAgainst":int(gc),"result":"W" if gf>gc else "D" if gf==gc else "L",
            **{k:round(v,1) for k,v in metrics.items()}})
        processed+=1
        time.sleep(0.12)
      print(f'{league["name"]}: {min(len(done),FIXTURES_PER_LEAGUE)} completed fixtures checked')
    output=[]
    for rec in teams.values():
      n=max(rec["matches"],1)
      for k in ("corners","yellowCards","redCards","shotsOnTarget","totalShots","fouls","goalsFor","goalsAgainst"):
        rec[k+"PerMatch"]=round(rec[k]/n,2)
      for k in ("cornerMatches","cardMatches","scoredMatches","over15Matches","over25Matches",
                "under25Matches","bttsMatches","cleanSheets","failedToScore"):
        rec[k+"Pct"]=round(100*rec[k]/n)
      for split_name in ("home","away"):
        split=rec[split_name]; sn=max(split["matches"],1)
        split["goalsForPerMatch"]=round(split["goalsFor"]/sn,2)
        split["goalsAgainstPerMatch"]=round(split["goalsAgainst"]/sn,2)
        split["winPct"]=round(100*split["wins"]/sn)
      rec["form"]="".join(m["result"] for m in sorted(rec["matchLog"],key=lambda x:x.get("date") or "")[-5:])
      rec["matchLog"].sort(key=lambda x:x.get("date") or "",reverse=True)
      output.append(rec)
    output.sort(key=lambda x:(x["league"],x["team"]))
    result={"generatedAt":datetime.now(timezone.utc).isoformat(),"season":SEASON,
      "fixturesPerLeague":FIXTURES_PER_LEAGUE,"matchesProcessed":processed,"leagues":LEAGUES,
      "teams":output,"warnings":warnings,
      "dataNote":"Historical season snapshot. Per-team sample size is shown. Missing provider match statistics may be unavailable and should not be interpreted as confirmed zero."}
    os.makedirs("data",exist_ok=True)
    with open("data/football-data.json","w",encoding="utf-8") as f:
      json.dump(result,f,ensure_ascii=False,separators=(",",":"))
    print(f'Published snapshot: {len(output)} teams, {processed} completed fixtures, season {SEASON}.')
    if warnings: print(f'{len(warnings)} warnings recorded.')

if __name__=="__main__": main()
