"""
cricket_service.py — Live cricket data service for Cricket Performance Analyzer.

Priority chain:
  1. cricapi.com (free 100 req/day — needs CRICAPI_KEY in .env)
  2. cricbuzz-live.vercel.app (unofficial, no key, may be rate-limited)
  3. Rich dynamic simulation (always works, scores evolve each minute)

All public functions return the same shape so callers never need to care
which source was used.
"""
import time
import logging
from typing import Optional
import requests
import config

log = logging.getLogger(__name__)

# ─── Simple in-memory cache ───────────────────────────────────────────────────
_cache: dict = {}

def _get_cache(key: str, ttl: int) -> Optional[dict]:
    entry = _cache.get(key)
    if entry and (time.time() - entry["ts"]) < ttl:
        return entry["data"]
    return None

def _set_cache(key: str, data: dict) -> None:
    _cache[key] = {"ts": time.time(), "data": data}

# ─── cricapi.com adapter ──────────────────────────────────────────────────────
def _cricapi_fetch_matches() -> Optional[list]:
    """Fetch live matches from cricapi.com (free 100/day tier)."""
    if not config.cricapi_enabled():
        return None
    cached = _get_cache("cricapi_matches", config.LIVE_CACHE_TTL)
    if cached:
        return cached
    try:
        url = f"{config.CRICAPI_BASE}/currentMatches"
        params = {"apikey": config.CRICAPI_KEY, "offset": 0}
        r = requests.get(url, params=params, timeout=config.API_TIMEOUT)
        r.raise_for_status()
        body = r.json()
        if body.get("status") != "success":
            log.warning("cricapi.com returned status: %s", body.get("status"))
            return None
        raw = body.get("data", [])
        matches = [_normalize_cricapi_match(m) for m in raw]
        _set_cache("cricapi_matches", matches)
        return matches
    except Exception as exc:
        log.warning("cricapi.com error: %s", exc)
        return None

def _normalize_cricapi_match(m: dict) -> dict:
    """Convert cricapi.com match shape → our internal shape."""
    teams = m.get("teams", [])
    team_info = m.get("teamInfo", [])
    scores = m.get("score", [])

    def team_score(idx):
        if idx < len(scores):
            s = scores[idx]
            return f"{s.get('r',0)}/{s.get('w',0)} ({s.get('o','?')} Ovs)"
        return ""

    t1 = teams[0] if len(teams) > 0 else "Team 1"
    t2 = teams[1] if len(teams) > 1 else "Team 2"

    return {
        "id":       str(m.get("id", "")),
        "title":    m.get("name", f"{t1} vs {t2}"),
        "teams":    [
            {"team": t1, "run": team_score(0)},
            {"team": t2, "run": team_score(1)},
        ],
        "timeAndPlace": {
            "date":  m.get("date", ""),
            "time":  m.get("dateTimeGMT", ""),
            "place": m.get("venue", ""),
        },
        "overview": m.get("status", ""),
        "matchType": m.get("matchType", ""),
        "_source":  "cricapi",
    }

def _cricapi_fetch_score(match_id: str) -> Optional[dict]:
    """Fetch score detail for a single match from cricapi.com."""
    if not config.cricapi_enabled():
        return None
    key = f"cricapi_score_{match_id}"
    cached = _get_cache(key, config.SCORE_CACHE_TTL)
    if cached:
        return cached
    try:
        url = f"{config.CRICAPI_BASE}/match_info"
        params = {"apikey": config.CRICAPI_KEY, "id": match_id}
        r = requests.get(url, params=params, timeout=config.API_TIMEOUT)
        r.raise_for_status()
        body = r.json()
        if body.get("status") != "success":
            return None
        data = body.get("data", {})
        result = {
            "title":     data.get("name", ""),
            "update":    data.get("status", ""),
            "liveScore": "",
        }
        scores = data.get("score", [])
        if scores:
            s = scores[0]
            result["liveScore"] = f"{s.get('r',0)}/{s.get('w',0)} ({s.get('o','?')} Ovs)"
        _set_cache(key, result)
        return result
    except Exception as exc:
        log.warning("cricapi.com score error: %s", exc)
        return None

