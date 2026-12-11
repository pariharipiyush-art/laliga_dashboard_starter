
import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path

st.set_page_config(page_title="La Liga 2024-25 Dashboard", page_icon="⚽", layout="wide")
CSV_PATH = Path("data/raw/season-2425.csv")

@st.cache_data
def load_data(uploaded=None):
    df = pd.read_csv(uploaded if uploaded is not None else CSV_PATH)
    df.columns = df.columns.str.strip()
    required = ["Date","HomeTeam","AwayTeam","FTHG","FTAG","FTR","HTHG","HTAG","HTR"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    numeric = ["FTHG","FTAG","HTHG","HTAG","HS","AS","HST","AST","HF","AF","HC","AC","HY","AY","HR","AR"]
    for c in numeric:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["Date","HomeTeam","AwayTeam","FTHG","FTAG","HTHG","HTAG"]).copy()
    for c in ["FTHG","FTAG","HTHG","HTAG"]:
        df[c] = df[c].astype(int)
    df["Total Goals"] = df["FTHG"] + df["FTAG"]
    df["HT Total Goals"] = df["HTHG"] + df["HTAG"]
    df["2H Total Goals"] = df["Total Goals"] - df["HT Total Goals"]
    df["FT Result"] = df["FTR"].map({"H":"Home Win","D":"Draw","A":"Away Win"})
    df["HT Result"] = df["HTR"].map({"H":"Home Win","D":"Draw","A":"Away Win"})
    return df.sort_values("Date")

def make_team_stats(m):
    home = pd.DataFrame({
        "Team":m.HomeTeam, "Played":1, "GF":m.FTHG, "GA":m.FTAG,
        "HT GF":m.HTHG, "HT GA":m.HTAG,
        "Shots":m["HS"] if "HS" in m else 0,
        "Shots on Target":m["HST"] if "HST" in m else 0,
        "Corners":m["HC"] if "HC" in m else 0,
        "Fouls":m["HF"] if "HF" in m else 0,
        "Yellow Cards":m["HY"] if "HY" in m else 0,
        "Red Cards":m["HR"] if "HR" in m else 0,
        "W":(m.FTR=="H").astype(int), "D":(m.FTR=="D").astype(int),
        "L":(m.FTR=="A").astype(int),
        "Points":m.FTR.map({"H":3,"D":1,"A":0}).fillna(0)
    })
    away = pd.DataFrame({
        "Team":m.AwayTeam, "Played":1, "GF":m.FTAG, "GA":m.FTHG,
        "HT GF":m.HTAG, "HT GA":m.HTHG,
        "Shots":m["AS"] if "AS" in m else 0,
        "Shots on Target":m["AST"] if "AST" in m else 0,
        "Corners":m["AC"] if "AC" in m else 0,
        "Fouls":m["AF"] if "AF" in m else 0,
        "Yellow Cards":m["AY"] if "AY" in m else 0,
        "Red Cards":m["AR"] if "AR" in m else 0,
        "W":(m.FTR=="A").astype(int), "D":(m.FTR=="D").astype(int),
        "L":(m.FTR=="H").astype(int),
        "Points":m.FTR.map({"H":0,"D":1,"A":3}).fillna(0)
    })
    t = pd.concat([home,away],ignore_index=True).groupby("Team",as_index=False).sum(numeric_only=True)
    t["GD"] = t.GF-t.GA
    t["Win %"] = (100*t.W/t.Played).round(1)
    t["PPM"] = (t.Points/t.Played).round(2)
    t["Shot Accuracy %"] = (100*t["Shots on Target"]/t.Shots.replace(0,pd.NA)).fillna(0).round(1)
    return t.sort_values(["Points","GD","GF"],ascending=False).reset_index(drop=True)

st.title("⚽ La Liga 2024–25 Analytics Dashboard")
st.caption("Full-time and half-time goals • Team performance • Shooting • Discipline • Match explorer")

uploaded = st.sidebar.file_uploader("Upload CSV (optional)", type=["csv"])
try:
    df = load_data(uploaded)
except Exception as e:
    st.error(f"Could not load the data: {e}")
    st.info("Place season-2425.csv in data/raw/ or upload it using the sidebar.")
    st.stop()

# Filters
st.sidebar.header("Filters")
team_names = sorted(set(df.HomeTeam.dropna()) | set(df.AwayTeam.dropna()))
team_filter = st.sidebar.selectbox("Team", ["All Teams"] + team_names)
d1, d2 = df.Date.min().date(), df.Date.max().date()
date_filter = st.sidebar.date_input("Date range", value=(d1,d2))
m = df.copy()
if team_filter != "All Teams":
    m = m[(m.HomeTeam==team_filter)|(m.AwayTeam==team_filter)]
