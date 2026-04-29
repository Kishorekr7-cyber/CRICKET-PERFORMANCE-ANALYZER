"""
chatbot_service.py — AI-powered chatbot for Cricket Performance Analyzer.

Backend priority:
  1. OpenAI GPT (if OPENAI_API_KEY set in .env)
  2. Anthropic Claude (if ANTHROPIC_API_KEY set in .env)
  3. Built-in rule-based bot (always works, no API key needed)

The rule-based bot is surprisingly capable — it understands player stats,
country filters, format-specific queries, and navigation hints.
"""
import logging
import config

log = logging.getLogger(__name__)

# ─── System prompt for AI backends ───────────────────────────────────────────
_SYSTEM_PROMPT = """You are CricBot, an expert cricket analytics assistant embedded in the
Cricket Performance Analyzer application.

You help users with:
- Player career statistics (batting averages, run totals, wickets, economy rates)
- Format comparisons (Test, ODI, T20I)
- Country/team performance
- Match types and cricket rules
- Navigating the app (Dashboard, Leaderboard, Compare pages)

Keep responses concise (under 150 words), friendly, and cricket-focused.
Use emojis sparingly but appropriately (🏏 🎯 🏆 📊).
Format stats as bullet points when listing multiple players.
If asked about something unrelated to cricket, politely redirect to cricket topics.
"""

# ─── OpenAI backend ──────────────────────────────────────────────────────────
def _openai_chat(message: str, history: list) -> str:
    try:
        from openai import OpenAI
        client = OpenAI(api_key=config.OPENAI_API_KEY)
        messages = [{"role": "system", "content": _SYSTEM_PROMPT}]
        for h in history[-6:]:   # keep last 6 turns for context
            messages.append({"role": h["role"], "content": h["content"]})
        messages.append({"role": "user", "content": message})
        resp = client.chat.completions.create(
            model=config.OPENAI_MODEL,
            messages=messages,
            max_tokens=250,
            temperature=0.7,
        )
        return resp.choices[0].message.content.strip()
    except Exception as exc:
        log.warning("OpenAI error: %s", exc)
        raise

# ─── Anthropic backend ───────────────────────────────────────────────────────
def _anthropic_chat(message: str, history: list) -> str:
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
        messages = []
        for h in history[-6:]:
            messages.append({"role": h["role"], "content": h["content"]})
        messages.append({"role": "user", "content": message})
        resp = client.messages.create(
            model=config.ANTHROPIC_MODEL,
            max_tokens=250,
            system=_SYSTEM_PROMPT,
            messages=messages,
        )
        return resp.content[0].text.strip()
    except Exception as exc:
        log.warning("Anthropic error: %s", exc)
        raise

# ─── Rule-based bot ───────────────────────────────────────────────────────────
# These functions are injected by app.py so the chatbot has access to live data.
_bat_data:  dict = {}   # {"Test": df, "ODI": df, "T20I": df}
_bowl_data: dict = {}
_player_list_fn = None
_batting_stats_fn = None
_bowling_stats_fn = None
_get_country_fn = None
_clean_num_fn = None

def inject_data(bat_data, bowl_data, player_list_fn, batting_stats_fn,
                bowling_stats_fn, get_country_fn, clean_num_fn):
    """Called once from app.py to give the chatbot access to the loaded dataframes."""
    global _bat_data, _bowl_data, _player_list_fn, _batting_stats_fn
    global _bowling_stats_fn, _get_country_fn, _clean_num_fn
    _bat_data        = bat_data
    _bowl_data       = bowl_data
    _player_list_fn  = player_list_fn
    _batting_stats_fn = batting_stats_fn
    _bowling_stats_fn = bowling_stats_fn
    _get_country_fn  = get_country_fn
    _clean_num_fn    = clean_num_fn

