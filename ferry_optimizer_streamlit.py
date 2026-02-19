import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import csv
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from pulp import LpProblem, LpMinimize, LpVariable, lpSum, LpInteger, PULP_CBC_CMD, value


# -------------------------------
# Helper functions
# -------------------------------
def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def build_realistic_baseline_schedule(hours, max_ferries, max_departures):
    """
    A simple, realistic "current practice" baseline schedule:
    - More trips during rush hours, fewer off-peak.
    """
    baseline = []
    for h in hours:
        if 5 <= h <= 9:       # morning rush
            d = 4
        elif 16 <= h <= 20:   # evening rush
            d = 4
        elif 10 <= h <= 15:   # daytime moderate
            d = 2
        elif 21 <= h <= 23:   # late evening
            d = 2
        else:                 # night / early morning
            d = 1

        d = min(d, max_ferries, max_departures)
        baseline.append(d)
    return baseline


def simulate_queue(demand, departures, capacity):
    """Simulate end-of-hour queue given demand and departures schedule."""
    q = []
    running = 0
    for h in range(24):
        served = departures[h] * capacity
        running = running + demand[h] - served
        if running < 0:
            running = 0
        q.append(running)
    return q


# -------------------------------
# GUI Window Setup
# -------------------------------
root = tk.Tk()
root.title("Likoni Ferry Optimizer - Simon's Science Fair Project")
root.geometry("1100x900")
root.configure(bg="#f0f4f8")

# Title
title_label = tk.Label(
    root,
    text="Optimize Likoni Ferry Schedule (Likoni Ferry Optimizer)",
    font=("Arial", 18, "bold"),
    bg="#f0f4f8",
    fg="#2c3e50"
)
title_label.pack(pady=10)

# Input frame
input_frame = ttk.Frame(root, padding=10)
input_frame.pack(fill="x", padx=20)

demand_label = ttk.Label(input_frame, text="Hourly Passenger Demand (edit numbers below):")
demand_label.grid(row=0, column=0, columnspan=16, pady=5, sticky="w")

demand_entries = []
default_demand = [
    3000, 5000, 8000, 12000, 15000, 12000, 8000, 6000,
    5000, 4000, 4000, 4000, 5000, 6000, 7000, 8000,
    10000, 14000, 12000, 8000, 6000, 4000, 3000, 2000
]

