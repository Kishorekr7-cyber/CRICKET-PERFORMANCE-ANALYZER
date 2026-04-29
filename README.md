# CricAnalytica 🏏
### Premium Cricket Performance Analyzer

A production-grade, full-stack cricket analytics web application built with Flask, Chart.js, and a dark glassmorphism UI. Features live Cricbuzz scores, player comparisons, ranked leaderboards, an AI chatbot, and deep performance stats across Test, ODI, and T20I formats.

---

## ✨ Features

| Feature | Details |
|---|---|
| 📡 **Live Scores** | Real-time match data via Cricbuzz Live API, auto-refreshes every 60s |
| 📊 **Deep Stats** | Batting, bowling & fielding across all three formats |
| ⚖️ **Player Comparison** | Radar + bar charts, server-computed winners, side-by-side tables |
| 🏆 **Leaderboard** | Sortable ranked tables with country/format filters |
| 🤖 **CricBot** | Rule-based chatbot that answers player stat and match queries |
| 🔍 **Smart Search** | Debounced navbar search with keyboard navigation |
| 🎨 **Premium UI** | Dark navy + electric blue glassmorphism, Chart.js visualisations |
| 📱 **Responsive** | Works on mobile, tablet, and desktop |

---

## 📁 Project Structure

```
cricket-app/
├── app.py                         # Flask backend — all routes, API, data logic
├── setup.py                       # One-time sample data generator
├── requirements.txt
├── README.md
│
├── data/                          # ← Paste your real CSV files here
│   ├── test.csv                   # Test batting data
│   ├── ODI_data.csv               # ODI batting data
│   ├── t20.csv                    # T20I batting data
│   ├── Bowling_test.csv
│   ├── Bowling_ODI.csv
│   ├── Bowling_t20.csv
│   ├── Fielding_test.csv
│   ├── Fielding_ODI.csv
│   ├── Fielding_t20.csv
│   └── players_data_with_all_info.csv
│
├── templates/
│   ├── index.html                 # Landing page (animated hero)
│   ├── dashboard.html             # Main dashboard with live scores
│   ├── player.html                # Player profile with radar chart
│   ├── compare.html               # Head-to-head comparison
│   ├── leaderboard.html           # Ranked stat tables
│   └── error.html                 # 404 / 500 error page
│
└── static/
    ├── css/
    │   └── style.css              # Full design system (dark blue glassmorphism)
    └── js/
        └── app.js                 # Shared JS: search, chatbot, counters, reveal
```

---

## 🚀 Quick Start

### 1. Install dependencies
```bash
cd cricket-app
pip install -r requirements.txt
```

### 2a. Use your own CSV data
Copy your CSV files into the `data/` folder. The app auto-detects common column names
(`Player`, `Runs`, `Mat`, `Ave`, `SR`, `Wkts`, `Econ`, `BBI`, `Country`, `Team`, etc.).

```bash
cp /path/to/your/*.csv data/
```

### 2b. Or generate sample data instantly
```bash
python setup.py
```
This generates demo data for all formats with 30 well-known players so you can explore
the app immediately. Replace with real CSVs when ready.

### 3. Run the app
```bash
python app.py
# → http://localhost:5000
```

For production:
```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:8000 app:app
```

---

## 📋 CSV Column Reference

The app uses **flexible column detection** — it looks for multiple possible names per field.
Here are the columns it recognises:

### Batting CSVs (`test.csv`, `ODI_data.csv`, `t20.csv`)
| Field | Accepted column names |
|---|---|
| Player name | `Player`, `player`, `Name`, `name` |
| Country | `Country`, `country`, `Team`, `team`, `Nation` |
| Matches | `Mat`, `Matches`, `matches` |
| Innings | `Inns`, `Innings`, `innings` |
| Runs | `Runs`, `runs` |
| Highest score | `HS`, `High`, `hs` |
| Average | `Ave`, `Avg`, `avg` |
| Strike rate | `SR`, `StrikeRate`, `sr` |
| Centuries | `100`, `100s` |
| Half-centuries | `50`, `50s` |
| Fours | `4s` |
| Sixes | `6s` |

