"""
setup.py — Generates realistic cricket data for CricAnalytica.
Run once: python setup.py
Then copy your own CSVs into data/ to override with real stats.
"""
import os, csv, random
random.seed(42)

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
os.makedirs(DATA_DIR, exist_ok=True)

# (Name, Country, Role, t_runs,t_avg, o_runs,o_avg,o_sr, t2_runs,t2_sr,
#  t_wkts,t_econ, o_wkts,o_econ, t2_wkts,t2_econ)
PLAYERS = [
    ("Sachin Tendulkar","India","Batsman",15921,53.78,18426,44.83,86.23,1494,120.05,46,3.07,154,5.45,28,6.61),
    ("Virat Kohli","India","Batsman",8848,49.15,13848,57.32,93.17,4188,137.96,0,0,4,5.82,0,0),
    ("Rohit Sharma","India","Batsman",4201,46.68,10709,48.96,89.25,4231,139.15,0,0,8,7.45,0,0),
    ("MS Dhoni","India","Wicket-keeper",4876,38.09,10773,50.57,87.56,1617,126.13,0,0,1,4.64,0,0),
    ("Sourav Ganguly","India","Batsman",7212,42.17,11363,41.02,73.70,1461,121.67,32,3.28,100,5.02,0,0),
    ("Rahul Dravid","India","Batsman",13288,52.31,10889,39.16,71.24,0,0,5,3.94,4,5.40,0,0),
    ("VVS Laxman","India","Batsman",8781,45.97,2338,30.76,72.45,0,0,0,0,0,0,0,0),
    ("Kapil Dev","India","All-rounder",5248,31.05,3783,23.79,95.07,0,0,434,2.78,253,4.30,0,0),
    ("Anil Kumble","India","Bowler",2506,17.65,938,14.41,54.78,0,0,619,2.65,337,4.30,0,0),
    ("Jasprit Bumrah","India","Bowler",55,9.16,82,4.53,39.51,76,6.11,145,4.64,89,6.22,52,7.88),
    ("Hardik Pandya","India","All-rounder",532,31.29,1756,30.66,120.90,966,147.50,17,3.96,71,5.43,44,8.83),
    ("Ravindra Jadeja","India","All-rounder",2879,37.40,2531,32.25,86.51,515,124.45,254,2.73,194,4.98,65,7.11),
    ("R Ashwin","India","Bowler",3121,27.56,707,24.38,69.85,0,0,516,2.83,155,4.94,24,6.97),
    ("Shubman Gill","India","Batsman",1768,47.78,2419,58.02,98.17,1153,159.19,0,0,0,0,0,0),
    ("KL Rahul","India","Batsman",2981,35.49,2723,46.93,85.51,1890,139.43,0,0,0,0,0,0),
    ("Yuzvendra Chahal","India","Bowler",0,0,166,14.11,72.17,0,0,0,0,121,5.15,96,7.65),
    ("Ricky Ponting","Australia","Batsman",13378,51.85,13704,42.03,80.39,2085,134.52,0,0,3,4.95,0,0),
    ("Steve Smith","Australia","Batsman",9359,59.86,4612,43.04,85.85,723,127.19,0,0,11,3.62,0,0),
    ("David Warner","Australia","Batsman",8786,44.59,6932,45.30,96.19,3277,142.83,0,0,0,0,0,0),
    ("Pat Cummins","Australia","Bowler",232,19.33,93,8.88,63.12,258,7.00,236,4.93,148,8.28,69,8.95),
    ("Shane Warne","Australia","Bowler",3154,17.32,1018,13.05,58.72,293,2.65,293,4.25,0,0,0,0),
    ("Glenn McGrath","Australia","Bowler",641,7.36,115,5.37,27.11,563,1.87,381,3.88,0,0,0,0),
    ("Adam Gilchrist","Australia","Wicket-keeper",5570,47.60,9619,35.89,96.95,1909,143.05,0,0,0,0,0,0),
    ("Matthew Hayden","Australia","Batsman",8625,50.73,6133,43.84,77.02,0,0,0,0,0,0,0,0),
    ("Mitchell Starc","Australia","Bowler",403,17.02,236,9.31,99.07,268,6.11,186,5.43,79,8.23,62,8.71),
    ("Josh Hazlewood","Australia","Bowler",186,16.90,114,7.22,63.72,229,5.78,102,4.07,75,7.36,58,7.12),
    ("Joe Root","England","Batsman",12972,50.67,6207,46.31,86.95,1601,129.09,0,0,31,3.19,0,0),
    ("Alastair Cook","England","Batsman",12472,45.35,5109,36.40,79.62,0,0,0,0,0,0,0,0),
    ("Kevin Pietersen","England","Batsman",8181,47.28,4440,40.73,86.71,1176,138.57,0,0,0,0,0,0),
    ("Andrew Flintoff","England","All-rounder",3845,31.77,3394,32.32,87.78,0,0,226,2.94,168,4.53,0,0),
    ("James Anderson","England","Bowler",1328,12.12,273,12.87,51.13,700,2.61,269,4.89,0,0,0,0),
    ("Stuart Broad","England","Bowler",3256,22.23,1205,12.92,76.80,567,2.71,178,4.87,0,0,0,0),
    ("Ben Stokes","England","All-rounder",5945,36.19,2924,35.02,95.19,1241,132.60,195,3.31,74,5.33,27,9.50),
    ("Jos Buttler","England","Wicket-keeper",2520,31.82,4108,40.27,88.93,3392,142.89,0,0,0,0,0,0),
    ("Babar Azam","Pakistan","Batsman",4030,47.41,5001,56.75,88.64,3793,129.59,0,0,0,0,0,0),
    ("Shaheen Afridi","Pakistan","Bowler",0,0,0,0,0,101,5.43,73,4.90,67,7.97,78,8.14),
    ("Wasim Akram","Pakistan","Bowler",2898,22.64,3717,16.52,88.07,414,2.54,502,3.89,0,0,0,0),
    ("Waqar Younis","Pakistan","Bowler",1010,10.20,973,9.65,76.44,373,2.77,416,4.68,0,0,0,0),
    ("Inzamam-ul-Haq","Pakistan","Batsman",8830,49.60,11739,39.52,74.24,0,0,0,0,0,0,0,0),
    ("Shahid Afridi","Pakistan","All-rounder",1716,36.51,8064,23.57,117.11,1405,150.47,48,3.55,395,4.62,98,6.79),
    ("AB de Villiers","South Africa","Batsman",8765,50.66,9577,53.50,101.19,1672,152.92,0,0,39,3.54,0,0),
    ("Graeme Smith","South Africa","Batsman",9265,48.25,6989,37.98,82.35,0,0,0,0,0,0,0,0),
    ("Jacques Kallis","South Africa","All-rounder",13289,55.37,11579,44.36,72.89,1186,104.70,292,2.54,273,3.94,0,0),
    ("Dale Steyn","South Africa","Bowler",1395,11.47,437,11.73,50.30,421,2.95,196,4.42,0,0,0,0),
    ("Kagiso Rabada","South Africa","Bowler",449,17.27,211,10.14,70.33,149,4.44,149,4.88,73,8.27,81,7.96),
    ("Hashim Amla","South Africa","Batsman",9282,46.64,8113,49.46,88.39,1277,137.66,0,0,0,0,0,0),
    ("Kane Williamson","New Zealand","Batsman",8959,55.55,6554,47.48,81.08,2018,118.23,0,0,19,3.62,0,0),
    ("Ross Taylor","New Zealand","Batsman",7683,44.76,8607,48.21,83.42,1909,126.19,0,0,0,0,0,0),
    ("Trent Boult","New Zealand","Bowler",311,18.29,217,9.56,99.09,317,5.38,169,4.97,65,8.63,71,8.45),
    ("Tim Southee","New Zealand","Bowler",1379,23.47,832,14.04,103.79,385,4.42,190,5.36,138,7.65,92,8.22),
    ("Brendon McCullum","New Zealand","Wicket-keeper",6453,38.64,6083,30.41,96.17,2140,136.22,0,0,0,0,0,0),
    ("Kumar Sangakkara","Sri Lanka","Wicket-keeper",12400,57.40,14234,41.98,77.79,1382,114.76,0,0,0,0,0,0),
    ("Mahela Jayawardena","Sri Lanka","Batsman",11814,49.84,12650,33.37,78.96,1493,124.58,0,0,0,0,0,0),
    ("Lasith Malinga","Sri Lanka","Bowler",238,11.80,303,11.56,84.84,101,5.33,338,5.04,107,7.35,121,8.02),
    ("Muttiah Muralitharan","Sri Lanka","Bowler",1261,11.67,674,13.66,55.94,800,2.29,523,3.93,0,0,0,0),
    ("Sanath Jayasuriya","Sri Lanka","All-rounder",6973,40.07,13430,32.36,91.75,1995,136.18,98,3.54,323,4.77,0,0),
    ("Angelo Mathews","Sri Lanka","All-rounder",7571,44.91,5000,40.00,77.13,1473,119.50,116,3.52,87,4.70,28,8.55),
    ("Brian Lara","West Indies","Batsman",11953,52.88,10405,40.48,79.42,0,0,0,0,0,0,0,0),
    ("Chris Gayle","West Indies","All-rounder",7214,42.18,10480,37.83,86.90,14562,147.07,15,2.65,167,4.73,18,7.57),
    ("Curtly Ambrose","West Indies","Bowler",1439,12.40,639,12.18,48.95,405,2.29,225,3.49,0,0,0,0),
    ("Viv Richards","West Indies","Batsman",8540,50.23,6721,47.00,90.20,0,0,32,3.24,118,4.02,0,0),
    ("Jason Holder","West Indies","All-rounder",2702,34.64,1872,27.91,72.86,689,117.66,150,3.85,127,4.47,43,7.80),
    ("Kieron Pollard","West Indies","All-rounder",0,0,2706,26.26,101.48,2829,147.02,0,0,57,5.43,51,8.54),
    ("Shakib Al Hasan","Bangladesh","All-rounder",4429,37.54,7152,37.35,82.86,2025,126.82,265,3.03,279,4.92,133,7.25),
    ("Tamim Iqbal","Bangladesh","Batsman",5105,38.66,7855,36.63,79.79,1758,127.61,0,0,0,0,0,0),
    ("Mushfiqur Rahim","Bangladesh","Wicket-keeper",5222,37.85,6889,36.79,75.55,1280,123.07,0,0,0,0,0,0),
    ("Rashid Khan","Afghanistan","Bowler",0,0,156,7.54,67.87,0,0,11,3.02,121,5.47,147,6.17),
    ("Mohammad Nabi","Afghanistan","All-rounder",0,0,1831,25.36,78.15,1412,138.66,0,0,130,4.51,89,6.94),
    ("Andy Flower","Zimbabwe","Wicket-keeper",4794,51.54,6786,35.34,70.58,0,0,0,0,0,0,0,0),
    ("Sunil Gavaskar","India","Batsman",10122,51.12,3092,35.13,64.54,0,0,0,0,1,3.46,0,0),
    ("Martin Guptill","New Zealand","Batsman",3531,32.31,7346,38.04,87.94,3531,136.33,0,0,0,0,0,0),
    ("Jonny Bairstow","England","Batsman",6227,34.86,4473,38.04,97.38,2953,134.10,0,0,0,0,0,0),
    ("Fakhar Zaman","Pakistan","Batsman",0,0,1982,37.96,93.21,2048,142.41,0,0,0,0,0,0),
    ("Justin Langer","Australia","Batsman",7696,45.27,2447,31.74,65.33,0,0,0,0,0,0,0,0),
]