for h in range(24):
    label = ttk.Label(input_frame, text=f"{h:02d}:00")
    label.grid(row=1 + h // 8, column=(h % 8) * 2, padx=5, pady=2, sticky="e")

    entry = ttk.Entry(input_frame, width=8)
    entry.insert(0, str(default_demand[h]))
    entry.grid(row=1 + h // 8, column=(h % 8) * 2 + 1, padx=5, pady=2)
    demand_entries.append(entry)

# Parameters frame
param_frame = ttk.LabelFrame(root, text="Ferry Settings", padding=10)
param_frame.pack(fill="x", padx=20, pady=10)

ttk.Label(param_frame, text="Number of Ferries Available:").grid(row=0, column=0, padx=5, sticky="w")
ferries_var = tk.IntVar(value=4)
ttk.Spinbox(param_frame, from_=1, to=12, textvariable=ferries_var, width=6).grid(row=0, column=1, sticky="w")

ttk.Label(param_frame, text="Capacity per Ferry (passengers):").grid(row=1, column=0, padx=5, sticky="w")
capacity_var = tk.IntVar(value=3000)
ttk.Spinbox(param_frame, from_=500, to=6000, increment=500, textvariable=capacity_var, width=8).grid(row=1, column=1, sticky="w")

ttk.Label(param_frame, text="Max Departures per Hour:").grid(row=2, column=0, padx=5, sticky="w")
max_dep_var = tk.IntVar(value=6)
ttk.Spinbox(param_frame, from_=1, to=20, textvariable=max_dep_var, width=6).grid(row=2, column=1, sticky="w")

ttk.Label(param_frame, text="Cost per Departure (KSh):").grid(row=3, column=0, padx=5, sticky="w")
cost_var = tk.IntVar(value=15000)
ttk.Spinbox(param_frame, from_=1000, to=200000, increment=1000, textvariable=cost_var, width=10).grid(row=3, column=1, sticky="w")

# NEW: Fuel + CO2 parameters
ttk.Label(param_frame, text="Fuel per Departure (liters):").grid(row=0, column=2, padx=(30, 5), sticky="w")
fuel_var = tk.DoubleVar(value=60.0)  # choose an estimate; adjust if you have better data
ttk.Spinbox(param_frame, from_=1, to=500, increment=1, textvariable=fuel_var, width=10).grid(row=0, column=3, sticky="w")

ttk.Label(param_frame, text="CO₂ per Liter (kg):").grid(row=1, column=2, padx=(30, 5), sticky="w")
co2_var = tk.DoubleVar(value=2.68)  # typical diesel emission factor (kg CO2 per liter)
ttk.Spinbox(param_frame, from_=0.1, to=10, increment=0.01, textvariable=co2_var, width=10).grid(row=1, column=3, sticky="w")

# Buttons
button_frame = ttk.Frame(root)
button_frame.pack(pady=8)

# Plot area
plot_frame = ttk.Frame(root)
plot_frame.pack(fill="both", expand=True, padx=20, pady=10)

# Summary label
summary_label = ttk.Label(root, text="Click 'Run Optimization' to see results!", font=("Arial", 12))
summary_label.pack(pady=(0, 6))

# Cost savings indicator
savings_frame = ttk.Frame(root)
savings_frame.pack(fill="x", padx=20, pady=(0, 8))

savings_title = ttk.Label(savings_frame, text="Cost Saving Indicator:", font=("Arial", 12, "bold"))
savings_title.pack(anchor="w")

savings_bar = ttk.Progressbar(savings_frame, orient="horizontal", length=460, mode="determinate", maximum=100)
savings_bar.pack(anchor="w", pady=5)

savings_label = ttk.Label(savings_frame, text="Run optimization to calculate savings.", font=("Arial", 11))
savings_label.pack(anchor="w")

# NEW: CO2 savings indicator
co2_frame = ttk.Frame(root)
co2_frame.pack(fill="x", padx=20, pady=(0, 12))

co2_title = ttk.Label(co2_frame, text="Fuel & CO₂ Saving Indicator:", font=("Arial", 12, "bold"))
co2_title.pack(anchor="w")

co2_bar = ttk.Progressbar(co2_frame, orient="horizontal", length=460, mode="determinate", maximum=100)
co2_bar.pack(anchor="w", pady=5)

co2_label = ttk.Label(co2_frame, text="Run optimization to calculate fuel/CO₂ savings.", font=("Arial", 11))
co2_label.pack(anchor="w")

# Store latest results for export
last_export_rows = None


def reset_demand():
    global last_export_rows
    for e, d in zip(demand_entries, default_demand):
        e.delete(0, tk.END)
        e.insert(0, str(d))

    last_export_rows = None
    export_btn.config(state="disabled")

    summary_label.config(text="Demand reset. Click 'Run Optimization' to see results!")
    savings_bar["value"] = 0
    savings_label.config(text="Run optimization to calculate savings.")
    co2_bar["value"] = 0
    co2_label.config(text="Run optimization to calculate fuel/CO₂ savings.")

    for widget in plot_frame.winfo_children():
        widget.destroy()


def export_results_to_csv():
    global last_export_rows
    if not last_export_rows:
        messagebox.showinfo("Nothing to export", "Please run the optimization first.")
        return

    filepath = filedialog.asksaveasfilename(
        defaultextension=".csv",
        filetypes=[("CSV files", "*.csv")],
        title="Save Results as CSV"
    )
    if not filepath:
        return

    try:
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Hour",
                "Demand",
                "Baseline_Departures",
                "Optimized_Departures",
                "Baseline_Served",
                "Optimized_Served",
                "Baseline_Queue_EndHour",
                "Optimized_Queue_EndHour"
            ])
            writer.writerows(last_export_rows)

        messagebox.showinfo("Export Complete", f"Saved results to:\n{filepath}")
    except Exception as ex:
        messagebox.showerror("Export Error", f"Could not save file.\n\n{ex}")