# ─── Cricbuzz-Live adapter ────────────────────────────────────────────────────
def _cricbuzz_fetch(bucket: str, mtype: str) -> Optional[list]:
    key = f"cricbuzz_{bucket}_{mtype}"
    cached = _get_cache(key, config.LIVE_CACHE_TTL)
    if cached is not None:
        return cached
    try:
        url = f"{config.CRICBUZZ_BASE}/v1/matches/{bucket}"
        r = requests.get(url, params={"type": mtype}, timeout=config.API_TIMEOUT)
        if r.status_code == 200:
            data = r.json().get("data", {}).get("matches", [])
            _set_cache(key, data)
            return data
    except Exception:
        pass
    return None

def _cricbuzz_score(match_id: str) -> Optional[dict]:
    try:
        r = requests.get(f"{config.CRICBUZZ_BASE}/v1/score/{match_id}",
                         timeout=config.API_TIMEOUT)
        if r.status_code == 200:
            return r.json().get("data", {})
    except Exception:
        pass
    return None

# ─── Simulation (always-on fallback) ─────────────────────────────────────────
_SIM: dict = {
    "international": {
        "live": [
            {"id":"86001","title":"India vs Australia, 3rd ODI",
             "teams":[{"team":"IND 🇮🇳","run":""},{"team":"AUS 🇦🇺","run":""}],
             "timeAndPlace":{"date":"Today","time":"•","place":"Wankhede Stadium, Mumbai"},
             "overview":"Live – India batting",
             "_sim":{"bat1":("V Kohli",72,81,88.9),"bat2":("RG Sharma",45,52,86.5),
                     "bowl":("P Cummins",7,38,0,5.43),"runs_base":187,"wkts_base":2,"overs_base":33.2,"target":None}},
            {"id":"86002","title":"England vs South Africa, 1st Test",
             "teams":[{"team":"ENG 🏴󠁧󠁢󠁥󠁮󠁧󠁿","run":""},{"team":"SA 🇿🇦","run":""}],
             "timeAndPlace":{"date":"Today","time":"•","place":"Lord's, London"},
             "overview":"Live – Day 3",
             "_sim":{"bat1":("JE Root",118,210,56.2),"bat2":("BA Stokes",34,61,55.7),
                     "bowl":("KA Rabada",24,67,3,2.80),"runs_base":312,"wkts_base":4,"overs_base":89.4,"target":410}},
            {"id":"86003","title":"Pakistan vs New Zealand, 2nd T20I",
             "teams":[{"team":"PAK 🇵🇰","run":""},{"team":"NZ 🇳🇿","run":""}],
             "timeAndPlace":{"date":"Today","time":"•","place":"National Stadium, Karachi"},
             "overview":"Live – Pakistan batting",
             "_sim":{"bat1":("Babar Azam",63,44,143.2),"bat2":("Shahid Afridi",21,13,161.5),
                     "bowl":("TA Boult",3,28,1,9.33),"runs_base":124,"wkts_base":2,"overs_base":13.4,"target":None}},
        ],
        "recent": [
            {"id":"85901","title":"Sri Lanka vs Bangladesh, 2nd ODI",
             "teams":[{"team":"SL 🇱🇰","run":"287/6 (50)"},{"team":"BAN 🇧🇩","run":"241 (46.3)"}],
             "timeAndPlace":{"date":"Yesterday","time":"•","place":"R.Premadasa, Colombo"},
             "overview":"Sri Lanka won by 46 runs"},
            {"id":"85902","title":"West Indies vs Afghanistan, T20I",
             "teams":[{"team":"WI 🏝️","run":"198/4 (20)"},{"team":"AFG 🇦🇫","run":"182/7 (20)"}],
             "timeAndPlace":{"date":"Yesterday","time":"•","place":"Sabina Park, Kingston"},
             "overview":"West Indies won by 16 runs"},
            {"id":"85903","title":"South Africa vs Zimbabwe, Test",
             "teams":[{"team":"SA 🇿🇦","run":"503/8d & 184"},{"team":"ZIM 🇿🇼","run":"220 & 311"}],
             "timeAndPlace":{"date":"2 days ago","time":"•","place":"Harare Sports Club"},
             "overview":"South Africa won by 156 runs"},
            {"id":"85904","title":"New Zealand vs Pakistan, T20I",
             "teams":[{"team":"NZ 🇳🇿","run":"174/6 (20)"},{"team":"PAK 🇵🇰","run":"171/9 (20)"}],
             "timeAndPlace":{"date":"2 days ago","time":"•","place":"Eden Park, Auckland"},
             "overview":"New Zealand won by 3 runs"},
        ],
        "upcoming": [
            {"id":"86101","title":"India vs Australia, 4th ODI",
             "teams":[{"team":"IND 🇮🇳","run":""},{"team":"AUS 🇦🇺","run":""}],
             "timeAndPlace":{"date":"Tomorrow","time":"•","place":"Eden Gardens, Kolkata"},
             "overview":"Series level 1-1"},
            {"id":"86102","title":"England vs South Africa, 2nd Test",
             "teams":[{"team":"ENG 🏴󠁧󠁢󠁥󠁮󠁧󠁿","run":""},{"team":"SA 🇿🇦","run":""}],
             "timeAndPlace":{"date":"In 3 days","time":"•","place":"Headingley, Leeds"},
             "overview":"ENG lead series 1-0"},
            {"id":"86103","title":"Bangladesh vs Sri Lanka, 3rd ODI",
             "teams":[{"team":"BAN 🇧🇩","run":""},{"team":"SL 🇱🇰","run":""}],
             "timeAndPlace":{"date":"In 4 days","time":"•","place":"Mirpur, Dhaka"},
             "overview":"SL lead series 2-0"},
        ],
    },
    "league": {
        "live": [
            {"id":"87001","title":"Mumbai Indians vs Chennai Super Kings, IPL",
             "teams":[{"team":"MI 🔵","run":""},{"team":"CSK 🟡","run":""}],
             "timeAndPlace":{"date":"Today","time":"•","place":"Wankhede, Mumbai"},
             "overview":"Live – MI batting",
             "_sim":{"bat1":("RG Sharma",44,32,137.5),"bat2":("HH Pandya",28,18,155.6),
                     "bowl":("R Ashwin",2.4,22,1,8.25),"runs_base":96,"wkts_base":3,"overs_base":10.2,"target":None}},
            {"id":"87002","title":"RCB vs Kolkata Knight Riders, IPL",
             "teams":[{"team":"RCB 🔴","run":""},{"team":"KKR 🟣","run":""}],
             "timeAndPlace":{"date":"Today","time":"•","place":"M.Chinnaswamy, Bengaluru"},
             "overview":"Live – RCB chasing 178",
             "_sim":{"bat1":("V Kohli",58,42,138.1),"bat2":("AB de Villiers",31,19,163.2),
                     "bowl":("P Cummins",3,33,2,11.0),"runs_base":121,"wkts_base":2,"overs_base":13.0,"target":178}},
        ],
        "recent": [
            {"id":"87101","title":"Rajasthan Royals vs Delhi Capitals, IPL",
             "teams":[{"team":"RR 🩷","run":"195/5 (20)"},{"team":"DC 🔵","run":"178/8 (20)"}],
             "timeAndPlace":{"date":"Yesterday","time":"•","place":"SMS Stadium, Jaipur"},
             "overview":"Rajasthan Royals won by 17 runs"},
        ],
        "upcoming": [
            {"id":"87201","title":"LSG vs Gujarat Titans, IPL",
             "teams":[{"team":"LSG 🟦","run":""},{"team":"GT 🔵","run":""}],
             "timeAndPlace":{"date":"Tomorrow","time":"•","place":"Ekana, Lucknow"},
             "overview":"Match 38 of 74"},
        ],
    },
    "domestic": {
        "live": [
            {"id":"88001","title":"Yorkshire vs Lancashire, County Championship",
             "teams":[{"team":"Yorkshire","run":""},{"team":"Lancashire","run":""}],
             "timeAndPlace":{"date":"Today","time":"•","place":"Headingley, Leeds"},
             "overview":"Live – Day 2",
             "_sim":{"bat1":("JE Root",87,145,60.0),"bat2":("JM Bairstow",34,51,66.7),
                     "bowl":("JM Anderson",22,44,2,2.0),"runs_base":224,"wkts_base":3,"overs_base":62.4,"target":None}},
        ],
        "recent": [
            {"id":"88101","title":"NSW vs Victoria, Sheffield Shield",
             "teams":[{"team":"NSW","run":"412 & 201/5d"},{"team":"VIC","run":"318 & 197"}],
             "timeAndPlace":{"date":"Yesterday","time":"•","place":"SCG, Sydney"},
             "overview":"New South Wales won by 98 runs"},
        ],
        "upcoming": [
            {"id":"88201","title":"Mumbai vs Delhi, Ranji Trophy",
             "teams":[{"team":"Mumbai","run":""},{"team":"Delhi","run":""}],
             "timeAndPlace":{"date":"In 2 days","time":"•","place":"Wankhede, Mumbai"},
             "overview":"Quarter-final"},
        ],
    },
    "women": {
        "live": [
            {"id":"89001","title":"India Women vs Australia Women, 2nd T20I",
             "teams":[{"team":"IND-W 🇮🇳","run":""},{"team":"AUS-W 🇦🇺","run":""}],
             "timeAndPlace":{"date":"Today","time":"•","place":"DY Patil Stadium, Mumbai"},
             "overview":"Live – India Women batting",
             "_sim":{"bat1":("S Mandhana",48,38,126.3),"bat2":("HK Kaur",22,17,129.4),
                     "bowl":("EA Perry",2.3,18,1,7.2),"runs_base":94,"wkts_base":2,"overs_base":11.3,"target":149}},
        ],
        "recent": [
            {"id":"89101","title":"England Women vs NZ Women, Only Test",
             "teams":[{"team":"ENG-W 🏴󠁧󠁢󠁥󠁮󠁧󠁿","run":"369 & 158/4d"},{"team":"NZ-W 🇳🇿","run":"241 & 193"}],
             "timeAndPlace":{"date":"Yesterday","time":"•","place":"Taunton, Somerset"},
             "overview":"England Women won by 93 runs"},
        ],
        "upcoming": [
            {"id":"89201","title":"India Women vs Australia Women, 3rd T20I",
             "teams":[{"team":"IND-W 🇮🇳","run":""},{"team":"AUS-W 🇦🇺","run":""}],
             "timeAndPlace":{"date":"Tomorrow","time":"•","place":"Brabourne, Mumbai"},
             "overview":"Series tied 1-1"},
        ],
    },
}

