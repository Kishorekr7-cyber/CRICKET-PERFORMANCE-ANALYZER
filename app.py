import os, re, time, json
from collections import defaultdict
from urllib.parse import quote as url_quote

import pandas as pd
import numpy as np
import requests
from flask import Flask, render_template, request, jsonify

# ── New service modules (added in v2 — do not remove) ─────────────────────────
import config as cfg
import cricket_service as cs
import chatbot_service as bot

app = Flask(__name__)

# ─── JINJA2 FILTERS ──────────────────────────────────────────────────────────
@app.template_filter("urlencode")
def urlencode_filter(s): return url_quote(str(s), safe="")

@app.template_filter("commify")
def commify_filter(n):
    try: return f"{int(n):,}"
    except: return str(n)

# ─── CONSTANTS ────────────────────────────────────────────────────────────────
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

# country code suffix -> full country name
CCODE = {
    "INDIA":"India","AUS":"Australia","ENG":"England","PAK":"Pakistan",
    "SA":"South Africa","NZ":"New Zealand","WI":"West Indies","SL":"Sri Lanka",
    "BAN":"Bangladesh","ZIM":"Zimbabwe","AFG":"Afghanistan","IRE":"Ireland",
    "SCOT":"Scotland","UAE":"UAE","KENYA":"Kenya","NAM":"Namibia",
    "OMAN":"Oman","PNG":"PNG","CAN":"Canada","USA":"USA","NETH":"Netherlands",
    "NEPAL":"Nepal","HK":"Hong Kong","UGAND":"Uganda","SING":"Singapore",
    "BMUDA":"Bermuda","ITALY":"Italy","GER":"Germany","MAS":"Malaysia",
    "KUW":"Kuwait","QAT":"Qatar","SAU":"Saudi Arabia","TAN":"Tanzania",
    "BOT":"Botswana","RWA":"Rwanda","SWA":"Eswatini",
}

FLAG = {
    "India":"🇮🇳","Australia":"🇦🇺","England":"🏴󠁧󠁢󠁥󠁮󠁧󠁿","Pakistan":"🇵🇰",
    "South Africa":"🇿🇦","New Zealand":"🇳🇿","West Indies":"🏝️","Sri Lanka":"🇱🇰",
    "Bangladesh":"🇧🇩","Zimbabwe":"🇿🇼","Afghanistan":"🇦🇫","Ireland":"🇮🇪",
    "Scotland":"🏴󠁧󠁢󠁳󠁣󠁴󠁿","Netherlands":"🇳🇱","UAE":"🇦🇪","Nepal":"🇳🇵",
    "Kenya":"🇰🇪","Canada":"🇨🇦","USA":"🇺🇸","Namibia":"🇳🇦","Oman":"🇴🇲",
    "PNG":"🇵🇬","Hong Kong":"🇭🇰","Uganda":"🇺🇬","Singapore":"🇸🇬",
    "Bermuda":"🇧🇲","ICC":"🌍","Asia":"🌏",
}

def flag(c): return FLAG.get(c, "🏏")

# ─── CSV LOADING & PARSING ────────────────────────────────────────────────────
def _load_raw(fname):
    path = os.path.join(DATA_DIR, fname)
    if not os.path.exists(path): return pd.DataFrame()
    try:
        df = pd.read_csv(path)
        df.columns = [str(c).strip() for c in df.columns]
        return df
    except Exception as e:
        print(f"[WARN] Could not load {fname}: {e}")
        return pd.DataFrame()

def parse_raw_name(raw):
    """'V Kohli (INDIA)' -> ('V Kohli', 'India')"""
    m = re.match(r'^(.+?)\s*\(([^)]+)\)$', str(raw).strip())
    if m:
        name_part = m.group(1).strip()
        codes = m.group(2).strip().split('/')
        # last code is usually the team
        for code in reversed(codes):
            country = CCODE.get(code.strip())
            if country: return name_part, country
        # fallback: last code raw
        return name_part, codes[-1].strip()
    return str(raw).strip(), "Unknown"

def clean_num(v, default=0.0):
    try:
        s = str(v).replace(",","").replace("*","").strip()
        if s in ("-","","nan","DNB","TDNB","N/A"): return default
        return float(s)
    except: return default

# ── Pre-process: add clean 'Name' and 'Country' columns ──────────────────────
def enrich_batting(df):
    if df.empty or "Player" not in df.columns: return df
    df = df.copy()
    parsed = df["Player"].apply(parse_raw_name)
    df["Name"]    = [p[0] for p in parsed]
    df["Country"] = [p[1] for p in parsed]
    for c in ["Runs","Mat","Inns","Ave","SR","100","50","4s","6s","NO","BF"]:
        if c in df.columns:
            df[c] = df[c].apply(clean_num)
    if "HS" in df.columns:
        df["HS"] = df["HS"].astype(str).str.replace("*","",regex=False).str.strip()
    # Deduplicate: keep highest-runs row per player name
    sort_col = "Runs" if "Runs" in df.columns else "Mat"
    df = df.sort_values(sort_col, ascending=False).drop_duplicates(subset=["Name"], keep="first")
    return df.reset_index(drop=True)