def run_optimization():
    global last_export_rows

    # Read demand
    try:
        demand = [int(e.get()) for e in demand_entries]
        if any(x < 0 for x in demand):
            raise ValueError("Demand cannot be negative.")
    except Exception:
        messagebox.showerror("Input Error", "Please enter valid non-negative numbers for demand!")
        return

    hours = list(range(24))

    # Read parameters
    max_ferries = ferries_var.get()
    capacity = capacity_var.get()
    max_departures = max_dep_var.get()
    cost_per_departure = cost_var.get()

    fuel_per_departure = float(fuel_var.get())
    co2_per_liter = float(co2_var.get())

    if min(max_ferries, capacity, max_departures, cost_per_departure) <= 0:
        messagebox.showerror("Input Error", "All ferry settings must be positive values.")
        return

    if fuel_per_departure <= 0 or co2_per_liter <= 0:
        messagebox.showerror("Input Error", "Fuel per departure and CO₂ per liter must be positive.")
        return

    # Build realistic baseline
    baseline_departures = build_realistic_baseline_schedule(hours, max_ferries, max_departures)
    baseline_served = [d * capacity for d in baseline_departures]
    baseline_queue = simulate_queue(demand, baseline_departures, capacity)

    # -------------------------------
    # PuLP Model (Optimize to reduce waiting)
    # -------------------------------
    model = LpProblem("Likoni_Optimization", LpMinimize)

    departures = LpVariable.dicts(
        "Departures",
        hours,
        lowBound=0,
        upBound=min(max_departures, max_ferries),
        cat=LpInteger
    )
    queue = LpVariable.dicts("Queue", hours, lowBound=0)

    # Objective: minimize total queue (waiting)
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
        messagebox.showerror(
            "No Solution",
            "No optimal solution found!\n\nTry increasing:\n- Number of ferries\n- Capacity\n- Max departures per hour"
        )
        return

    # Extract optimized results
    opt_departures = [int(round(value(departures[h]))) for h in hours]
    opt_served = [d * capacity for d in opt_departures]
    opt_queue = simulate_queue(demand, opt_departures, capacity)

    # Costs
    baseline_total_departures = sum(baseline_departures)
    optimized_total_departures = sum(opt_departures)

    baseline_cost = baseline_total_departures * cost_per_departure
    optimized_cost = optimized_total_departures * cost_per_departure

    savings = baseline_cost - optimized_cost
    savings_pct = (savings / baseline_cost * 100) if baseline_cost > 0 else 0
    savings_pct_clamped = clamp(savings_pct, 0, 100)

    # Fuel + CO2
    baseline_fuel = baseline_total_departures * fuel_per_departure
    optimized_fuel = optimized_total_departures * fuel_per_departure
    fuel_saved = baseline_fuel - optimized_fuel
    fuel_saved_pct = (fuel_saved / baseline_fuel * 100) if baseline_fuel > 0 else 0
    fuel_saved_pct_clamped = clamp(fuel_saved_pct, 0, 100)

    baseline_co2 = baseline_fuel * co2_per_liter
    optimized_co2 = optimized_fuel * co2_per_liter
    co2_saved = baseline_co2 - optimized_co2

    # Waiting comparison (visible indicator)
    baseline_max_queue = max(baseline_queue) if baseline_queue else 0
    optimized_max_queue = max(opt_queue) if opt_queue else 0
    total_demand = sum(demand)

    baseline_wait_score = ((total_demand - baseline_max_queue) / total_demand * 100) if total_demand > 0 else 0
    optimized_wait_score = ((total_demand - optimized_max_queue) / total_demand * 100) if total_demand > 0 else 0

    # Prepare export rows
    last_export_rows = []
    for h in hours:
        last_export_rows.append([
            f"{h:02d}:00",
            demand[h],
            baseline_departures[h],
            opt_departures[h],
            baseline_served[h],
            opt_served[h],
            int(round(baseline_queue[h])),
            int(round(opt_queue[h]))
        ])
    export_btn.config(state="normal")

    # -------------------------------
    # Plot
    # -------------------------------
    for widget in plot_frame.winfo_children():
        widget.destroy()

    fig, ax1 = plt.subplots(figsize=(9.4, 4.6))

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

    canvas = FigureCanvasTkAgg(fig, master=plot_frame)
    canvas.draw()
    canvas.get_tk_widget().pack(fill="both", expand=True)

    # -------------------------------
    # Summary + Indicators
    # -------------------------------
    summary_text = (
        f"Total Demand: {total_demand:,}\n\n"
        f"BASELINE (Realistic Current Schedule)\n"
        f"  Total Departures: {baseline_total_departures}\n"
        f"  Max Queue: {baseline_max_queue:,.0f}\n"
        f"  Waiting Score: ~{baseline_wait_score:.0f}%\n"
        f"  Cost: KSh {baseline_cost:,.0f}\n"
        f"  Fuel: {baseline_fuel:,.0f} L\n"
        f"  CO₂: {baseline_co2:,.0f} kg\n\n"
        f"OPTIMIZED (Model Output)\n"
        f"  Total Departures: {optimized_total_departures}\n"
        f"  Max Queue: {optimized_max_queue:,.0f}\n"
        f"  Waiting Score: ~{optimized_wait_score:.0f}%\n"
        f"  Cost: KSh {optimized_cost:,.0f}\n"
        f"  Fuel: {optimized_fuel:,.0f} L\n"
        f"  CO₂: {optimized_co2:,.0f} kg\n\n"
        f"✅ Savings: KSh {savings:,.0f} ({savings_pct:.1f}%)\n"
        f"🌍 Fuel saved: {fuel_saved:,.0f} L ({fuel_saved_pct:.1f}%)\n"
        f"🌿 CO₂ reduced: {co2_saved:,.0f} kg"
    )
    summary_label.config(text=summary_text)

    savings_bar["value"] = savings_pct_clamped
    if savings >= 0:
        savings_label.config(text=f"✅ Savings: KSh {savings:,.0f} ({savings_pct:.1f}%) compared to baseline schedule")
    else:
        savings_label.config(text=f"⚠️ Higher cost than baseline by KSh {abs(savings):,.0f} ({abs(savings_pct):.1f}%)")

    co2_bar["value"] = fuel_saved_pct_clamped
    if fuel_saved >= 0:
        co2_label.config(text=f"🌍 Fuel saved: {fuel_saved:,.0f} L ({fuel_saved_pct:.1f}%) | CO₂ reduced: {co2_saved:,.0f} kg")
    else:
        co2_label.config(text=f"⚠️ More fuel used than baseline by {abs(fuel_saved):,.0f} L | CO₂ increased by {abs(co2_saved):,.0f} kg")


# Style
style = ttk.Style()
try:
    style.theme_use("clam")
except Exception:
    pass
style.configure("Accent.TButton", font=("Arial", 12, "bold"))

run_btn = ttk.Button(button_frame, text="Run Optimization", command=run_optimization, style="Accent.TButton")
run_btn.pack(side="left", padx=10)

reset_btn = ttk.Button(button_frame, text="Reset Demand", command=reset_demand)
reset_btn.pack(side="left", padx=10)

export_btn = ttk.Button(button_frame, text="Export Results (CSV)", command=export_results_to_csv, state="disabled")
export_btn.pack(side="left", padx=10)

root.mainloop()