def _sim_evolve(m: dict) -> dict:
    """Add progressive live score to a simulation match."""
    sim = m.get("_sim")
    if not sim:
        return m
    m = dict(m)
    t = int(time.time() // 60)
    extra_r = (t % 120) * 2 + (t % 7)
    extra_o = round((t % 120) * 0.15, 1)
    extra_w = min(10 - sim["wkts_base"], (t % 60) // 18)
    runs  = sim["runs_base"] + extra_r
    wkts  = min(sim["wkts_base"] + extra_w, 10)
    overs = min(round(sim["overs_base"] + extra_o, 1), 50.0)
    teams = [dict(x) for x in m["teams"]]
    teams[0]["run"] = f"{runs}/{wkts} ({overs} Ovs)"
    if sim.get("target"):
        teams[1]["run"] = f"Target: {sim['target']}"
    m["teams"] = teams
    return m

def _get_sim(mtype: str) -> dict:
    key = f"sim_{mtype}"
    cached = _get_cache(key, 55)
    if cached:
        return cached
    src = _SIM.get(mtype, _SIM["international"])
    data = {
        "live":     [_sim_evolve(m) for m in src.get("live", [])],
        "recent":   src.get("recent", []),
        "upcoming": src.get("upcoming", []),
    }
    _set_cache(key, data)
    return data

def _sim_score(match_id: str) -> dict:
    for mtype_data in _SIM.values():
        for m in mtype_data.get("live", []):
            if str(m.get("id")) != str(match_id):
                continue
            sim = m.get("_sim", {})
            if not sim:
                break
            t = int(time.time() // 60)
            runs  = sim["runs_base"]  + (t % 120)*2 + (t % 7)
            wkts  = min(sim["wkts_base"]  + (t % 60)//18, 10)
            overs = min(round(sim["overs_base"] + (t%120)*0.15, 1), 50.0)
            b1n,b1r,b1b,_ = sim["bat1"]
            b2n,b2r,b2b,_ = sim["bat2"]
            bwn,bwo,bwr,bww,bwe = sim["bowl"]
            b1r += t%40; b1b += t%55; b2r += t%25; b2b += t%33
            tgt = sim.get("target")
            needed = tgt - runs if tgt and tgt > runs else None
            if needed:
                balls = max(0, round((50-overs)*6))
                upd = f"Need {needed} runs in {balls} balls"
            else:
                upd = f"CRR: {round(runs/max(overs,0.1),2)}"
            return {
                "title": m.get("title",""),
                "update": upd,
                "liveScore": f"{runs}/{wkts} ({overs})",
                "runRate": str(round(runs/max(overs,0.1),2)),
                "batsmanOne": b1n, "batsmanOneRun": str(b1r),
                "batsmanOneBall": f"({b1b})",
                "batsmanOneSR": str(round(b1r/max(b1b,1)*100,1)),
                "batsmanTwo": b2n, "batsmanTwoRun": str(b2r),
                "batsmanTwoBall": f"({b2b})",
                "batsmanTwoSR": str(round(b2r/max(b2b,1)*100,1)),
                "bowlerOne": bwn, "bowlerOneOver": str(bwo),
                "bowlerOneRun": str(int(bwr+(t%20))),
                "bowlerOneWickets": str(bww),
                "bowlerOneEconomy": str(bwe),
            }
    return {"update": "Score unavailable", "liveScore": "—", "title": "Match"}

# ─── Public API ───────────────────────────────────────────────────────────────
def get_live_matches(mtype: str = "international") -> dict:
    """
    Return {"live": [...], "recent": [...], "upcoming": [...], "source": str}.
    Tries real APIs first; falls back to simulation.
    """
    # ── 1. cricapi.com ────────────────────────────────────────────────────────
    if config.cricapi_enabled():
        matches = _cricapi_fetch_matches()
        if matches:
            # cricapi returns all matches; bucket them roughly by status
            live     = [m for m in matches if "live" in m.get("overview","").lower()
                        or m.get("matchType","") in ("test","odi","t20")]
            recent   = [m for m in matches if "won" in m.get("overview","").lower()]
            upcoming = [m for m in matches if not m.get("teams",[{}])[0].get("run")]
            return {"live": live[:6], "recent": recent[:4], "upcoming": upcoming[:4],
                    "source": "cricapi"}

    # ── 2. Cricbuzz-Live ──────────────────────────────────────────────────────
    cb_live     = _cricbuzz_fetch("live",     mtype)
    cb_recent   = _cricbuzz_fetch("recent",   mtype)
    cb_upcoming = _cricbuzz_fetch("upcoming", mtype)
    if cb_live is not None:
        return {"live": cb_live, "recent": cb_recent or [],
                "upcoming": cb_upcoming or [], "source": "cricbuzz"}

    # ── 3. Simulation ─────────────────────────────────────────────────────────
    sim = _get_sim(mtype)
    return {**sim, "source": "simulation"}

def get_match_score(match_id: str) -> dict:
    """Return detailed score for a single match."""
    # cricapi
    score = _cricapi_fetch_score(match_id)
    if score:
        return {**score, "_source": "cricapi"}
    # cricbuzz
    score = _cricbuzz_score(match_id)
    if score:
        return {**score, "_source": "cricbuzz"}
    # simulation
    return {**_sim_score(match_id), "_source": "simulation"}

def source_label(source: str) -> str:
    labels = {
        "cricapi":    "Live · cricapi.com",
        "cricbuzz":   "Live · Cricbuzz",
        "simulation": "Demo · Connect internet for live data",
    }
    return labels.get(source, source)
