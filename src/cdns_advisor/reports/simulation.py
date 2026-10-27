"""Console report for the point-in-time monthly sale simulation."""

import pandas as pd

from cdns_advisor.backtesting.metrics import summarize_results
from cdns_advisor.reports.backtesting import METRIC_COLUMNS, _render_table


def render_simulation_report(results: pd.DataFrame, months: int) -> None:
    print("\nMONTHLY SALE SIMULATION")
    print(f"Policy: one share sold per completed calendar month | Requested months: {months} | Completed months: {results['cycle_month'].nunique() if not results.empty else 0}")
    print("All model and ensemble decisions use only data available at that session's close. perfect_close_hindsight is a comparison only.")
    if results.empty:
        print("No complete eligible months are available.")
        return
    _render_monthly_rows(results)
    _render_cash_and_metric_summary(results)
    print("Sale day is 1-based within the month. Forced month-end sales ensure exactly one sale per strategy per month.")
    print("Return, regret, capture, drawdown, and Win vs now use the same definitions as the calendar-month backtest.\n")


def _render_monthly_rows(results: pd.DataFrame) -> None:
    rows = []
    ordered = results.sort_values(["cycle_month", "strategy"])
    for _, row in ordered.iterrows():
        sale_date = pd.Timestamp(row["sale_timestamp"]).strftime("%Y-%m-%d")
        state = "forced" if row["forced_month_end"] else str(row["decision_state"])
        rows.append([
            str(row["cycle_month"]), str(row["strategy"]), sale_date, f"D{int(row['sale_day_of_month_cycle']):02d}", state,
            f"${row['sale_price']:,.2f}", f"{row['sale_return']:.2%}", f"{row['regret']:.2%}",
            f"{row['upside_capture']:.2%}", f"{row['adverse_drawdown']:.2%}",
            f"{row['wait_beats_immediate']:.0%}", f"${row['cumulative_sale_proceeds']:,.2f}",
        ])
    _render_table("Month-by-month sales", ("Month", "Strategy", "Sale date", "Day", "Decision", "Sale $", "Return", "Regret", "Capture", "Drawdown", "Win", "Cash total"), rows)


def _render_cash_and_metric_summary(results: pd.DataFrame) -> None:
    summary = summarize_results(results)
    cash = results.groupby("strategy", sort=True).agg(total_sale_proceeds=("sale_price", "sum"), final_cash=("cumulative_sale_proceeds", "max"), average_sale_day=("sale_day_of_month_cycle", "mean")).reset_index()
    summary = summary.merge(cash, on="strategy", validate="one_to_one")
    rows = []
    for _, row in summary.iterrows():
        metrics = [formatter(row[column]) for _, column, formatter in METRIC_COLUMNS]
        rows.append([str(row["strategy"]), f"${row['total_sale_proceeds']:,.2f}", f"${row['final_cash']:,.2f}", f"{row['average_sale_day']:.1f}", *metrics])
    _render_table("Summary: one share added and sold each month", ("Strategy", "Total proceeds", "Ending cash", "Avg sale day", *[heading for heading, _, _ in METRIC_COLUMNS]), rows)