def _rule_based(message: str) -> str:
    msg = message.lower().strip()
    cn  = _clean_num_fn or (lambda x, d=0: d)

    def num(v):
        try: return f"{int(v):,}"
        except: return str(v)

    # ── Greeting ──────────────────────────────────────────────────────────────
    if any(w in msg for w in ["hi","hello","hey","yo","namaste","howdy"]):
        return (
            "👋 **Hello!** I'm CricBot — your cricket analytics assistant.\n\n"
            "Ask me about:\n"
            "• Player stats: *'V Kohli ODI stats'*\n"
            "• Top performers: *'Top Test bowlers'*\n"
            "• Country teams: *'Best India batters'*\n"
            "• Best averages: *'Top batting averages'*\n"
            "• All-rounders: *'Best ODI all-rounders'*"
        )

    # ── Player name match ─────────────────────────────────────────────────────
    if _player_list_fn:
        players = _player_list_fn()
        matched = sorted([p for p in players if p.lower() in msg], key=len, reverse=True)
        if matched:
            pname = matched[0]
            country = _get_country_fn(pname) if _get_country_fn else "Unknown"
            fmt = "Test" if "test" in msg else ("T20I" if "t20" in msg else "ODI")
            bat  = _batting_stats_fn(pname, _bat_data[fmt])  if _batting_stats_fn else {}
            bowl = _bowling_stats_fn(pname, _bowl_data[fmt]) if _bowling_stats_fn else {}
            if not bat:
                for f2 in ["ODI","Test","T20I"]:
                    bat = _batting_stats_fn(pname, _bat_data[f2])
                    if bat: fmt=f2; break
            lines = [f"🏏 **{pname}** ({country})"]
            if bat:
                lines.append(
                    f"**{fmt} Batting:** {num(bat.get('runs',0))} runs "
                    f"| Avg {bat.get('avg',0)} | SR {bat.get('sr',0)} "
                    f"| {bat.get('100s',0)}×100 {bat.get('50s',0)}×50"
                )
            if bowl and bowl.get("wickets",0):
                lines.append(
                    f"**{fmt} Bowling:** {num(bowl.get('wickets',0))} wkts "
                    f"| Econ {bowl.get('economy',0)} | BBI {bowl.get('bbi','-')}"
                )
            if not bat and not (bowl and bowl.get("wickets",0)):
                lines.append(f"No {fmt} stats found. Try 'Test' or 'ODI' format.")
            return "\n".join(lines)

    # ── Batting averages ──────────────────────────────────────────────────────
    if ("average" in msg or " avg" in msg) and "top" not in msg:
        fmt = "Test" if "test" in msg else ("T20I" if "t20" in msg else "ODI")
        df  = _bat_data.get(fmt)
        if df is not None and not df.empty and "Ave" in df.columns:
            sub = df[df["Runs"].apply(cn) > 500].nlargest(6,"Ave")
            lines = [f"• **{r['Name']}** ({r.get('Country','')}) — avg {round(cn(r['Ave']),2)}"
                     for _,r in sub.iterrows()]
            return f"📊 **Best {fmt} Batting Averages (500+ runs):**\n" + "\n".join(lines)

    # ── Top batters ───────────────────────────────────────────────────────────
    if ("top" in msg or "best" in msg or "most" in msg) and \
       ("run" in msg or "batter" in msg or "batting" in msg or "scorer" in msg):
        fmt = "Test" if "test" in msg else ("T20I" if "t20" in msg else "ODI")
        df  = _bat_data.get(fmt)
        if df is not None and not df.empty and "Runs" in df.columns:
            top = df.nlargest(8,"Runs")
            lines = [f"• **{r['Name']}** ({r.get('Country','')}) — {int(cn(r['Runs']))} runs"
                     for _,r in top.iterrows()]
            return f"🏆 **Top {fmt} Run Scorers:**\n" + "\n".join(lines)

    # ── Top bowlers ───────────────────────────────────────────────────────────
    if ("top" in msg or "best" in msg) and \
       ("wicket" in msg or "bowl" in msg or "bowling" in msg):
        fmt = "Test" if "test" in msg else ("T20I" if "t20" in msg else "ODI")
        df  = _bowl_data.get(fmt)
        if df is not None and not df.empty and "Wkts" in df.columns:
            top = df[df["Wkts"].apply(cn)>0].nlargest(8,"Wkts")
            lines = [f"• **{r['Name']}** ({r.get('Country','')}) — {int(cn(r['Wkts']))} wkts"
                     for _,r in top.iterrows()]
            return f"🎯 **Top {fmt} Wicket Takers:**\n" + "\n".join(lines)

    # ── Country filter ────────────────────────────────────────────────────────
    COUNTRIES = {"india":"India","australia":"Australia","england":"England",
                 "pakistan":"Pakistan","south africa":"South Africa",
                 "new zealand":"New Zealand","sri lanka":"Sri Lanka",
                 "west indies":"West Indies","bangladesh":"Bangladesh",
                 "afghanistan":"Afghanistan","zimbabwe":"Zimbabwe"}
    country = next((v for k,v in COUNTRIES.items() if k in msg), None)
    if country:
        fmt = "Test" if "test" in msg else ("T20I" if "t20" in msg else "ODI")
        df  = _bat_data.get(fmt)
        if df is not None and not df.empty:
            sub = df[df["Country"].str.lower()==country.lower()]
            if "Runs" in sub.columns:
                top = sub.nlargest(6,"Runs")
                lines = [f"• **{r['Name']}** — {int(cn(r['Runs']))} runs" for _,r in top.iterrows()]
                return f"🌍 **Top {country} batters ({fmt}):**\n" + "\n".join(lines)

    # ── All-rounders ──────────────────────────────────────────────────────────
    if "all-rounder" in msg or "allrounder" in msg or "all rounder" in msg:
        fmt = "Test" if "test" in msg else ("T20I" if "t20" in msg else "ODI")
        bat_df  = _bat_data.get(fmt)
        bowl_df = _bowl_data.get(fmt)
        if bat_df is not None and bowl_df is not None and \
           "Name" in bat_df.columns and "Name" in bowl_df.columns:
            bat_set  = set(bat_df[bat_df["Runs"].apply(cn)>=500]["Name"])
            bowl_set = set(bowl_df[bowl_df["Wkts"].apply(cn)>=30]["Name"])
            both = sorted(bat_set & bowl_set)[:8]
            if both:
                lines = []
                for n in both:
                    b = _batting_stats_fn(n, bat_df)  if _batting_stats_fn else {}
                    w = _bowling_stats_fn(n, bowl_df) if _bowling_stats_fn else {}
                    lines.append(f"• **{n}** — {num(b.get('runs',0))} runs, "
                                 f"{w.get('wickets',0)} wkts ({fmt})")
                return f"⚡ **{fmt} All-Rounders (500+ runs & 30+ wkts):**\n" + "\n".join(lines)

    # ── Economy / best bowlers by economy ────────────────────────────────────
    if "economy" in msg or "econ" in msg:
        fmt = "Test" if "test" in msg else ("T20I" if "t20" in msg else "ODI")
        df  = _bowl_data.get(fmt)
        if df is not None and not df.empty and "Econ" in df.columns:
            sub = df[(df["Wkts"].apply(cn)>=20) & (df["Econ"].apply(cn)>0)]
            top = sub.nlargest(6,"Wkts").sort_values("Econ")[:6]
            lines = [f"• **{r['Name']}** — Econ {round(cn(r['Econ']),2)}, {int(cn(r['Wkts']))} wkts"
                     for _,r in top.iterrows()]
            return f"💰 **Best {fmt} Economy Rates (20+ wkts):**\n" + "\n".join(lines)

    # ── Navigation hints ──────────────────────────────────────────────────────
    if "live" in msg or "score" in msg or "match" in msg:
        return "📺 Head to the **Dashboard** to see live scores.\nMatches refresh every 60 seconds automatically!"
    if "compare" in msg or " vs " in msg or "versus" in msg:
        return "⚖️ Use the **Compare** page to do head-to-head battles.\nSelect two players and a format to see radar & bar chart comparisons."
    if "leaderboard" in msg or "ranking" in msg or "rank" in msg:
        return "🏆 Visit the **Leaderboard** page to browse the ranked stats.\nFilter by format (Test / ODI / T20I) and batting or bowling."
    if "help" in msg or "what can" in msg:
        return (
            "🏏 **I can help with:**\n"
            "• Player stats — *'SR Tendulkar ODI stats'*\n"
            "• Top scorers — *'Top Test run scorers'*\n"
            "• Top bowlers — *'Best T20I wicket takers'*\n"
            "• Team queries — *'Best Australia batters'*\n"
            "• Averages — *'Best ODI batting averages'*\n"
            "• All-rounders — *'Top ODI all-rounders'*\n"
            "• App navigation — *'How do I compare players?'*"
        )

    # ── Fallback ──────────────────────────────────────────────────────────────
    return (
        "🤔 I didn't quite catch that.\n\n"
        "Try asking:\n"
        "• *'V Kohli ODI stats'*\n"
        "• *'Top Test bowlers'*\n"
        "• *'Best India batters'*\n"
        "• *'All-rounders'*\n"
        "• *'Help'* for a full list"
    )

# ─── Main entry point ─────────────────────────────────────────────────────────
def get_reply(message: str, history: list = None) -> dict:
    """
    Returns {"reply": str, "backend": str}.
    Tries AI backends first; falls back to rule-based.
    """
    history = history or []
    backend = config.ai_backend_active()

    if backend == "openai":
        try:
            return {"reply": _openai_chat(message, history), "backend": "openai"}
        except Exception:
            log.info("OpenAI failed, falling back to rule-based")

    if backend == "anthropic":
        try:
            return {"reply": _anthropic_chat(message, history), "backend": "anthropic"}
        except Exception:
            log.info("Anthropic failed, falling back to rule-based")

    return {"reply": _rule_based(message), "backend": "local"}

def backend_status() -> dict:
    """Return info about which chatbot backend is active."""
    active = config.ai_backend_active()
    labels = {
        "openai":    f"OpenAI {config.OPENAI_MODEL}",
        "anthropic": f"Anthropic {config.ANTHROPIC_MODEL}",
        "local":     "Built-in CricBot",
    }
    return {
        "active": active,
        "label":  labels.get(active, active),
        "ai_powered": active in ("openai","anthropic"),
    }