def enrich_bowling(df):
    if df.empty or "Player" not in df.columns: return df
    df = df.copy()
    parsed = df["Player"].apply(parse_raw_name)
    df["Name"]    = [p[0] for p in parsed]
    df["Country"] = [p[1] for p in parsed]
    for c in ["Wkts","Mat","Inns","Runs","Balls","Ave","Econ","SR","4","5","10"]:
        if c in df.columns:
            df[c] = df[c].apply(clean_num)
    # Deduplicate: keep most wickets per player name
    sort_col = "Wkts" if "Wkts" in df.columns else "Mat"
    df = df.sort_values(sort_col, ascending=False).drop_duplicates(subset=["Name"], keep="first")
    return df.reset_index(drop=True)

def enrich_fielding(df):
    if df.empty or "Player" not in df.columns: return df
    df = df.copy()
    parsed = df["Player"].apply(parse_raw_name)
    df["Name"]    = [p[0] for p in parsed]
    df["Country"] = [p[1] for p in parsed]
    df = df.drop_duplicates(subset=["Name"], keep="first")
    return df.reset_index(drop=True)

# ── Load all data ─────────────────────────────────────────────────────────────
bat_test  = enrich_batting(_load_raw("test.csv"))
bat_odi   = enrich_batting(_load_raw("ODI_data.csv"))
bat_t20   = enrich_batting(_load_raw("t20.csv"))
bowl_test = enrich_bowling(_load_raw("Bowling_test.csv"))
bowl_odi  = enrich_bowling(_load_raw("Bowling_ODI.csv"))
bowl_t20  = enrich_bowling(_load_raw("Bowling_t20.csv"))
fld_test  = enrich_fielding(_load_raw("Fielding_test.csv"))
fld_odi   = enrich_fielding(_load_raw("Fielding_ODI.csv"))
fld_t20   = enrich_fielding(_load_raw("Fielding_t20.csv"))

# ── Player images from master CSV ─────────────────────────────────────────────
_IMG_BY_LAST = defaultdict(list)  # lastname_lower -> [{fullname, country, image}]

def _build_image_index():
    df = _load_raw("players_data_with_all_info.csv")
    if df.empty: return
    for _, row in df.iterrows():
        full    = str(row.get("fullname","")).strip()
        country = str(row.get("country_name","")).strip().lower()
        image   = str(row.get("image_path","")).strip()
        if not full: continue
        last = full.split()[-1].lower()
        _IMG_BY_LAST[last].append({"fullname":full,"country":country,"image":image})

_build_image_index()

def _player_image(initials_name: str, country: str) -> str:
    """Look up real player photo URL; fall back to coloured initials avatar."""
    last = initials_name.strip().split()[-1].lower()
    country_l = country.lower()
    candidates = _IMG_BY_LAST.get(last, [])
    best = None
    for c in candidates:
        real = "placeholder" not in c["image"] and c["image"].startswith("http")
        if c["country"] == country_l and real:
            best = c["image"]; break
    if not best:
        for c in candidates:
            if "placeholder" not in c["image"] and c["image"].startswith("http"):
                best = c["image"]; break
    if best:
        return best
    # Fallback: initials avatar
    seed = url_quote(initials_name)
    return f"https://api.dicebear.com/7.x/initials/svg?seed={seed}&backgroundColor=0a2a6e,0d3b8e,1a3a8e&textColor=ffffff&fontSize=38&fontWeight=700&size=200"

# ─── PLAYER HELPERS ───────────────────────────────────────────────────────────
def _batting_stats(name: str, df: pd.DataFrame) -> dict:
    if df.empty or "Name" not in df.columns: return {}
    rows = df[df["Name"].str.lower() == name.lower()]
    if rows.empty: return {}
    r = rows.iloc[0]
    def g(col, d=0): return r[col] if col in r.index else d
    return {
        "matches": int(clean_num(g("Mat"))),
        "innings": int(clean_num(g("Inns"))),
        "runs":    int(clean_num(g("Runs"))),
        "hs":      str(g("HS","-")),
        "avg":     round(clean_num(g("Ave")), 2),
        "sr":      round(clean_num(g("SR")), 2),
        "100s":    int(clean_num(g("100"))),
        "50s":     int(clean_num(g("50"))),
        "4s":      int(clean_num(g("4s"))),
        "6s":      int(clean_num(g("6s"))),
        "no":      int(clean_num(g("NO"))),
    }