BAT_H  = ["Player","Country","Mat","Inns","Runs","HS","Ave","SR","100","50","4s","6s"]
BOWL_H = ["Player","Country","Mat","Inns","Overs","Wkts","Econ","Ave","SR","BBI","5"]
FLD_H  = ["Player","Country","Mat","Catches","Stumpings","RunOuts"]
PLR_H  = ["Player","Country","Role","Birth_Year"]

def bowl_row(name, country, mat, wkts, econ, bowl_avg):
    if wkts == 0:
        return [name, country, max(1,mat), int(max(1,mat)*1.5), round(max(1,mat)*18.0,1), 0, 0.0, 0.0, 0.0, "-", 0]
    sr = round((bowl_avg/econ)*6, 1) if econ > 0 else 0
    bbi_w = min(random.randint(4,8), 9)
    bbi_r = random.randint(15,70)
    fivew = max(0, wkts//50 + random.randint(0,3))
    return [name, country, mat, int(mat*1.5), round(mat*20.5,1), wkts, econ, bowl_avg, sr, f"{bbi_w}/{bbi_r}", fivew]

def field_row(name, country, mat):
    mat = max(1, mat)
    return [name, country, mat, random.randint(0, mat*2), random.randint(0,15), random.randint(0, max(1,mat//3))]

def write(fname, headers, rows):
    path = os.path.join(DATA_DIR, fname)
    with open(path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(headers); w.writerows(rows)
    print(f"  ✓ {fname} ({len(rows)} rows)")

print("Generating realistic cricket data...\n")

bat_test, bat_odi, bat_t20 = [], [], []
bowl_test, bowl_odi, bowl_t20 = [], [], []
fld_test, fld_odi, fld_t20 = [], [], []
players = []

for (name,country,role,t_runs,t_avg,o_runs,o_avg,o_sr,t2_runs,t2_sr,
     t_wkts,t_econ,o_wkts,o_econ,t2_wkts,t2_econ) in PLAYERS:

    t_mat  = max(5, int(t_runs/max(t_avg*1.7,1)))  if t_runs  > 0 else random.randint(5,15)
    o_mat  = max(5, int(o_runs/max(o_avg*1.6,1)))  if o_runs  > 0 else random.randint(5,20)
    t2_mat = max(5, int(t2_runs/max(t2_sr*0.22,1))) if t2_runs > 0 else random.randint(5,25)
    t_mat  = max(t_mat,  max(3,t_wkts//20)  if t_wkts  > 0 else t_mat)
    o_mat  = max(o_mat,  max(3,o_wkts//15)  if o_wkts  > 0 else o_mat)
    t2_mat = max(t2_mat, max(3,t2_wkts//12) if t2_wkts > 0 else t2_mat)

    t_sr = max(30.0, round(t_avg*0.63+random.uniform(-3,3), 2)) if t_avg else 0
    t_100 = max(0,int(t_runs/900))  if t_runs>5000 else max(0,int(t_runs/1200))
    t_50  = max(0,int(t_runs/350))
    o_100 = max(0,int(o_runs/700))
    o_50  = max(0,int(o_runs/280))
    t2_50 = max(0,int(t2_runs/500))
    t_hs  = random.randint(80,340)
    o_hs  = random.randint(60,200)
    t2_hs = random.randint(40,120)

    if t_runs > 0:
        bat_test.append([name,country,t_mat,int(t_mat*1.8),t_runs,t_hs,t_avg,t_sr,t_100,t_50,
                          int(t_runs*0.06),int(t_runs*0.03)])
    if o_runs > 0:
        bat_odi.append([name,country,o_mat,int(o_mat*1.7),o_runs,o_hs,o_avg,o_sr,o_100,o_50,
                         int(o_runs*0.09),int(o_runs*0.05)])
    if t2_runs > 0:
        bat_t20.append([name,country,t2_mat,t2_mat,t2_runs,t2_hs,
                         round(t2_runs/max(t2_mat,1),2),t2_sr,0,t2_50,
                         int(t2_runs*0.12),int(t2_runs*0.08)])

    bowl_test.append(bowl_row(name,country,t_mat, t_wkts, t_econ, round(t_econ*8.5,2) if t_wkts else 0))
    bowl_odi.append( bowl_row(name,country,o_mat, o_wkts, o_econ, round(o_econ*7.2,2) if o_wkts else 0))
    bowl_t20.append( bowl_row(name,country,t2_mat,t2_wkts,t2_econ,round(t2_econ*5.8,2) if t2_wkts else 0))

    fld_test.append(field_row(name,country,t_mat))
    fld_odi.append( field_row(name,country,o_mat))
    fld_t20.append( field_row(name,country,t2_mat))
    players.append([name,country,role,random.randint(1970,2002)])

write("test.csv",          BAT_H,  bat_test)
write("ODI_data.csv",      BAT_H,  bat_odi)
write("t20.csv",           BAT_H,  bat_t20)
write("Bowling_test.csv",  BOWL_H, bowl_test)
write("Bowling_ODI.csv",   BOWL_H, bowl_odi)
write("Bowling_t20.csv",   BOWL_H, bowl_t20)
write("Fielding_test.csv", FLD_H,  fld_test)
write("Fielding_ODI.csv",  FLD_H,  fld_odi)
write("Fielding_t20.csv",  FLD_H,  fld_t20)
write("players_data_with_all_info.csv", PLR_H, players)

print(f"\n✅ Done! {len(PLAYERS)} players across all formats.")
print("   Run: python app.py → http://localhost:5000")