### Bowling CSVs (`Bowling_*.csv`)
| Field | Accepted column names |
|---|---|
| Wickets | `Wkts`, `Wickets`, `wkts` |
| Economy | `Econ`, `Economy`, `econ` |
| Best bowling innings | `BBI`, `bbi` |
| Five-wicket hauls | `5`, `5w`, `5W` |

### Players master (`players_data_with_all_info.csv`) — optional
Any extra metadata (role, DOB, etc.). The app reads what it can.

---

## 🌐 API Endpoints

All endpoints return JSON and can be called from any frontend.

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/players?q=kohli` | Search player names (max 50) |
| `GET` | `/api/player/<name>` | Full stats for one player |
| `GET` | `/api/live?type=international` | Live, recent & upcoming matches |
| `GET` | `/api/score/<match_id>` | Ball-by-ball score for a match |
| `GET` | `/api/filter?country=India&fmt=ODI` | Filter players by country + format |
| `POST` | `/api/chatbot` | CricBot — `{"message": "Tell me about Kohli"}` |

**Live match types:** `international` (default), `league`, `domestic`, `women`

---

## 🤖 CricBot Query Examples

| You say | CricBot responds |
|---|---|
| `"Tell me about Sachin Tendulkar"` | Career batting + bowling summary |
| `"Top run scorers"` | Top 3 per format |
| `"Top wicket takers"` | Top bowlers across formats |
| `"Live matches"` | Points to the live section |
| `"Compare players"` | Links to the Compare page |
| `"Hi"` / `"Hello"` | Greeting |

**Keyboard shortcut:** `Cmd/Ctrl + K` toggles the chatbot anywhere in the app.

---

## 🎨 Design System

The UI is built on a custom CSS design system in `static/css/style.css`.

**Colour palette:**
```
--bg:     #03080f   (deep space background)
--navy:   #070e1a   (sidebar, navbar)
--blue1:  #0a3cff   (primary accent)
--blue2:  #0066ff   (buttons, highlights)
--cyan:   #00cfff   (secondary accent, numbers)
--glass:  rgba(10,20,50,.55)  (card backgrounds)
--text:   #e8f0ff   (body text)
--muted:  #7a90b8   (secondary text)
```

**Fonts:**
- Display: `Bebas Neue` (headings, logo, large numbers)
- Body: `Outfit` (all UI text)
- Mono: `JetBrains Mono` (stats, scores, numbers)

---

## 🔧 Customisation

### Change live data refresh rate
In `dashboard.html`, find:
```js
refreshTimer = setInterval(() => loadMatches(type), 60000);
//                                                   ↑ ms (60000 = 60s)
```

### Add new stat columns
In `app.py`, `col()` finds the first matching column. To support a new name, add it:
```python
def col(df, *names):
    for n in names:
        if n in df.columns:
            return n
    return None
```
Example: `col(df, "Wkts", "Wickets", "wkts", "MyNewColumnName")`

### Add a new page
1. Create `templates/mypage.html` — extend the navbar/layout pattern
2. Add a route in `app.py`:
   ```python
   @app.route("/mypage")
   def mypage():
       return render_template("mypage.html")
   ```
3. Link it in the navbar across templates.

---

## 🐛 Troubleshooting

| Problem | Fix |
|---|---|
| `No module named flask` | Run `pip install -r requirements.txt` |
| CSV data not loading | Check filenames match `data/` directory, columns auto-detected |
| Player images broken | Images use DiceBear initials API — needs internet; check `onerror` fallback |
| Live scores not showing | Cricbuzz Live API may be rate-limited; data shows "No matches" gracefully |
| Compare page shows no data | Ensure player names exactly match CSV `Player` column values |

---

## 📦 Dependencies

```
flask>=3.0          # Web framework
pandas>=2.0         # CSV data processing
numpy>=1.24         # Numerical operations
requests>=2.31      # Live API calls
```

Frontend (CDN — no install needed):
- **Chart.js 4.4** — radar and bar charts
- **DiceBear API** — player avatar initials
- **Google Fonts** — Bebas Neue, Outfit, JetBrains Mono

---

## 📄 License

MIT — free to use, modify, and distribute.

---

*Built with Flask · Chart.js · Love for cricket 🏏*
