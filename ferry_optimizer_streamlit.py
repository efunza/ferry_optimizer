# ferry_optimizer_streamlit.py
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
from pulp import LpProblem, LpMinimize, LpVariable, lpSum, LpInteger, PULP_CBC_CMD, value

st.set_page_config(page_title="Likoni Ferry Optimizer", layout="wide")


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def build_realistic_baseline_schedule(hours, max_ferries, max_departures):
    baseline = []
    for h in hours:
        if 5 <= h <= 9:
            d = 4
        elif 16 <= h <= 20:
            d = 4
        elif 10 <= h <= 15:
            d = 2
        elif 21 <= h <= 23:
            d = 2
        else:
            d = 1
        d = min(d, max_ferries, max_departures)
        baseline.append(d)
    return baseline


def simulate_queue(demand, departures, capacity):
    q = []
    running = 0
    for h in range(24):
        served = departures[h] * capacity
        running = running + demand[h] - served
        if running < 0:
            running = 0
        q.append(running)
    return q


def solve_optimization(demand, max_ferries, capacity, max_departures):
    hours = list(range(24))

    model = LpProblem("Likoni_Optimization", LpMinimize)
    departures = LpVariable.dicts(
        "Departures", hours,
        lowBound=0,
        upBound=min(max_departures, max_ferries),
        cat=LpInteger
    )
    queue = LpVariable.dicts("Queue", hours, lowBound=0)

    model += lpSum(queue[h] for h in hours)

    for h in hours:
        served = departures[h] * capacity
        if h == 0:
            model += queue[h] == demand[h] - served
        else:
            model += queue[h] == queue[h - 1] + demand[h] - served

        model += queue[h] >= 0
        model += departures[h] <= max_ferries
        model += departures[h] <= max_departures

    model.solve(PULP_CBC_CMD(msg=0))

    if model.status != 1:
        return None

    opt_departures = [int(round(value(departures[h]))) for h in hours]
    return opt_departures


# -------------------------
# UI
# -------------------------
st.title("🚢 Likoni Ferry Optimizer (Streamlit Version)")
st.write("Optimize hourly departures to reduce passenger waiting and show cost + CO₂ savings compared to a realistic baseline.")

default_demand = [
    3000, 5000, 8000, 12000, 15000, 12000, 8000, 6000,
    5000, 4000, 4000, 4000, 5000, 6000, 7000, 8000,
    10000, 14000, 12000, 8000, 6000, 4000, 3000, 2000
]

colA, colB = st.columns([1.2, 1])

with colA:
    st.subheader("Hourly Demand (editable)")
    df_demand = pd.DataFrame({
        "Hour": [f"{h:02d}:00" for h in range(24)],
        "Demand": default_demand
    })
    edited = st.data_editor(df_demand, num_rows="fixed", use_container_width=True)
    demand = edited["Demand"].astype(int).tolist()

with colB:
    st.subheader("Ferry Settings")
    max_ferries = st.number_input("Number of Ferries Available", min_value=1, max_value=12, value=4, step=1)
    capacity = st.number_input("Capacity per Ferry (passengers)", min_value=500, max_value=6000, value=3000, step=500)
    max_departures = st.number_input("Max Departures per Hour", min_value=1, max_value=20, value=6, step=1)

    st.subheader("Costs & Environment")
    cost_per_departure = st.number_input("Cost per Departure (KSh)", min_value=1000, max_value=200000, value=15000, step=1000)
    fuel_per_departure = st.number_input("Fuel per Departure (liters)", min_value=1.0, max_value=500.0, value=60.0, step=1.0)
    co2_per_liter = st.number_input("CO₂ per Liter (kg)", min_value=0.1, max_value=10.0, value=2.68, step=0.01)

run = st.button("✅ Run Optimization")