if isinstance(date_filter,(tuple,list)) and len(date_filter)==2:
    m = m[(m.Date.dt.date>=date_filter[0])&(m.Date.dt.date<=date_filter[1])]

# Top-level KPIs
n = len(m)
goals = int(m["Total Goals"].sum())
htgoals = int(m["HT Total Goals"].sum())
second = int(m["2H Total Goals"].sum())
avg = round(goals/n,2) if n else 0
a,b,c,d,e = st.columns(5)
a.metric("Matches",f"{n:,}")
b.metric("Full-time goals",f"{goals:,}")
c.metric("Half-time goals",f"{htgoals:,}")
d.metric("Second-half goals",f"{second:,}")
e.metric("Goals per match",avg)

overview, teams, halftime, matchstats, explorer, comparison = st.tabs([
    "Overview",
    "Team Analysis",
    "Half-time vs Full-time",
    "Match Statistics",
    "Match Explorer",
    "Team Comparison"
])

with overview:
    left,right = st.columns(2)
    result_counts = m["FT Result"].value_counts().rename_axis("Result").reset_index(name="Matches")
    left.plotly_chart(px.pie(result_counts,names="Result",values="Matches",hole=.35,title="Full-time match results"),use_container_width=True)
    right.plotly_chart(px.histogram(m,x="Total Goals",title="Goals scored per match"),use_container_width=True)
    st.subheader("League table")
    t = make_team_stats(m)
    table = t.copy()
    table.insert(0,"Position",range(1,len(table)+1))
    st.dataframe(table[["Position","Team","Played","W","D","L","GF","GA","GD","Points","PPM"]],use_container_width=True,hide_index=True)
    st.caption("Calculated using points, overall goal difference and goals scored. Official La Liga tie-breaks can use head-to-head results, which are not implemented here.")

with teams:
    t = make_team_stats(m)
    st.subheader("Full-time goals scored and conceded by team")
    g = t.melt(id_vars="Team",value_vars=["GF","GA"],var_name="Metric",value_name="Goals")
    fig=px.bar(g,x="Team",y="Goals",color="Metric",barmode="group",title="GF = Goals For; GA = Goals Against")
    fig.update_layout(xaxis_tickangle=-40)
    st.plotly_chart(fig,use_container_width=True)
    st.subheader("Half-time goals scored and conceded by team")
    h = t.melt(id_vars="Team",value_vars=["HT GF","HT GA"],var_name="Metric",value_name="Goals")
    fig=px.bar(h,x="Team",y="Goals",color="Metric",barmode="group")
    fig.update_layout(xaxis_tickangle=-40)
    st.plotly_chart(fig,use_container_width=True)
    st.subheader("All team metrics")
    st.dataframe(t,use_container_width=True,hide_index=True)

with halftime:
    st.subheader("When are goals scored?")
    x,y=st.columns(2)
    x.metric("First-half goals",int(m["HT Total Goals"].sum()))
    y.metric("Second-half goals",int(m["2H Total Goals"].sum()))
    dist=pd.DataFrame({"Half":["First half","Second half"],"Goals":[m["HT Total Goals"].sum(),m["2H Total Goals"].sum()]})
    st.plotly_chart(px.bar(dist,x="Half",y="Goals",title="First-half vs second-half goals"),use_container_width=True)
    st.subheader("Half-time result compared with full-time result")
    transition=pd.crosstab(m["HT Result"],m["FT Result"])
    st.dataframe(transition,use_container_width=True)
    st.subheader("Match scores at half-time and full-time")
    scores=m[["Date","HomeTeam","HTHG","HTAG","HTR","FTHG","FTAG","FTR","AwayTeam"]].copy()
    scores["Half-time Score"]=scores.HTHG.astype(int).astype(str)+" - "+scores.HTAG.astype(int).astype(str)
    scores["Full-time Score"]=scores.FTHG.astype(int).astype(str)+" - "+scores.FTAG.astype(int).astype(str)
    st.dataframe(scores[["Date","HomeTeam","Half-time Score","HTR","Full-time Score","FTR","AwayTeam"]],use_container_width=True,hide_index=True)