def _bowling_stats(name: str, df: pd.DataFrame) -> dict:
    if df.empty or "Name" not in df.columns: return {}
    rows = df[df["Name"].str.lower() == name.lower()]
    if rows.empty: return {}
    r = rows.iloc[0]
    def g(col, d=0): return r[col] if col in r.index else d
    return {
        "matches":  int(clean_num(g("Mat"))),
        "innings":  int(clean_num(g("Inns"))),
        "wickets":  int(clean_num(g("Wkts"))),
        "economy":  round(clean_num(g("Econ")), 2),
        "avg":      round(clean_num(g("Ave")), 2),
        "sr":       round(clean_num(g("SR")), 2),
        "bbi":      str(g("BBI","-")),
        "bbm":      str(g("BBM","-")) if "BBM" in r.index else "-",
        "5w":       int(clean_num(g("5"))),
        "10w":      int(clean_num(g("10"))) if "10" in r.index else 0,
    }

def get_country(name: str) -> str:
    for df in [bat_odi, bat_test, bat_t20]:
        if df.empty or "Name" not in df.columns: continue
        rows = df[df["Name"].str.lower() == name.lower()]
        if not rows.empty:
            return str(rows.iloc[0].get("Country","Unknown"))
    return "Unknown"

def all_players() -> list:
    names = set()
    for df in [bat_test, bat_odi, bat_t20]:
        if not df.empty and "Name" in df.columns:
            names.update(df["Name"].dropna().tolist())
    return sorted(n for n in names if n and str(n).lower() not in ("nan",""))

# ─── LIVE DATA SYSTEM ─────────────────────────────────────────────────────────
CRICBUZZ_BASE = "https://cricbuzz-live.vercel.app"