if run:
    if any(x < 0 for x in demand):
        st.error("Demand values must be non-negative.")
        st.stop()

    hours = list(range(24))

    # Baseline
    baseline_departures = build_realistic_baseline_schedule(hours, max_ferries, max_departures)
    baseline_served = [d * capacity for d in baseline_departures]
    baseline_queue = simulate_queue(demand, baseline_departures, capacity)

    # Optimize
    opt_departures = solve_optimization(demand, max_ferries, capacity, max_departures)
    if opt_departures is None:
        st.error("No optimal solution found. Try increasing ferries/capacity/max departures.")
        st.stop()

    opt_served = [d * capacity for d in opt_departures]
    opt_queue = simulate_queue(demand, opt_departures, capacity)

    # Cost
    baseline_total_departures = sum(baseline_departures)
    optimized_total_departures = sum(opt_departures)

    baseline_cost = baseline_total_departures * cost_per_departure
    optimized_cost = optimized_total_departures * cost_per_departure
    savings = baseline_cost - optimized_cost
    savings_pct = (savings / baseline_cost * 100) if baseline_cost > 0 else 0

    # Fuel + CO2
    baseline_fuel = baseline_total_departures * fuel_per_departure
    optimized_fuel = optimized_total_departures * fuel_per_departure
    fuel_saved = baseline_fuel - optimized_fuel
    fuel_saved_pct = (fuel_saved / baseline_fuel * 100) if baseline_fuel > 0 else 0

    baseline_co2 = baseline_fuel * co2_per_liter
    optimized_co2 = optimized_fuel * co2_per_liter
    co2_saved = baseline_co2 - optimized_co2

    # Summary metrics
    total_demand = sum(demand)
    baseline_max_queue = max(baseline_queue)
    optimized_max_queue = max(opt_queue)

    # Indicators
    st.subheader("📌 Key Results")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Baseline Cost (KSh)", f"{baseline_cost:,.0f}")
    m2.metric("Optimized Cost (KSh)", f"{optimized_cost:,.0f}", f"{savings:,.0f}")
    m3.metric("Fuel Saved (L)", f"{fuel_saved:,.0f}", f"{fuel_saved_pct:.1f}%")
    m4.metric("CO₂ Reduced (kg)", f"{co2_saved:,.0f}")

    # Progress indicators
    st.write("### 💰 Cost Saving Indicator")
    st.progress(clamp(savings_pct, 0, 100) / 100)
    st.write(f"**Savings:** KSh {savings:,.0f} (**{savings_pct:.1f}%**) compared to baseline schedule.")

    st.write("### 🌿 Fuel & CO₂ Saving Indicator")
    st.progress(clamp(fuel_saved_pct, 0, 100) / 100)
    st.write(f"**Fuel saved:** {fuel_saved:,.0f} L (**{fuel_saved_pct:.1f}%**)  |  **CO₂ reduced:** {co2_saved:,.0f} kg")

    # Plot
    st.subheader("📊 Demand vs Served + Queue (Baseline vs Optimized)")

    fig, ax1 = plt.subplots(figsize=(11, 5))
    ax1.bar(hours, demand, width=0.25, label="Demand", alpha=0.7)
    ax1.bar([h + 0.25 for h in hours], baseline_served, width=0.25, label="Baseline Served", alpha=0.7)
    ax1.bar([h + 0.50 for h in hours], opt_served, width=0.25, label="Optimized Served", alpha=0.7)
    ax1.set_xlabel("Hour of Day")
    ax1.set_ylabel("Passengers")
    ax1.set_xticks(list(range(0, 24, 2)))
    ax1.legend(loc="upper left")

    ax2 = ax1.twinx()
    ax2.plot(hours, baseline_queue, marker="o", label="Baseline Queue", linewidth=1.5)
    ax2.plot(hours, opt_queue, marker="o", label="Optimized Queue", linewidth=1.5)
    ax2.set_ylabel("Queue Size (End of Hour)")
    ax2.legend(loc="upper right")

    fig.tight_layout()
    st.pyplot(fig)

    # Results table
    st.subheader("📋 Hour-by-hour Results")
    df = pd.DataFrame({
        "Hour": [f"{h:02d}:00" for h in hours],
        "Demand": demand,
        "Baseline Departures": baseline_departures,
        "Optimized Departures": opt_departures,
        "Baseline Served": baseline_served,
        "Optimized Served": opt_served,
        "Baseline Queue (end hour)": baseline_queue,
        "Optimized Queue (end hour)": opt_queue
    })
    st.dataframe(df, use_container_width=True)

    # CSV download
    csv_data = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Download Results CSV",
        data=csv_data,
        file_name="likoni_ferry_results.csv",
        mime="text/csv"
    )

else:
    st.info("Edit demand and settings, then click **Run Optimization**.")
