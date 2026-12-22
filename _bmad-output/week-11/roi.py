# /// script
# requires-python = ">=3.10"
# ///
"""Value and cost model for the help desk agent. Every input is invented: replace with yours.

uv run roi.py
"""
BASE = dict(
    questions_per_day=60,      # from ADR 001 sample
    workdays=250,
    manual_minutes=4.0,        # triage time today
    review_minutes=1.0,        # approval and correction time with the agent
    adoption=0.70,             # share of questions that go through the agent
    loaded_rate=90.0,          # USD per engineer hour
    model_cost=0.02,           # USD per question
    build_days=40, day_rate=720.0,
    run_cost_year=4000.0,      # hosting, logs, traces
    upkeep_days_year=18,       # evals, prompt and model updates, review of misses
)


def model(**over):
    a = {**BASE, **over}
    asked = a["questions_per_day"] * a["workdays"] * a["adoption"]
    hours = asked * (a["manual_minutes"] - a["review_minutes"]) / 60
    value = hours * a["loaded_rate"]
    build = a["build_days"] * a["day_rate"]
    run = asked * a["model_cost"] + a["run_cost_year"] + a["upkeep_days_year"] * a["day_rate"]
    return dict(hours=hours, value=value, build=build, run=run,
                year1=value - build - run,
                payback_months=12 * build / (value - run) if value > run else None)


def main():
    r = model()
    pay = f"{r['payback_months']:.1f} months" if r["payback_months"] else "never"
    print(f"Hours saved a year: {r['hours']:.0f}\nValue: {r['value']:,.0f}\nBuild: {r['build']:,.0f}"
          f"\nRun a year: {r['run']:,.0f}\nYear 1 net: {r['year1']:,.0f}\nPayback: {pay}\n")
    print("Sensitivity (year 1 net):")
    print(f"{'input':<20}{'low':>8}{'high':>8}{'net at low':>13}{'net at high':>13}")
    for key, low, high in [("questions_per_day", 30, 90), ("manual_minutes", 2, 6), ("review_minutes", 0.5, 2.5),
                           ("adoption", 0.3, 0.9), ("model_cost", 0.005, 0.20), ("build_days", 30, 80),
                           ("upkeep_days_year", 10, 40)]:
        print(f"{key:<20}{low:>8}{high:>8}{model(**{key: low})['year1']:>13,.0f}{model(**{key: high})['year1']:>13,.0f}")
    worst = model(adoption=0.3, manual_minutes=2, review_minutes=1, build_days=80)
    print(f"\nPessimistic combined year 1 net: {worst['year1']:,.0f}")


if __name__ == "__main__":
    main()