_SIM = {
  "international": {
    "live": [
      {"id":"86001","title":"India vs Australia, 3rd ODI","teams":[{"team":"IND 🇮🇳","run":""},{"team":"AUS 🇦🇺","run":""}],"timeAndPlace":{"date":"Today","time":"•","place":"at Wankhede Stadium, Mumbai"},"overview":"Live – India batting","_sim":{"bat1":("V Kohli",72,81,88.9),"bat2":("RG Sharma",45,52,86.5),"bowl":("P Cummins",7,38,0,5.43),"runs_base":187,"wkts_base":2,"overs_base":33.2,"target":None}},
      {"id":"86002","title":"England vs South Africa, 1st Test","teams":[{"team":"ENG 🏴󠁧󠁢󠁥󠁮󠁧󠁿","run":""},{"team":"SA 🇿🇦","run":""}],"timeAndPlace":{"date":"Today","time":"•","place":"at Lord's, London"},"overview":"Live – Day 3","_sim":{"bat1":("JE Root",118,210,56.2),"bat2":("BA Stokes",34,61,55.7),"bowl":("KA Rabada",24,67,3,2.80),"runs_base":312,"wkts_base":4,"overs_base":89.4,"target":410}},
      {"id":"86003","title":"Pakistan vs New Zealand, 2nd T20I","teams":[{"team":"PAK 🇵🇰","run":""},{"team":"NZ 🇳🇿","run":""}],"timeAndPlace":{"date":"Today","time":"•","place":"at National Stadium, Karachi"},"overview":"Live – Pakistan batting","_sim":{"bat1":("Babar Azam",63,44,143.2),"bat2":("Shahid Afridi",21,13,161.5),"bowl":("TA Boult",3,28,1,9.33),"runs_base":124,"wkts_base":2,"overs_base":13.4,"target":None}},
    ],
    "recent": [
      {"id":"85901","title":"Sri Lanka vs Bangladesh, 2nd ODI","teams":[{"team":"SL 🇱🇰","run":"287/6 (50)"},{"team":"BAN 🇧🇩","run":"241 (46.3)"}],"timeAndPlace":{"date":"Yesterday","time":"•","place":"at R.Premadasa, Colombo"},"overview":"Sri Lanka won by 46 runs"},
      {"id":"85902","title":"West Indies vs Afghanistan, T20I","teams":[{"team":"WI 🏝️","run":"198/4 (20)"},{"team":"AFG 🇦🇫","run":"182/7 (20)"}],"timeAndPlace":{"date":"Yesterday","time":"•","place":"at Sabina Park, Kingston"},"overview":"West Indies won by 16 runs"},
      {"id":"85903","title":"South Africa vs Zimbabwe, Test","teams":[{"team":"SA 🇿🇦","run":"503/8d & 184"},{"team":"ZIM 🇿🇼","run":"220 & 311"}],"timeAndPlace":{"date":"2 days ago","time":"•","place":"at Harare Sports Club"},"overview":"South Africa won by 156 runs"},
      {"id":"85904","title":"New Zealand vs Pakistan, T20I","teams":[{"team":"NZ 🇳🇿","run":"174/6 (20)"},{"team":"PAK 🇵🇰","run":"171/9 (20)"}],"timeAndPlace":{"date":"2 days ago","time":"•","place":"at Eden Park, Auckland"},"overview":"New Zealand won by 3 runs"},
    ],
    "upcoming": [
      {"id":"86101","title":"India vs Australia, 4th ODI","teams":[{"team":"IND 🇮🇳","run":""},{"team":"AUS 🇦🇺","run":""}],"timeAndPlace":{"date":"Tomorrow","time":"•","place":"at Eden Gardens, Kolkata"},"overview":"Series level 1-1"},
      {"id":"86102","title":"England vs South Africa, 2nd Test","teams":[{"team":"ENG 🏴󠁧󠁢󠁥󠁮󠁧󠁿","run":""},{"team":"SA 🇿🇦","run":""}],"timeAndPlace":{"date":"In 3 days","time":"•","place":"at Headingley, Leeds"},"overview":"ENG lead series 1-0"},
      {"id":"86103","title":"Bangladesh vs Sri Lanka, 3rd ODI","teams":[{"team":"BAN 🇧🇩","run":""},{"team":"SL 🇱🇰","run":""}],"timeAndPlace":{"date":"In 4 days","time":"•","place":"at Mirpur, Dhaka"},"overview":"SL lead series 2-0"},
    ],
  },
  "league": {
    "live": [
      {"id":"87001","title":"Mumbai Indians vs Chennai Super Kings, IPL","teams":[{"team":"MI 🔵","run":""},{"team":"CSK 🟡","run":""}],"timeAndPlace":{"date":"Today","time":"•","place":"at Wankhede Stadium, Mumbai"},"overview":"Live – MI batting","_sim":{"bat1":("RG Sharma",44,32,137.5),"bat2":("HH Pandya",28,18,155.6),"bowl":("R Ashwin",2.4,22,1,8.25),"runs_base":96,"wkts_base":3,"overs_base":10.2,"target":None}},
      {"id":"87002","title":"RCB vs Kolkata Knight Riders, IPL","teams":[{"team":"RCB 🔴","run":""},{"team":"KKR 🟣","run":""}],"timeAndPlace":{"date":"Today","time":"•","place":"at M.Chinnaswamy, Bengaluru"},"overview":"Live – RCB chasing 178","_sim":{"bat1":("V Kohli",58,42,138.1),"bat2":("AB de Villiers",31,19,163.2),"bowl":("P Cummins",3,33,2,11.0),"runs_base":121,"wkts_base":2,"overs_base":13.0,"target":178}},
    ],
    "recent": [
      {"id":"87101","title":"Rajasthan Royals vs Delhi Capitals, IPL","teams":[{"team":"RR 🩷","run":"195/5 (20)"},{"team":"DC 🔵","run":"178/8 (20)"}],"timeAndPlace":{"date":"Yesterday","time":"•","place":"at SMS Stadium, Jaipur"},"overview":"Rajasthan Royals won by 17 runs"},
    ],
    "upcoming": [
      {"id":"87201","title":"LSG vs Gujarat Titans, IPL","teams":[{"team":"LSG 🟦","run":""},{"team":"GT 🔵","run":""}],"timeAndPlace":{"date":"Tomorrow","time":"•","place":"at Ekana, Lucknow"},"overview":"Match 38"},
    ],
  },
  "domestic": {
    "live": [
      {"id":"88001","title":"Yorkshire vs Lancashire, County Champ.","teams":[{"team":"YRK","run":""},{"team":"LAN","run":""}],"timeAndPlace":{"date":"Today","time":"•","place":"at Headingley, Leeds"},"overview":"Live – Day 2","_sim":{"bat1":("JE Root",87,145,60.0),"bat2":("JM Bairstow",34,51,66.7),"bowl":("JM Anderson",22,44,2,2.0),"runs_base":224,"wkts_base":3,"overs_base":62.4,"target":None}},
    ],
    "recent": [
      {"id":"88101","title":"NSW vs Victoria, Sheffield Shield","teams":[{"team":"NSW","run":"412 & 201/5d"},{"team":"VIC","run":"318 & 197"}],"timeAndPlace":{"date":"Yesterday","time":"•","place":"at SCG, Sydney"},"overview":"New South Wales won by 98 runs"},
    ],
    "upcoming": [
      {"id":"88201","title":"Mumbai vs Delhi, Ranji Trophy","teams":[{"team":"MUM","run":""},{"team":"DEL","run":""}],"timeAndPlace":{"date":"In 2 days","time":"•","place":"at Wankhede, Mumbai"},"overview":"Quarter-final"},
    ],
  },
  "women": {
    "live": [
      {"id":"89001","title":"India Women vs Australia Women, 2nd T20I","teams":[{"team":"IND-W 🇮🇳","run":""},{"team":"AUS-W 🇦🇺","run":""}],"timeAndPlace":{"date":"Today","time":"•","place":"at DY Patil Stadium, Mumbai"},"overview":"Live – India Women batting","_sim":{"bat1":("S Mandhana",48,38,126.3),"bat2":("HK Kaur",22,17,129.4),"bowl":("EA Perry",2.3,18,1,7.2),"runs_base":94,"wkts_base":2,"overs_base":11.3,"target":149}},
    ],
    "recent": [
      {"id":"89101","title":"England Women vs NZ Women, Only Test","teams":[{"team":"ENG-W 🏴󠁧󠁢󠁥󠁮󠁧󠁿","run":"369 & 158/4d"},{"team":"NZ-W 🇳🇿","run":"241 & 193"}],"timeAndPlace":{"date":"Yesterday","time":"•","place":"at Taunton, Somerset"},"overview":"England Women won by 93 runs"},
    ],
    "upcoming": [
      {"id":"89201","title":"India Women vs Australia Women, 3rd T20I","teams":[{"team":"IND-W 🇮🇳","run":""},{"team":"AUS-W 🇦🇺","run":""}],"timeAndPlace":{"date":"Tomorrow","time":"•","place":"at Brabourne, Mumbai"},"overview":"Series tied 1-1"},
    ],
  },
}

