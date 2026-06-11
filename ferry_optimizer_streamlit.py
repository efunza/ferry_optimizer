
import base64
import json
import math
from datetime import datetime
from io import BytesIO

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from matplotlib.backends.backend_pdf import PdfPages
from pulp import LpInteger, LpMinimize, LpProblem, LpVariable, PULP_CBC_CMD, lpSum, value

st.set_page_config(
    page_title="Likoni Ferry Optimizer Pro",
    page_icon="⛴️",
    layout="wide",
    initial_sidebar_state="expanded",
)

DEFAULT_DEMAND = [
    3000, 5000, 8000, 12000, 15000, 12000, 8000, 6000,
    5000, 4000, 4000, 4000, 5000, 6000, 7000, 8000,
    10000, 14000, 12000, 8000, 6000, 4000, 3000, 2000,
]

SCENARIOS = {
    "Normal": 1.00,
    "Low Demand": 0.80,
    "High Demand": 1.25,
    "Extreme Peak": 1.50,
}


def apply_futuristic_theme():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap');
        html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
        .stApp {
            background:
              radial-gradient(circle at 10% 15%, rgba(0, 180, 255, .20), transparent 28%),
              radial-gradient(circle at 85% 5%, rgba(139, 92, 246, .20), transparent 28%),
              linear-gradient(135deg, #020617 0%, #061526 42%, #020617 100%);
            color: #e5f7ff;
        }
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, rgba(3, 12, 29, .96), rgba(4, 18, 36, .93));
            border-right: 1px solid rgba(0, 210, 255, .25);
        }
        section[data-testid="stSidebar"] * { color: #eaf7ff !important; }
        div[data-testid="stToolbar"] { visibility: hidden; height: 0%; position: fixed; }
        .block-container { padding-top: 1.1rem; padding-bottom: 2rem; max-width: 1500px; }
        .hero {
            border: 1px solid rgba(0, 209, 255, .30);
            background: linear-gradient(135deg, rgba(0, 21, 44, .78), rgba(2, 6, 23, .68));
            box-shadow: 0 0 28px rgba(0, 209, 255, .10), inset 0 0 40px rgba(0, 115, 255, .08);
            border-radius: 22px;
            padding: 22px 26px;
            margin-bottom: 16px;
        }
        .hero h1 { margin: 0; font-size: 2.15rem; letter-spacing: .03em; color: #f8fdff; }
        .hero .accent { color: #00d4ff; letter-spacing: .18em; font-size: .78rem; font-weight: 800; }
        .status-pill {
            display: inline-flex; align-items: center; gap: 8px;
            padding: 8px 12px; border-radius: 999px;
            border: 1px solid rgba(34, 197, 94, .45);
            background: rgba(34, 197, 94, .08); color: #8dffbd; font-weight: 700;
        }
        .dot { width: 9px; height: 9px; background: #22c55e; border-radius: 50%; box-shadow: 0 0 18px #22c55e; display:inline-block; }
        .kpi {
            padding: 18px 18px; border-radius: 18px;
            background: linear-gradient(145deg, rgba(8, 23, 48, .95), rgba(4, 10, 26, .86));
            border: 1px solid rgba(0, 210, 255, .22);
            box-shadow: 0 0 25px rgba(0, 174, 255, .08);
            min-height: 122px;
        }
        .kpi.purple { border-color: rgba(168, 85, 247, .48); box-shadow: inset 0 0 22px rgba(168,85,247,.10); }
        .kpi.green { border-color: rgba(34, 197, 94, .48); box-shadow: inset 0 0 22px rgba(34,197,94,.10); }
        .kpi.orange { border-color: rgba(249, 115, 22, .56); box-shadow: inset 0 0 22px rgba(249,115,22,.12); }
        .kpi .label { color: #8bd7ff; font-weight: 800; font-size: .78rem; text-transform: uppercase; letter-spacing: .08em; }
        .kpi .value { color: #ffffff; font-size: 2rem; font-weight: 850; line-height: 1.1; margin-top: 8px; }
        .kpi .sub { color: #b7d8ee; font-size: .84rem; margin-top: 5px; }
        .panel {
            border: 1px solid rgba(0, 210, 255, .22);
            background: linear-gradient(145deg, rgba(2, 18, 39, .86), rgba(2, 6, 23, .84));
            border-radius: 18px; padding: 16px;
            box-shadow: 0 0 24px rgba(0, 209, 255, .08);
            margin-bottom: 16px;
        }
        .panel-title { color: #3ee7ff; font-size: .92rem; font-weight: 850; text-transform: uppercase; letter-spacing:.04em; margin-bottom: 10px; }
        .stDataFrame, div[data-testid="stDataEditor"] { border-radius: 16px; overflow: hidden; }
        div[data-testid="stMetric"] {
            background: rgba(0, 25, 51, .38); border: 1px solid rgba(0,210,255,.18);
            border-radius: 16px; padding: 12px;
        }
        .stButton>button, .stDownloadButton>button {
            width: 100%; border-radius: 14px; border: 1px solid rgba(0, 212, 255, .65);
            background: linear-gradient(90deg, rgba(0,119,255,.7), rgba(0,212,255,.20));
            color: white; font-weight: 800; box-shadow: 0 0 20px rgba(0, 183, 255, .18);
        }
        .stButton>button:hover, .stDownloadButton>button:hover { border-color: #7dd3fc; box-shadow: 0 0 30px rgba(0, 212, 255, .36); }
        .recommendation {
            padding: 12px 14px; border-radius: 14px; border: 1px solid rgba(34,197,94,.32);
            background: rgba(34,197,94,.08); color: #d9ffe8; margin-top: 8px;
        }
        .danger { border-color: rgba(248,113,113,.42); background: rgba(248,113,113,.09); color:#ffe2e2; }
        .ai-card { padding: 14px 16px; border-radius: 16px; border: 1px solid rgba(0,212,255,.28); background: rgba(0, 40, 80, .18); margin: 8px 0; }
        .ai-answer { padding: 16px; border-radius: 18px; border: 1px solid rgba(34,197,94,.32); background: linear-gradient(145deg, rgba(34,197,94,.10), rgba(0,212,255,.06)); color: #eafff4; }
        .ai-warning { padding: 12px; border-radius: 14px; border: 1px solid rgba(249,115,22,.45); background: rgba(249,115,22,.10); }
        </style>
        """,
        unsafe_allow_html=True,
    )


def fmt_money(x):
    return f"KES {x:,.0f}"


def safe_int(x, fallback=0):
    try:
        return max(0, int(float(x)))
    except Exception:
        return fallback


def demand_frame():
    return pd.DataFrame({"Hour": [f"{h:02d}:00" for h in range(24)], "Demand": DEFAULT_DEMAND})


def baseline_trips(max_ferries, max_trips_per_ferry):
    trips = []
    for h in range(24):
        if 5 <= h <= 8:
            ferries = min(max_ferries, 4)
        elif 16 <= h <= 20:
            ferries = min(max_ferries, 5)
        elif 9 <= h <= 15:
            ferries = min(max_ferries, 3)
        elif 21 <= h <= 23:
            ferries = min(max_ferries, 2)
        else:
            ferries = min(max_ferries, 1)
        trips.append(max(0, ferries * max_trips_per_ferry))
    return trips


def optimize_trips(demand, capacity, max_ferries, max_trips_per_ferry, cost_weight=0.025):
    hours = range(24)
    max_total_trips = max_ferries * max_trips_per_ferry
    model = LpProblem("Likoni_Ferry_Optimizer_Pro", LpMinimize)
    trips = LpVariable.dicts("Trips", hours, lowBound=0, upBound=max_total_trips, cat=LpInteger)
    queue = LpVariable.dicts("Queue", hours, lowBound=0)
    model += lpSum(queue[h] for h in hours) + cost_weight * lpSum(trips[h] for h in hours)
    for h in hours:
        previous = 0 if h == 0 else queue[h - 1]
        model += queue[h] >= previous + int(demand[h]) - trips[h] * capacity
        model += trips[h] <= max_total_trips
    model.solve(PULP_CBC_CMD(msg=0))
    if model.status != 1:
        return [min(max_total_trips, math.ceil(d / capacity)) for d in demand]
    return [int(round(value(trips[h]) or 0)) for h in hours]


def simulate(demand, trips, capacity, max_trips_per_ferry, cost_per_trip, fuel_per_trip, co2_per_liter):
    rows, q = [], 0
    for h, d in enumerate(demand):
        served = trips[h] * capacity
        q = max(0, q + d - served)
        deployed = math.ceil(trips[h] / max_trips_per_ferry) if max_trips_per_ferry else 0
        utilization = (d / served * 100) if served else 0
        wait = (q / max(1, served)) * 60 if served else 0
        rows.append({
            "Hour": f"{h:02d}:00 - {(h+1)%24:02d}:00",
            "Demand": d,
            "Ferries Deployed": deployed,
            "Trips / Departures": trips[h],
            "Served Capacity": served,
            "Unserved Queue": q,
            "Utilization %": round(min(utilization, 150), 1),
            "Est. Wait (min)": round(wait, 1),
            "Cost (KES)": trips[h] * cost_per_trip,
            "Fuel (L)": trips[h] * fuel_per_trip,
            "CO₂ (kg)": trips[h] * fuel_per_trip * co2_per_liter,
        })
    return pd.DataFrame(rows)


def summarize(df):
    return {
        "total_demand": int(df["Demand"].sum()),
        "peak_demand": int(df["Demand"].max()),
        "peak_hour": str(df.loc[df["Demand"].idxmax(), "Hour"]),
        "final_queue": int(df["Unserved Queue"].iloc[-1]),
        "max_queue": int(df["Unserved Queue"].max()),
        "avg_utilization": round(float(df["Utilization %"].mean()), 1),
        "max_wait": round(float(df["Est. Wait (min)"].max()), 1),
        "total_cost": float(df["Cost (KES)"].sum()),
        "total_fuel": float(df["Fuel (L)"].sum()),
        "total_co2": float(df["CO₂ (kg)"].sum()),
        "total_trips": int(df["Trips / Departures"].sum()),
    }


def make_pdf(result_df, comparison_df, summary, scenario_name):
    buffer = BytesIO()
    with PdfPages(buffer) as pdf:
        fig, ax = plt.subplots(figsize=(11.69, 8.27))
        ax.axis("off")
        report = f"""
LIKONI FERRY OPTIMIZER PRO - EXECUTIVE REPORT
Generated: {datetime.now().strftime('%d %B %Y, %I:%M %p')}
Scenario: {scenario_name}

KEY RESULTS
Peak Demand: {summary['peak_demand']:,}
Peak Hour: {summary['peak_hour']}
Final Queue: {summary['final_queue']:,}
Average Utilization: {summary['avg_utilization']}%
Maximum Estimated Wait: {summary['max_wait']} minutes
Total Trips: {summary['total_trips']:,}
Total Cost: KES {summary['total_cost']:,.0f}
Fuel Consumed: {summary['total_fuel']:,.0f} L
CO₂ Emissions: {summary['total_co2']:,.0f} kg

SYSTEM RECOMMENDATION
Deploy more ferries or increase trips during peak windows where utilization exceeds 85% or queue rises above zero.
Use the scenario comparison page to stress-test normal, low, high, and extreme peak demand conditions.
        """
        ax.text(0.05, 0.95, report, va="top", fontsize=12)
        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(11.69, 6))
        x = range(len(result_df))
        ax.plot(x, result_df["Demand"], marker="o", label="Demand")
        ax.plot(x, result_df["Served Capacity"], marker="o", label="Served Capacity")
        ax.plot(x, result_df["Unserved Queue"], marker="o", label="Queue")
        ax.set_xticks(list(x)[::2])
        ax.set_xticklabels([h[:5] for h in result_df["Hour"]][::2], rotation=45)
        ax.set_title("Demand, Capacity and Queue")
        ax.grid(True)
        ax.legend()
        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)
    buffer.seek(0)
    return buffer


def excel_bytes(result_df, comparison_df):
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        result_df.to_excel(writer, index=False, sheet_name="Optimization Results")
        comparison_df.to_excel(writer, index=False, sheet_name="Scenario Comparison")
    buffer.seek(0)
    return buffer


def project_json(settings, demand_df):
    payload = {"settings": settings, "demand": demand_df.to_dict(orient="records"), "saved_at": datetime.now().isoformat()}
    return json.dumps(payload, indent=2).encode("utf-8")


def ai_findings(result_df, summary, settings):
    peak = result_df.loc[result_df["Demand"].idxmax()]
    queue_hours = result_df[result_df["Unserved Queue"] > 0]
    high_util = result_df[result_df["Utilization %"] >= 85]
    low_util = result_df[result_df["Utilization %"] < 45]
    findings = []
    findings.append(f"Peak pressure occurs at {summary['peak_hour']} with demand of {summary['peak_demand']:,}.")
    if summary["final_queue"] > 0:
        findings.append(f"The model leaves a final queue of {summary['final_queue']:,}, meaning the selected capacity is not enough for the scenario.")
    else:
        findings.append("The selected configuration clears the projected demand by the end of the day.")
    if not high_util.empty:
        windows = ", ".join(high_util["Hour"].head(5).tolist())
        findings.append(f"High-utilization windows detected around {windows}; these are operational risk periods.")
    if not low_util.empty:
        windows = ", ".join(low_util["Hour"].head(4).tolist())
        findings.append(f"Potential off-peak savings exist around {windows}, where capacity may be underused.")
    if summary["max_wait"] > 30:
        findings.append(f"Maximum estimated wait reaches {summary['max_wait']} minutes, above a comfortable service threshold.")
    else:
        findings.append(f"Maximum estimated wait is {summary['max_wait']} minutes, which is acceptable for this model.")
    return findings


def ai_recommendations(result_df, summary, settings):
    recs = []
    stress = result_df[(result_df["Unserved Queue"] > 0) | (result_df["Utilization %"] >= 85)]
    if not stress.empty:
        peak_windows = ", ".join(stress["Hour"].head(6).tolist())
        recs.append(f"Deploy maximum ferry availability during {peak_windows} to prevent queue buildup.")
    if summary["final_queue"] > 0:
        recs.append("Increase active ferry limit, trips per ferry per hour, or capacity per ferry until final queue approaches zero.")
    else:
        recs.append("Maintain the current optimized schedule, then reduce excess off-peak trips only where utilization stays below 45%.")
    if summary["avg_utilization"] > 90:
        recs.append("Average utilization is very high; keep one standby ferry or contingency slot for breakdowns and emergency surges.")
    elif summary["avg_utilization"] < 55:
        recs.append("Average utilization is low; consider cost-saving reductions during off-peak periods.")
    recs.append("Use High Demand and Extreme Peak scenarios for planning public holidays, rains, school opening days, and road disruption events.")
    recs.append("Export the AI management report after every planning run for traceability and decision records.")
    return recs


def ai_anomalies(raw_demand_df):
    vals = [safe_int(x) for x in raw_demand_df["Demand"].tolist()]
    flags = []
    if len(vals) != 24:
        flags.append("Demand profile should ideally contain exactly 24 hourly rows.")
    if any(v == 0 for v in vals):
        flags.append("One or more hours have zero demand. Confirm this is intentional.")
    for i in range(1, len(vals)):
        if vals[i-1] > 0 and vals[i] / vals[i-1] >= 2.5:
            flags.append(f"Sharp demand spike detected between row {i} and row {i+1}.")
    if max(vals or [0]) > 4 * (sum(vals) / max(1, len(vals))):
        flags.append("One demand value is extremely higher than the daily average. Verify the input.")
    return flags or ["No major demand-data anomalies detected."]


def ai_answer(question, result_df, summary, comparison_df, settings, raw_demand_df):
    q = (question or "").lower()
    findings = ai_findings(result_df, summary, settings)
    recs = ai_recommendations(result_df, summary, settings)
    anomalies = ai_anomalies(raw_demand_df)
    if any(word in q for word in ["why", "queue", "wait"]):
        focus = "Queue and waiting time are mainly driven by demand exceeding served capacity during peak windows."
    elif any(word in q for word in ["cost", "fuel", "co2", "emission"]):
        focus = f"The current run uses {summary['total_trips']:,} trips, costing KES {summary['total_cost']:,.0f}, consuming {summary['total_fuel']:,.0f} L fuel and emitting {summary['total_co2']:,.0f} kg CO₂."
    elif any(word in q for word in ["recommend", "change", "improve", "reduce"]):
        focus = "The strongest improvement is to concentrate ferry deployment around stressed windows rather than increasing trips uniformly across the day."
    elif any(word in q for word in ["scenario", "risk", "holiday", "rain"]):
        worst = comparison_df.sort_values("Final Queue", ascending=False).iloc[0]
        focus = f"The highest-risk tested scenario is {worst['Scenario']} with final queue {worst['Final Queue']:,.0f} and max wait {worst['Max Wait (min)']} minutes."
    else:
        focus = "Here is an AI-style operational interpretation of the current optimization run."
    bullets = "\n".join([f"- {x}" for x in findings[:4] + recs[:4]])
    data_flags = "\n".join([f"- {x}" for x in anomalies])
    return f"""{focus}\n\nKey interpretation:\n{bullets}\n\nData quality check:\n{data_flags}\n\nDecision note: Treat this as planning intelligence. Final deployment should also consider weather, ferry mechanical status, channel conditions, staffing, and security instructions."""


def ai_management_report(result_df, summary, comparison_df, settings, raw_demand_df):
    findings = ai_findings(result_df, summary, settings)
    recs = ai_recommendations(result_df, summary, settings)
    anomalies = ai_anomalies(raw_demand_df)
    worst = comparison_df.sort_values("Final Queue", ascending=False).iloc[0]
    best = comparison_df.sort_values("Final Queue", ascending=True).iloc[0]
    return f"""LIKONI FERRY OPTIMIZER PRO - AI MANAGEMENT REPORT
Generated: {datetime.now().strftime('%d %B %Y, %I:%M %p')}
Scenario: {settings['scenario']}
Mode: {settings['mode']}

EXECUTIVE SUMMARY
The current model projects total demand of {summary['total_demand']:,}, peak demand of {summary['peak_demand']:,} at {summary['peak_hour']}, average utilization of {summary['avg_utilization']}%, and maximum estimated wait of {summary['max_wait']} minutes. Total planned trips are {summary['total_trips']:,}, with estimated cost of KES {summary['total_cost']:,.0f}.

AI FINDINGS
""" + "\n".join([f"{i+1}. {x}" for i, x in enumerate(findings)]) + f"""

SCENARIO RISK
Lowest queue scenario: {best['Scenario']} with final queue {best['Final Queue']:,.0f}.
Highest queue scenario: {worst['Scenario']} with final queue {worst['Final Queue']:,.0f} and maximum wait {worst['Max Wait (min)']} minutes.

RECOMMENDED ACTIONS
""" + "\n".join([f"{i+1}. {x}" for i, x in enumerate(recs)]) + """

DATA QUALITY / ANOMALY CHECK
""" + "\n".join([f"- {x}" for x in anomalies]) + """

CONCLUSION
Use this report to guide daily ferry deployment, emergency planning, budget forecasting, and service quality monitoring. The AI module is rule-based and runs offline, so no internet or API key is required.
"""


def plot_line(df):
    fig, ax = plt.subplots(figsize=(10, 4.4))
    fig.patch.set_alpha(0)
    ax.set_facecolor("#071528")
    x = range(len(df))
    ax.plot(x, df["Demand"], marker="o", label="Demand")
    ax.plot(x, df["Served Capacity"], marker="o", label="Served Capacity")
    ax.plot(x, df["Unserved Queue"], marker="o", label="Unserved Queue")
    ax.set_xticks(list(x)[::2])
    ax.set_xticklabels([h[:5] for h in df["Hour"]][::2], rotation=45, color="#c9eaff")
    ax.tick_params(axis="y", colors="#c9eaff")
    ax.grid(True, alpha=.2)
    ax.legend()
    ax.set_title("Demand vs Served Capacity", color="#eaf7ff")
    return fig


def plot_small(df, column, title, kind="line"):
    fig, ax = plt.subplots(figsize=(4.2, 2.6))
    fig.patch.set_alpha(0)
    ax.set_facecolor("#071528")
    x = range(len(df))
    if kind == "bar":
        ax.bar(x, df[column])
    else:
        ax.plot(x, df[column], marker="o")
    ax.set_xticks(list(x)[::4])
    ax.set_xticklabels([h[:5] for h in df["Hour"]][::4], rotation=45, color="#c9eaff", fontsize=8)
    ax.tick_params(axis="y", colors="#c9eaff", labelsize=8)
    ax.grid(True, alpha=.18)
    ax.set_title(title, color="#eaf7ff", fontsize=10)
    return fig


def allocation_heatmap(df, max_ferries):
    data = []
    for _, r in df.iterrows():
        deployed = int(r["Ferries Deployed"])
        data.append([1 if i < deployed else 0 for i in range(max_ferries)])
    fig, ax = plt.subplots(figsize=(6.2, 4.6))
    fig.patch.set_alpha(0)
    ax.set_facecolor("#071528")
    ax.imshow(data, aspect="auto", vmin=0, vmax=1)
    ax.set_yticks(range(0, len(df), 2))
    ax.set_yticklabels([h[:11] for h in df["Hour"]][::2], color="#c9eaff", fontsize=8)
    ax.set_xticks(range(max_ferries))
    ax.set_xticklabels([str(i+1) for i in range(max_ferries)], color="#c9eaff")
    ax.set_title("Ferry Allocation Heatmap", color="#eaf7ff", fontsize=10)
    ax.tick_params(length=0)
    return fig


apply_futuristic_theme()

if "demand_df" not in st.session_state:
    st.session_state.demand_df = demand_frame()

with st.sidebar:
    st.markdown("### ⛴️ LIKONI FERRY")
    st.markdown("<div class='accent'>OPTIMIZER PRO v2.0</div>", unsafe_allow_html=True)
    st.divider()
    page = st.radio(
        "Navigation",
        ["Dashboard", "AI Assistant", "Demand & Input", "Optimization", "Scenario Analysis", "Results", "Reports & Export", "Saved Scenarios"],
        label_visibility="collapsed",
    )
    st.divider()
    st.caption("Smart decisions. Smoother crossings.")

st.markdown(
    """
    <div class='hero'>
      <div style='display:flex; justify-content:space-between; gap:16px; align-items:center;'>
        <div>
          <h1>⛴️ LIKONI FERRY OPTIMIZER <span style='color:#00d4ff;'>PRO</span></h1>
          <div style='color:#b7d8ee; margin-top:6px;'>Futuristic ferry scheduling, queue intelligence, cost forecasting and scenario simulation.</div>
        </div>
        <div class='status-pill'><span class='dot'></span> SYSTEM STATUS: OPTIMAL</div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Inputs that remain globally available
left, right = st.columns([1.2, .8])
with right:
    uploaded_project = st.file_uploader("Load saved scenario JSON", type=["json"], key="global_project_uploader")
    if uploaded_project:
        try:
            payload = json.load(uploaded_project)
            st.session_state.demand_df = pd.DataFrame(payload["demand"])
            st.success("Scenario loaded. Review settings manually if needed.")
        except Exception as exc:
            st.error(f"Could not load scenario: {exc}")

settings_col1, settings_col2, settings_col3, settings_col4 = st.columns(4)
max_ferries = settings_col1.number_input("Active Ferry Limit", 1, 12, 6, 1)
capacity = settings_col2.number_input("Capacity per Ferry", 100, 10000, 3000, 100)
max_trips_per_ferry = settings_col3.number_input("Trips per Ferry / Hour", 1, 20, 6, 1)
cost_per_trip = settings_col4.number_input("Cost per Trip (KES)", 100, 500000, 15000, 500)

env_col1, env_col2, env_col3, env_col4 = st.columns(4)
fuel_per_trip = env_col1.number_input("Fuel per Trip (L)", 1.0, 1000.0, 60.0, 1.0)
co2_per_liter = env_col2.number_input("CO₂ per Liter (kg)", 0.1, 10.0, 2.68, 0.01)
scenario = env_col3.selectbox("Scenario Selector", list(SCENARIOS.keys()), index=0)
mode = env_col4.selectbox("Schedule Mode", ["Optimized", "Baseline"], index=0)

settings = {
    "max_ferries": max_ferries,
    "capacity": capacity,
    "max_trips_per_ferry": max_trips_per_ferry,
    "cost_per_trip": cost_per_trip,
    "fuel_per_trip": fuel_per_trip,
    "co2_per_liter": co2_per_liter,
    "scenario": scenario,
    "mode": mode,
}

raw_demand_df = st.session_state.demand_df.copy()
raw_demand_df["Demand"] = raw_demand_df["Demand"].apply(safe_int)
adjusted_demand = [safe_int(x * SCENARIOS[scenario]) for x in raw_demand_df["Demand"].tolist()]
if mode == "Optimized":
    trips = optimize_trips(adjusted_demand, capacity, max_ferries, max_trips_per_ferry)
else:
    trips = baseline_trips(max_ferries, max_trips_per_ferry)
result_df = simulate(adjusted_demand, trips, capacity, max_trips_per_ferry, cost_per_trip, fuel_per_trip, co2_per_liter)
summary = summarize(result_df)

comparison_rows = []
for name, mult in SCENARIOS.items():
    d = [safe_int(x * mult) for x in raw_demand_df["Demand"].tolist()]
    t = optimize_trips(d, capacity, max_ferries, max_trips_per_ferry)
    df = simulate(d, t, capacity, max_trips_per_ferry, cost_per_trip, fuel_per_trip, co2_per_liter)
    s = summarize(df)
    comparison_rows.append({
        "Scenario": name,
        "Total Demand": s["total_demand"],
        "Final Queue": s["final_queue"],
        "Avg Utilization %": s["avg_utilization"],
        "Max Wait (min)": s["max_wait"],
        "Total Trips": s["total_trips"],
        "Total Cost (KES)": s["total_cost"],
    })
comparison_df = pd.DataFrame(comparison_rows)

k1, k2, k3, k4, k5, k6 = st.columns(6)
kpi_data = [
    (k1, "Peak Demand", f"{summary['peak_demand']:,}", summary["peak_hour"], "purple"),
    (k2, "Peak Hour", summary["peak_hour"][:5], "Highest demand window", ""),
    (k3, "Final Queue", f"{summary['final_queue']:,}", "passengers", "green" if summary['final_queue'] == 0 else "orange"),
    (k4, "Total Cost", fmt_money(summary["total_cost"]), "selected scenario", "orange"),
    (k5, "Avg Utilization", f"{summary['avg_utilization']}%", "capacity usage", ""),
    (k6, "Max Wait", f"{summary['max_wait']} min", "estimated", "green" if summary['max_wait'] <= 15 else "orange"),
]
for col, label, value_text, sub, style in kpi_data:
    with col:
        st.markdown(f"<div class='kpi {style}'><div class='label'>{label}</div><div class='value'>{value_text}</div><div class='sub'>{sub}</div></div>", unsafe_allow_html=True)

if page == "Dashboard":
    c1, c2, c3 = st.columns([1.7, .9, 1.15])
    with c1:
        st.markdown("<div class='panel'><div class='panel-title'>Demand vs Served Capacity</div>", unsafe_allow_html=True)
        st.pyplot(plot_line(result_df), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)
    with c2:
        st.markdown("<div class='panel'><div class='panel-title'>Scenario Selector</div>", unsafe_allow_html=True)
        st.dataframe(comparison_df, use_container_width=True, hide_index=True)
        st.markdown("</div>", unsafe_allow_html=True)
    with c3:
        st.markdown("<div class='panel'><div class='panel-title'>Ferry Allocation Recommended</div>", unsafe_allow_html=True)
        st.pyplot(allocation_heatmap(result_df, max_ferries), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    a, b, c, d = st.columns(4)
    with a: st.pyplot(plot_small(result_df, "Utilization %", "Utilization (%)"), use_container_width=True)
    with b: st.pyplot(plot_small(result_df, "Est. Wait (min)", "Estimated Wait (min)"), use_container_width=True)
    with c: st.pyplot(plot_small(result_df, "Unserved Queue", "Queue Build-up"), use_container_width=True)
    with d: st.pyplot(plot_small(result_df, "Cost (KES)", "Operating Cost", "bar"), use_container_width=True)

elif page == "AI Assistant":
    st.markdown("<div class='panel'><div class='panel-title'>AI Operations Assistant</div>", unsafe_allow_html=True)
    st.write("Ask operational questions about queues, costs, ferry allocation, scenarios, and recommendations. This AI module works offline using the optimizer results.")
    q = st.text_area("Ask the AI Assistant", value="What should we do to reduce waiting time during peak hours?", height=100)
    if st.button("🤖 Generate AI Answer"):
        ans = ai_answer(q, result_df, summary, comparison_df, settings, raw_demand_df)
        st.markdown(f"<div class='ai-answer'>{ans.replace(chr(10), '<br>')}</div>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("<div class='ai-card'><b>AI Findings</b><br>" + "<br>".join(ai_findings(result_df, summary, settings)) + "</div>", unsafe_allow_html=True)
    with c2:
        st.markdown("<div class='ai-card'><b>AI Recommendations</b><br>" + "<br>".join(ai_recommendations(result_df, summary, settings)[:5]) + "</div>", unsafe_allow_html=True)
    with c3:
        st.markdown("<div class='ai-card'><b>Anomaly Detection</b><br>" + "<br>".join(ai_anomalies(raw_demand_df)) + "</div>", unsafe_allow_html=True)

    report_text = ai_management_report(result_df, summary, comparison_df, settings, raw_demand_df)
    st.download_button("⬇️ Download AI Management Report", report_text.encode("utf-8"), "likoni_ai_management_report.txt", "text/plain")

elif page == "Demand & Input":
    st.markdown("<div class='panel'><div class='panel-title'>Hourly Demand Input</div>", unsafe_allow_html=True)
    uploaded_csv = st.file_uploader("Upload demand CSV with Hour and Demand columns", type=["csv"])
    if uploaded_csv:
        try:
            new_df = pd.read_csv(uploaded_csv)
            if {"Hour", "Demand"}.issubset(new_df.columns):
                st.session_state.demand_df = new_df[["Hour", "Demand"]].head(24)
                st.success("Demand CSV loaded.")
            else:
                st.error("CSV must contain Hour and Demand columns.")
        except Exception as exc:
            st.error(f"Could not read CSV: {exc}")
    edited = st.data_editor(st.session_state.demand_df, num_rows="fixed", use_container_width=True, key="demand_editor")
    if st.button("Apply Demand Changes"):
        st.session_state.demand_df = edited
        st.success("Demand profile updated.")
    st.markdown("</div>", unsafe_allow_html=True)

elif page == "Optimization":
    st.markdown("<div class='panel'><div class='panel-title'>Optimization Intelligence</div>", unsafe_allow_html=True)
    peak_rows = result_df[result_df["Utilization %"] >= 85]
    if summary["final_queue"] > 0 or not peak_rows.empty:
        st.markdown("<div class='recommendation danger'>⚠️ Peak stress detected. Increase active ferries, trips per hour, or capacity during highlighted windows.</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='recommendation'>✅ Current configuration clears projected demand with acceptable utilization.</div>", unsafe_allow_html=True)
    st.dataframe(result_df[["Hour", "Demand", "Ferries Deployed", "Trips / Departures", "Served Capacity", "Unserved Queue", "Utilization %", "Est. Wait (min)"]], use_container_width=True, hide_index=True)
    st.markdown("</div>", unsafe_allow_html=True)

elif page == "Scenario Analysis":
    st.markdown("<div class='panel'><div class='panel-title'>Scenario Comparison</div>", unsafe_allow_html=True)
    st.dataframe(comparison_df, use_container_width=True, hide_index=True)
    st.bar_chart(comparison_df.set_index("Scenario")[["Final Queue", "Max Wait (min)"]])
    st.markdown("</div>", unsafe_allow_html=True)

elif page == "Results":
    st.markdown("<div class='panel'><div class='panel-title'>Optimization Results</div>", unsafe_allow_html=True)
    st.dataframe(result_df, use_container_width=True, hide_index=True)
    st.markdown("</div>", unsafe_allow_html=True)

elif page == "Reports & Export":
    st.markdown("<div class='panel'><div class='panel-title'>Export Reports</div>", unsafe_allow_html=True)
    e1, e2, e3, e4, e5 = st.columns(5)
    e1.download_button("📄 PDF Report", make_pdf(result_df, comparison_df, summary, scenario), "likoni_ferry_report.pdf", "application/pdf")
    e2.download_button("📊 Excel Report", excel_bytes(result_df, comparison_df), "likoni_ferry_report.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    e3.download_button("📁 CSV Results", result_df.to_csv(index=False).encode("utf-8"), "likoni_results.csv", "text/csv")
    e4.download_button("💾 Save Scenario", project_json(settings, st.session_state.demand_df), "likoni_saved_scenario.json", "application/json")
    e5.download_button("🤖 AI Report", ai_management_report(result_df, summary, comparison_df, settings, raw_demand_df).encode("utf-8"), "likoni_ai_management_report.txt", "text/plain")
    st.markdown("</div>", unsafe_allow_html=True)

elif page == "Saved Scenarios":
    st.markdown("<div class='panel'><div class='panel-title'>Save / Open Scenario Files</div>", unsafe_allow_html=True)
    st.write("Download the current project as JSON, then reload it later from the upload box at the top of the app.")
    st.download_button("💾 Download Current Scenario JSON", project_json(settings, st.session_state.demand_df), "likoni_saved_scenario.json", "application/json")
    st.markdown("</div>", unsafe_allow_html=True)

st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
footer_cols = st.columns(6)
footer_cols[0].metric("Active Ferries", f"{min(max_ferries, int(result_df['Ferries Deployed'].max()))} of {max_ferries}")
footer_cols[1].metric("Today's Trips", f"{summary['total_trips']:,}")
footer_cols[2].metric("Passengers", f"{summary['total_demand']:,}")
footer_cols[3].metric("Fuel", f"{summary['total_fuel']:,.0f} L")
footer_cols[4].metric("CO₂", f"{summary['total_co2']:,.0f} kg")
eff = max(0, 100 - min(100, summary['max_wait']))
footer_cols[5].metric("Efficiency", f"{eff:.1f}%")