with matchstats:
    st.subheader("Home vs away match statistics")
    metrics = [
        ("Shots","HS","AS"),("Shots on target","HST","AST"),
        ("Corners","HC","AC"),("Fouls","HF","AF"),
        ("Yellow cards","HY","AY"),("Red cards","HR","AR")
    ]
    rows=[]
    for label,home_col,away_col in metrics:
        if home_col in m.columns and away_col in m.columns:
            rows += [{"Metric":label,"Side":"Home","Total":m[home_col].sum()},
                     {"Metric":label,"Side":"Away","Total":m[away_col].sum()}]
    if rows:
        stat_df=pd.DataFrame(rows)
        st.plotly_chart(px.bar(stat_df,x="Metric",y="Total",color="Side",barmode="group",title="Home vs away totals"),use_container_width=True)
        st.dataframe(stat_df.pivot(index="Metric",columns="Side",values="Total").reset_index(),use_container_width=True,hide_index=True)
    st.subheader("Team shooting and discipline totals")
    st.dataframe(make_team_stats(m)[["Team","Shots","Shots on Target","Shot Accuracy %","Corners","Fouls","Yellow Cards","Red Cards"]],use_container_width=True,hide_index=True)

with explorer:
    st.subheader("Search and inspect matches")
    search=st.text_input("Search club name")
    view=m.copy()
    if search:
        view=view[view.HomeTeam.str.contains(search,case=False,na=False)|view.AwayTeam.str.contains(search,case=False,na=False)]
    view["Half-time Score"]=view.HTHG.astype(str)+" - "+view.HTAG.astype(str)
    view["Full-time Score"]=view.FTHG.astype(str)+" - "+view.FTAG.astype(str)
    show=["Date","HomeTeam","Half-time Score","HTR","Full-time Score","FTR","AwayTeam"]+[c for c in ["HS","AS","HST","AST","HC","AC","HF","AF","HY","AY","HR","AR"] if c in view.columns]
    st.write(f"{len(view)} matches")
    st.dataframe(view[show].sort_values("Date",ascending=False),use_container_width=True,hide_index=True)
    st.download_button("Download filtered matches",view.to_csv(index=False).encode("utf-8"),"filtered_laliga_matches.csv","text/csv")

st.sidebar.divider()
st.sidebar.caption(f"{len(df)} valid matches loaded.")
if "Referee" in df.columns and df["Referee"].isna().all():
    st.sidebar.warning("Referee is blank in every row of this sample.")
# TEAM COMPARISON
with comparison:

    st.header("⚽ Compare Two La Liga Teams")
    st.write("Select two teams to compare their performance.")

    # Calculate statistics for all teams
    comparison_stats = make_team_stats(df)

    team_list = sorted(comparison_stats["Team"].unique())

    col1, col2 = st.columns(2)

    with col1:
        team_a = st.selectbox(
            "Select First Team",
            team_list,
            index=0
        )

    with col2:
        team_b = st.selectbox(
            "Select Second Team",
            team_list,
            index=1
        )

    if team_a == team_b:
        st.warning("Please select two different teams.")

    else:
        stats_a = comparison_stats[
            comparison_stats["Team"] == team_a
        ].iloc[0]

        stats_b = comparison_stats[
            comparison_stats["Team"] == team_b
        ].iloc[0]

        st.divider()

        st.subheader("Performance Comparison")

        metric = st.selectbox(
            "Choose a statistic to compare",
            [
                "Points",
                "GF",
                "GA",
                "GD",
                "W",
                "D",
                "L",
                "Win %",
                "Shots",
                "Shots on Target",
                "Shot Accuracy %"
            ]
        )

        chart_data = pd.DataFrame({
            "Team": [team_a, team_b],
            "Value": [
                stats_a[metric],
                stats_b[metric]
            ]
        })

        fig = px.bar(
            chart_data,
            x="Team",
            y="Value",
            color="Team",
            text="Value",
            title=f"{metric} Comparison"
        )

        st.plotly_chart(fig, use_container_width=True)

        st.subheader("Detailed Statistical Comparison")

        comparison_table = pd.DataFrame({
            "Statistic": [
                "Matches Played",
                "Wins",
                "Draws",
                "Losses",
                "Goals Scored",
                "Goals Conceded",
                "Goal Difference",
                "Points",
                "Win Percentage",
                "Shots",
                "Shots on Target",
                "Shot Accuracy %"
            ],
            team_a: [
                stats_a["Played"],
                stats_a["W"],
                stats_a["D"],
                stats_a["L"],
                stats_a["GF"],
                stats_a["GA"],
                stats_a["GD"],
                stats_a["Points"],
                stats_a["Win %"],
                stats_a["Shots"],
                stats_a["Shots on Target"],
                stats_a["Shot Accuracy %"]
            ],
            team_b: [
                stats_b["Played"],
                stats_b["W"],
                stats_b["D"],
                stats_b["L"],
                stats_b["GF"],
                stats_b["GA"],
                stats_b["GD"],
                stats_b["Points"],
                stats_b["Win %"],
                stats_b["Shots"],
                stats_b["Shots on Target"],
                stats_b["Shot Accuracy %"]
            ]
        })

        st.dataframe(
            comparison_table,
            use_container_width=True,
            hide_index=True
        )