def _evolve(m: dict) -> dict:
    """Add live score numbers to a simulation match."""
    sim = m.get("_sim"); m = dict(m)
    if not sim: return m
    t = int(time.time() // 60)
    extra_r = (t % 120) * 2 + (t % 7)
    extra_o = round((t % 120) * 0.15, 1)
    extra_w = min(10 - sim["wkts_base"], (t % 60) // 18)
    runs  = sim["runs_base"]  + extra_r
    wkts  = sim["wkts_base"]  + extra_w
    overs = round(sim["overs_base"] + extra_o, 1)
    overs = min(overs, 50.0); wkts = min(wkts, 10)
    teams = [dict(sim_t) for sim_t in m["teams"]]
    teams[0]["run"] = f"{runs}/{wkts} ({overs} Ovs)"
    if sim.get("target"):
        teams[1]["run"] = f"Target: {sim['target']}"
    m["teams"] = teams
    return m

_SIM_CACHE: dict = {}

def _get_sim(mtype: str) -> dict:
    now = time.time()
    if mtype in _SIM_CACHE and now - _SIM_CACHE[mtype]["ts"] < 55:
        return _SIM_CACHE[mtype]["data"]
    src = _SIM.get(mtype, _SIM["international"])
    data = {
        "live":     [_evolve(m) for m in src.get("live", [])],
        "recent":   src.get("recent", []),
        "upcoming": src.get("upcoming", []),
    }
    _SIM_CACHE[mtype] = {"ts": now, "data": data}
    return data

def _sim_score(match_id: str) -> dict:
    mid = str(match_id)
    for mtype_data in _SIM.values():
        for m in mtype_data.get("live", []):
            if str(m.get("id")) == mid:
                sim = m.get("_sim", {})
                if not sim: break
                t = int(time.time() // 60)
                extra_r = (t % 120) * 2 + (t % 7)
                extra_w = min(10 - sim["wkts_base"], (t % 60) // 18)
                extra_o = round((t % 120) * 0.15, 1)
                runs    = sim["runs_base"] + extra_r
                wkts    = sim["wkts_base"] + extra_w
                overs   = round(sim["overs_base"] + extra_o, 1)
                b1n,b1r,b1b,b1sr = sim["bat1"]
                b2n,b2r,b2b,b2sr = sim["bat2"]
                bwn,bwo,bwr,bww,bwe = sim["bowl"]
                b1r += t%40; b1b += t%55; b2r += t%25; b2b += t%33
                tgt = sim.get("target")
                needed = tgt - runs if tgt else None
                if needed and needed > 0:
                    balls_left = max(0, round((50 - overs)*6))
                    upd = f"Need {needed} runs in {balls_left} balls"
                else:
                    rr = round(runs/max(overs,0.1),2)
                    upd = f"CRR: {rr}"
                return {
                    "title": m.get("title",""), "update": upd,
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
                    "bowlerOneWickets": str(bww), "bowlerOneEconomy": str(bwe),
                }
    return {"update":"Score unavailable","liveScore":"—","title":"Match"}

def _fetch_live_all(mtype: str) -> dict:
    """Try real API; fall back to simulation."""
    real = {"live": None, "recent": None, "upcoming": None}
    for bucket in ("live", "recent", "upcoming"):
        try:
            r = requests.get(f"{CRICBUZZ_BASE}/v1/matches/{bucket}",
                             params={"type": mtype}, timeout=4)
            if r.status_code == 200:
                real[bucket] = r.json().get("data", {}).get("matches", [])
        except Exception:
            pass
    sim = _get_sim(mtype)
    return {
        "live":     real["live"]     if real["live"]     is not None else sim["live"],
        "recent":   real["recent"]   if real["recent"]   is not None else sim["recent"],
        "upcoming": real["upcoming"] if real["upcoming"] is not None else sim["upcoming"],
        "source":   "live" if real["live"] is not None else "simulation",
    }

# ─── BOT DATA INJECTION (v2) — called after all data is loaded ────────────────
# We use a deferred pattern so all_players() works at call time
def _inject_bot():
    bot.inject_data(
        bat_data         = {"Test": bat_test, "ODI": bat_odi, "T20I": bat_t20},
        bowl_data        = {"Test": bowl_test,"ODI": bowl_odi,"T20I": bowl_t20},
        player_list_fn   = all_players,
        batting_stats_fn = _batting_stats,
        bowling_stats_fn = _bowling_stats,
        get_country_fn   = get_country,
        clean_num_fn     = clean_num,
    )

_inject_bot()

# ─── ROUTES ──────────────────────────────────────────────────────────────────
@app.route("/")
def index(): return render_template("index.html")

@app.route("/dashboard")
def dashboard():
    players = all_players()

    # Stats cards
    total_players = len(players)
    total_runs = 0
    for df in [bat_test, bat_odi, bat_t20]:
        if not df.empty and "Runs" in df.columns:
            total_runs += int(df["Runs"].apply(clean_num).sum())
    total_matches = 0
    for df in [bat_test, bat_odi, bat_t20]:
        if not df.empty and "Mat" in df.columns:
            total_matches += int(df["Mat"].apply(clean_num).sum())

    # Top run-scorers across all formats combined
    combined_bat = []
    for df, fmt in [(bat_test,"Test"),(bat_odi,"ODI"),(bat_t20,"T20I")]:
        if df.empty or "Name" not in df.columns or "Runs" not in df.columns: continue
        sub = df[["Name","Country","Runs"]].copy()
        sub["Runs"] = sub["Runs"].apply(clean_num)
        combined_bat.append(sub)
    top_batters = []
    if combined_bat:
        combined = pd.concat(combined_bat).groupby("Name").agg(
            total_runs=("Runs","sum"), Country=("Country","first")
        ).reset_index().sort_values("total_runs", ascending=False).head(10)
        for _, row in combined.iterrows():
            name = str(row["Name"]); country = str(row["Country"])
            top_batters.append({
                "name": name, "country": country, "flag": flag(country),
                "runs": int(row["total_runs"]),
                "img":  _player_image(name, country),
            })

    # Top wicket-takers
    combined_bowl = []
    for df in [bowl_test, bowl_odi, bowl_t20]:
        if df.empty or "Name" not in df.columns or "Wkts" not in df.columns: continue
        sub = df[["Name","Country","Wkts"]].copy()
        sub["Wkts"] = sub["Wkts"].apply(clean_num)
        combined_bowl.append(sub)
    top_bowlers = []
    if combined_bowl:
        combined = pd.concat(combined_bowl).groupby("Name").agg(
            total_wkts=("Wkts","sum"), Country=("Country","first")
        ).reset_index().sort_values("total_wkts", ascending=False).head(10)
        for _, row in combined.iterrows():
            name = str(row["Name"]); country = str(row["Country"])
            top_bowlers.append({
                "name": name, "country": country, "flag": flag(country),
                "wickets": int(row["total_wkts"]),
                "img":     _player_image(name, country),
            })

    # Countries
    countries = set()
    for df in [bat_test, bat_odi, bat_t20]:
        if not df.empty and "Country" in df.columns:
            countries.update(df["Country"].dropna().unique())
    countries = sorted(c for c in countries if c not in ("Unknown","ICC","Asia",""))

    return render_template("dashboard.html",
        total_players=total_players,
        total_matches=total_matches,
        total_runs=total_runs,
        top_batters=top_batters,
        top_bowlers=top_bowlers,
        countries=countries[:20],
        all_players=players[:500],
    )

@app.route("/player/<path:name>")
def player_profile(name):
    bat_map  = {"Test": bat_test,  "ODI": bat_odi,  "T20I": bat_t20}
    bowl_map = {"Test": bowl_test, "ODI": bowl_odi, "T20I": bowl_t20}
    batting  = {fmt: _batting_stats(name, df)  for fmt, df in bat_map.items()}
    bowling  = {fmt: _bowling_stats(name, df) for fmt, df in bowl_map.items()}
    country  = get_country(name)
    return render_template("player.html",
        player_name=name, country=country, flag=flag(country),
        img=_player_image(name, country),
        batting=batting, bowling=bowling,
    )

@app.route("/compare")
def compare():
    players = all_players()
    p1 = request.args.get("p1",""); p2 = request.args.get("p2","")
    fmt = request.args.get("fmt","ODI")
    bat_map  = {"Test": bat_test,  "ODI": bat_odi,  "T20I": bat_t20}
    bowl_map = {"Test": bowl_test, "ODI": bowl_odi, "T20I": bowl_t20}
    cmp_data = {}; bat_winners = {}; bowl_winners = {}
    if p1 and p2:
        for pname in [p1, p2]:
            country = get_country(pname)
            cmp_data[pname] = {
                "batting": _batting_stats(pname, bat_map.get(fmt, bat_odi)),
                "bowling": _bowling_stats(pname, bowl_map.get(fmt, bowl_odi)),
                "country": country, "flag": flag(country),
                "img":     _player_image(pname, country),
            }
        b1 = cmp_data[p1]["batting"]; b2 = cmp_data[p2]["batting"]
        for key in ["matches","innings","runs","avg","sr","100s","50s","4s","6s"]:
            v1 = clean_num(b1.get(key,0)); v2 = clean_num(b2.get(key,0))
            bat_winners[key] = "p1" if v1>v2 else ("p2" if v2>v1 else "tie")
        w1 = cmp_data[p1]["bowling"]; w2 = cmp_data[p2]["bowling"]
        for key in ["matches","wickets","5w","10w"]:
            v1 = clean_num(w1.get(key,0)); v2 = clean_num(w2.get(key,0))
            bowl_winners[key] = "p1" if v1>v2 else ("p2" if v2>v1 else "tie")
        for key in ["economy","avg","sr"]:
            v1 = clean_num(w1.get(key,0)); v2 = clean_num(w2.get(key,0))
            if v1==0 and v2==0: bowl_winners[key]="tie"
            elif v1==0: bowl_winners[key]="p2"
            elif v2==0: bowl_winners[key]="p1"
            else: bowl_winners[key]="p1" if v1<v2 else ("p2" if v2<v1 else "tie")
    return render_template("compare.html",
        all_players=players, p1=p1, p2=p2, fmt=fmt,
        cmp_data=cmp_data, bat_winners=bat_winners, bowl_winners=bowl_winners,
    )

@app.route("/leaderboard")
def leaderboard():
    fmt = request.args.get("fmt","ODI")
    cat = request.args.get("cat","batting")
    country_f = request.args.get("country","")
    limit = min(int(request.args.get("limit",50)), 200)
    bat_map  = {"Test":bat_test, "ODI":bat_odi, "T20I":bat_t20}
    bowl_map = {"Test":bowl_test,"ODI":bowl_odi,"T20I":bowl_t20}
    rows = []
    if cat == "batting":
        df = bat_map.get(fmt, bat_odi)
        if not df.empty and "Name" in df.columns:
            sub = df.copy()
            sub["_runs"] = sub["Runs"].apply(clean_num) if "Runs" in sub.columns else 0
            if country_f:
                sub = sub[sub["Country"].str.lower() == country_f.lower()]
            sub = sub.sort_values("_runs", ascending=False).head(limit)
            for i, (_, r) in enumerate(sub.iterrows(), 1):
                name = str(r["Name"]); cntry = str(r.get("Country",""))
                rows.append({"rank":i,"name":name,"country":cntry,"flag":flag(cntry),
                    "img":_player_image(name,cntry),
                    "runs":int(clean_num(r.get("Runs",0))),
                    "avg":round(clean_num(r.get("Ave",0)),2),
                    "sr":round(clean_num(r.get("SR",0)),2),
                    "100s":int(clean_num(r.get("100",0))),
                })
    else:
        df = bowl_map.get(fmt, bowl_odi)
        if not df.empty and "Name" in df.columns:
            sub = df.copy()
            sub["_wkts"] = sub["Wkts"].apply(clean_num) if "Wkts" in sub.columns else 0
            if country_f:
                sub = sub[sub["Country"].str.lower() == country_f.lower()]
            sub = sub[sub["_wkts"] > 0].sort_values("_wkts", ascending=False).head(limit)
            for i, (_, r) in enumerate(sub.iterrows(), 1):
                name = str(r["Name"]); cntry = str(r.get("Country",""))
                rows.append({"rank":i,"name":name,"country":cntry,"flag":flag(cntry),
                    "img":_player_image(name,cntry),
                    "wickets":int(clean_num(r.get("Wkts",0))),
                    "economy":round(clean_num(r.get("Econ",0)),2),
                    "avg":round(clean_num(r.get("Ave",0)),2),
                    "bbi":str(r.get("BBI","-")),
                })
    countries = set()
    for df in [bat_test,bat_odi,bat_t20]:
        if not df.empty and "Country" in df.columns:
            countries.update(df["Country"].dropna().unique())
    countries = sorted(c for c in countries if c not in ("Unknown","ICC","Asia",""))
    return render_template("leaderboard.html",
        rows=rows, fmt=fmt, cat=cat, country=country_f, countries=countries,
    )

# ─── API ENDPOINTS ────────────────────────────────────────────────────────────
@app.route("/api/players")
def api_players():
    q = request.args.get("q","").lower()
    players = all_players()
    if q: players = [p for p in players if q in p.lower()]
    return jsonify(players[:50])

@app.route("/api/player/<path:name>")
def api_player(name):
    country = get_country(name)
    return jsonify({
        "batting":{
            "Test":_batting_stats(name,bat_test),
            "ODI":_batting_stats(name,bat_odi),
            "T20I":_batting_stats(name,bat_t20),
        },
        "bowling":{
            "Test":_bowling_stats(name,bowl_test),
            "ODI":_bowling_stats(name,bowl_odi),
            "T20I":_bowling_stats(name,bowl_t20),
        },
        "country":country,"flag":flag(country),
        "img":_player_image(name,country),
    })

@app.route("/api/live")
def api_live():
    """Live match data — tries cricapi.com → Cricbuzz → simulation."""
    mtype = request.args.get("type", "international")
    data  = cs.get_live_matches(mtype)
    return jsonify(data)

@app.route("/api/score/<match_id>")
def api_score(match_id):
    """Detailed score for a single match — tries real APIs then simulation."""
    return jsonify(cs.get_match_score(str(match_id)))

@app.route("/api/filter")
def api_filter():
    country_f = request.args.get("country","").lower()
    fmt = request.args.get("fmt","ODI")
    limit = int(request.args.get("limit",20))
    df = {"Test":bat_test,"ODI":bat_odi,"T20I":bat_t20}.get(fmt, bat_odi)
    if df.empty or "Name" not in df.columns: return jsonify([])
    sub = df.copy()
    sub["_runs"] = sub["Runs"].apply(clean_num) if "Runs" in sub.columns else 0
    if country_f: sub = sub[sub["Country"].str.lower() == country_f]
    sub = sub.sort_values("_runs", ascending=False).head(limit)
    result = []
    for _, r in sub.iterrows():
        name = str(r["Name"]); cntry = str(r.get("Country",""))
        result.append({
            "name":name,"country":cntry,"flag":flag(cntry),
            "runs":int(clean_num(r.get("Runs",0))),
            "img":_player_image(name,cntry),
        })
    return jsonify(result)

@app.route("/api/chatbot", methods=["POST"])
def chatbot():
    """
    AI-powered chatbot endpoint.
    Tries OpenAI → Anthropic → built-in rule-based bot in that order.
    Configure which backend via AI_BACKEND in .env
    """
    data    = request.get_json() or {}
    message = data.get("message","").strip()
    history = data.get("history", [])   # [{role, content}, ...]
    if not message:
        return jsonify({"reply":"Please type a message.", "backend":"local"})
    result = bot.get_reply(message, history)
    return jsonify(result)

@app.route("/api/status")
def api_status():
    """Return app health, AI backend info, and data stats."""
    bot_info = bot.backend_status()
    return jsonify({
        "app":    cfg.APP_NAME,
        "version": cfg.APP_VERSION,
        "data": {
            "bat_odi":    len(bat_odi),
            "bat_test":   len(bat_test),
            "bat_t20":    len(bat_t20),
            "bowl_test":  len(bowl_test),
            "bowl_odi":   len(bowl_odi),
            "bowl_t20":   len(bowl_t20),
            "players":    len(all_players()),
        },
        "chatbot": bot_info,
        "live_api": {
            "cricapi_enabled": cfg.cricapi_enabled(),
            "cricbuzz_base":   cfg.CRICBUZZ_BASE,
        },
    })

@app.errorhandler(404)
def e404(e): return render_template("error.html",code=404,message="Page not found",detail="The page you're looking for doesn't exist."),404
@app.errorhandler(500)
def e500(e): return render_template("error.html",code=500,message="Server error",detail="Something went wrong. Please try again."),500

if __name__ == "__main__":
    app.run(debug=True, port=5000)
