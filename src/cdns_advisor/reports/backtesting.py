"""Human-readable console reporting for reproducible research backtests."""

from cdns_advisor.backtesting.metrics import summarize_results


METRIC_COLUMNS = (
    ("N", "observations", lambda value: str(int(value))),
    ("Return", "average_return", lambda value: f"{value:.2%}"),
    ("Regret", "average_regret", lambda value: f"{value:.2%}"),
    ("Capture", "average_upside_capture", lambda value: f"{value:.2%}"),
    ("Drawdown", "average_adverse_drawdown", lambda value: f"{value:.2%}"),
    ("Win vs now", "wait_beats_immediate_rate", lambda value: f"{value:.2%}"),
    ("Days", "average_sessions_to_sale", lambda value: f"{value:.1f}"),
)


def render_backtest_report(results, segment: str, horizon_sessions: int, mode: str = "rolling") -> None:
    print("\nBACKTEST RESULTS")
    policy = "one compulsory sale per calendar month" if mode == "calendar_month" else f"rolling {horizon_sessions}-session research windows"
    print(f"Segment: {segment} | Policy: {policy} | Scored outcomes: {len(results)}")
    if results.empty:
        print("No evaluable decisions. Increase history or reduce the minimum-history setting.")
        return
    _render_summary("Strategy comparison", summarize_results(results))
    if segment == "all":
        _render_summary("Chronological segment comparison", summarize_results(results, ("evaluation_segment", "strategy")))
    _render_summary("Calendar-year comparison", summarize_results(results, ("decision_year", "strategy")))
    _render_summary("Market-regime comparison (20-session S&P 500 return)", summarize_results(results, ("market_regime", "strategy")))
    print("Regimes: up >= +2%, down <= -2%, otherwise flat. Regime is assigned at the decision date.")
    print("Realized maximum is evaluation-only for regret/capture; it never selects a sale.\n")


def _render_summary(title, summary) -> None:
    group_columns = [name for name in ("evaluation_segment", "decision_year", "market_regime") if name in summary.columns]
    labels = [(" / ".join(str(row[name]) for name in group_columns) if group_columns else "All", str(row["strategy"])) for _, row in summary.iterrows()]
    rows = []
    for (_, row), (group, strategy) in zip(summary.iterrows(), labels, strict=True):
        rows.append([group, strategy, *[formatter(row[column]) for _, column, formatter in METRIC_COLUMNS]])
    _render_table(title, ("Group", "Strategy", *[heading for heading, _, _ in METRIC_COLUMNS]), rows)


def _render_table(title: str, headers: tuple[str, ...], rows: list[list[str]]) -> None:
    widths = [len(header) for header in headers]
    for row in rows:
        for index, value in enumerate(row):
            widths[index] = max(widths[index], len(value))
    separator = "+" + "+".join("-" * (width + 2) for width in widths) + "+"
    print(f"\n{title}")
    print(separator)
    print(_format_row(headers, widths))
    print(separator)
    for row in rows:
        print(_format_row(tuple(row), widths))
    print(separator)


def _format_row(values: tuple[str, ...], widths: list[int]) -> str:
    return "| " + " | ".join(value.rjust(width) if index >= 2 else value.ljust(width) for index, (value, width) in enumerate(zip(values, widths, strict=True))) + " |"