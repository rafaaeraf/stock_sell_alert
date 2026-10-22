# CDNS Monthly Sell Advisor
## Project Brief and Implementation Plan

**Document purpose:** Provide a clear project specification for implementing the first version of the CDNS Monthly Sell Advisor in Codex.

**Status:** Planning only. No implementation has started.

---

## 1. Project Overview

Build a Python application focused exclusively on **Cadence Design Systems (NASDAQ: CDNS)**. The application will help the user decide whether the current moment is a favorable time to sell some of their existing shares.

The user already holds a substantial position and sells some shares periodically. The objective is not day trading, high-frequency trading, or automated execution. It is to make a better-informed decision about **when to sell**, using market data, simple technical analysis, statistical methods, and historical testing.

The ideal theoretical outcome would be selling near the highest price reached within a future month. That exact maximum cannot be known in advance, so the practical goal is to estimate favorable selling opportunities while accounting for uncertainty and the risk of waiting.

The application must provide an explainable recommendation, not merely an unexplained price forecast.

### Core principles

- Start with free data sources and APIs.
- Make data providers easy to replace.
- Avoid complex data sources, especially news processing, in the initial version.
- Start with simple, interpretable analysis methods.
- Treat backtesting as a core feature, not an afterthought.
- Make the execution flow transparent and easy to debug.
- Do not require a local database in the first version.
- Keep the architecture open to local caching or a database later if runtime becomes excessive.
- Make it straightforward to add and compare new models and techniques.
- Do not connect to a brokerage or place trades automatically in the initial version.
- The user decides how many shares to sell. The first version only recommends **SELL NOW / PREPARE FOR OPEN / WAIT**, as appropriate to market conditions.

---

## 2. Operating Modes

The application must have two main modes.

### 2.1 Recommendation mode

This is the normal, push-button usage mode.

It should:

1. Load configuration.
2. Determine the current market state and the most recent reliable data available.
3. Fetch the required data.
4. Validate freshness, completeness, and consistency.
5. Calculate features and technical indicators.
6. Run only the currently approved/active models.
7. combine model outputs using the configured decision strategy.
8. Produce a clear recommendation with supporting evidence, uncertainty, risks, and data timestamps.

Recommendation mode must **not** train models, tune parameters, or silently promote experimental models. It should use the approved model configuration and parameters.

Suggested command:

```bash
python -m cdns_advisor recommend
```

### 2.2 Backtesting mode

This mode is for evaluating current strategies and experimenting with proposed ones.

It should:

1. Run strategies over historical dates.
2. Simulate decisions using only information available at each historical decision time.
3. Compare active models, experimental models, and simple baselines.
4. Evaluate both returns and the risk of waiting.
5. Produce reproducible metrics and reports.
6. Keep experimental models separate from approved models.

Suggested command:

```bash
python -m cdns_advisor backtest
```

The backtest command should eventually support configuration or command-line options for the historical period, selected models, strategy variants, and other relevant parameters. Avoid overengineering the CLI in the first iteration.

**Important:** Backtesting and recommendation mode should share the same feature calculations, model interfaces, and decision logic wherever possible. Backtesting differs mainly in that it repeats the pipeline at many historical timestamps and strictly enforces point-in-time data availability.

---

## 3. Recommendation Horizon and Decision Objective

Use a **rolling horizon of approximately 20–22 trading sessions** as the initial forecasting horizon. This is not a mandatory deadline to sell.

The user has no hard monthly selling date. It is acceptable to wait 30–40 days or longer for a better opportunity. Therefore:

- Re-run the recommendation whenever desired.
- A “WAIT” recommendation may remain valid beyond the initial forecast horizon, but should be reassessed with fresh data.
- Do not force a sale merely because 22 trading sessions have elapsed.
- The model must not assume that waiting is always better; it should weigh the expected upside against downside risk and uncertainty.

The user has a fixed or independently chosen quantity of shares to sell. **Share quantity is outside the first version's decision model.** The program only recommends whether to sell now, prepare for the next open, or wait. The user remains responsible for deciding the quantity and executing the transaction.

### Decision objective

Estimate whether selling at the current opportunity is preferable to waiting for a potentially better price.

Potential outputs include:

- Estimated return and price distribution over multiple horizons.
- Probability of exceeding the current reference price or configured thresholds.
- Downside risk while waiting.
- Evidence that the opportunity is improving or deteriorating.
- A transparent decision score or rule-based recommendation.

Do not claim that the model can reliably predict the exact future monthly high. Present estimates as uncertain, probabilistic scenarios.

---

## 4. Market-State-Aware Recommendation

The program may be run during the regular trading session, after market close, or before the next session. The underlying analysis pipeline should remain mostly the same, while data selection and recommendation wording adapt to the current state.

### During regular market hours

Use, where available:

- A sufficiently recent CDNS quote or intraday observation.
- The current day's price movement and volume.
- The previous official close.
- Current benchmark and sector data, where available.

The recommendation should answer: **“Should I sell now, or wait?”**

If the available quote is delayed, the report must say so and show its timestamp. Never label delayed data as real-time.

### After the regular session closes

Use:

- The latest official daily close.
- The completed session's price movement and volume.
- Extended-hours data if the chosen provider offers it reliably.

The recommendation should answer: **“Should I prepare an order for the next market open, or wait?”**

Do not assume that the last close will be the next opening price. Overnight news, extended-hours activity, and opening gaps can materially change the opportunity.

### Pre-market

Use the prior official close and pre-market data if available and sufficiently reliable. Explicitly identify extended-hours observations and their timestamps.

If extended-hours data is unavailable, state this clearly and base the recommendation on the last reliable data. Consider recommending waiting for regular-session price discovery when appropriate.

### Market calendar and timezone

- Use the NASDAQ/US market calendar, including holidays and early closes, rather than simplistic weekday checks.
- Handle the `America/New_York` timezone and daylight-saving transitions.
- Distinguish the regular session from pre-market and after-hours sessions.
- Detect stale or inconsistent observations and fail safely when the data is inadequate.

### No automated trading

The first version is advisory only. It must not submit, modify, or cancel brokerage orders.

A recommendation to prepare an order for the next open is not authorization to submit one. The report may explain considerations such as limit versus market orders, but the user will execute any trade manually.

---

## 5. Data Sources and Provider Abstraction

Start with free sources, while designing the code so that the source can be replaced without rewriting analysis or decision logic.

### Initial data requirements

1. **CDNS daily price history:** adjusted and unadjusted OHLCV fields where available, with clear treatment of splits and dividends.
2. **Recent/intraday prices:** to support in-session decisions, if available from the selected free provider.
3. **Extended-hours prices:** pre-market and after-hours observations if supported by the provider.
4. **Market benchmarks:** consider NASDAQ Composite and/or S&P 500.
5. **Semiconductor-sector proxy:** consider SOXX or another appropriate liquid ETF.
6. **Trading calendar:** regular sessions, holidays, and early closes.
7. **Corporate events:** at minimum, an earnings calendar if accessible from a free source. News ingestion and natural-language processing are out of scope initially.

### Candidate provider

`yfinance` can be evaluated for the first prototype because it is convenient and free to use in many personal workflows. It is an unofficial interface to Yahoo Finance, can be rate-limited or changed, and must not be assumed to provide reliable real-time or extended-hours data in every circumstance.

Before relying on it, verify its current capabilities, usage terms, history adjustment behavior, and the availability/freshness of intraday data. If needed, evaluate alternatives with documented APIs and free tiers, such as Alpha Vantage or Finnhub. Do not assume that any provider's free tier offers all required data.

Do not add several providers immediately. Start with one provider and add a fallback only if a concrete requirement justifies it.

### Provider design

Analysis code must not call provider-specific APIs directly. Define a small provider interface for the required operations, for example:

- `fetch_daily_prices(...)`
- `fetch_intraday_prices(...)`
- `fetch_extended_hours_prices(...)`
- `fetch_benchmark_prices(...)`
- `fetch_corporate_events(...)`

Exact signatures can be refined during implementation. The interface should make unsupported capabilities explicit rather than silently substituting inappropriate data.

Each returned dataset should carry or preserve metadata such as:

- Provider name.
- Symbol.
- Retrieval time.
- Observation timestamps and timezone.
- Whether prices are delayed, intraday, official daily closes, adjusted, or extended-hours.
- Any provider warnings or known limitations.

Never silently mix incompatible price bases, timezones, or timestamps.

---

## 6. Feature Engineering and Initial Analysis

Start with simple, interpretable features. Avoid complicated or opaque techniques until a baseline is established.

### Technical indicators

Potential initial features:

- Moving averages: 20, 50, and 200 trading sessions.
- RSI, initially with a 14-session lookback.
- MACD.
- ATR as a measure of recent price movement.
- Bollinger Bands.
- Relative volume.
- Distance from recent highs and lows.
- Returns over several lookback periods.

Indicators must be calculated consistently and tested. Avoid treating a single threshold—for example, RSI above 70—as an automatic sell signal. Indicators should contribute context, not act as infallible rules.

### Historical behavior

Calculate and investigate:

- Rolling returns over 5, 10, and 20 trading sessions.
- Rolling volatility.
- Forward maximum and minimum prices for historical evaluation.
- Historical drawdowns while waiting for a price target.
- Behavior after recent rallies or declines.
- Relationship between CDNS returns and benchmark/sector returns.

Forward-looking fields such as future maxima and minima are permitted in **backtest labels and evaluation metrics only**. They must never enter a live model's features or a historical prediction's inputs.

### Market context

Initially use market and sector prices rather than news analysis. Include corporate-event dates if reliably available, so that the report can warn about upcoming earnings and the backtest can analyze event-period behavior.

---

## 7. Model Architecture and Extensibility

Models should be plug-in-like components with a shared interface. Adding a new model should not require changing the CLI, data providers, report renderer, or decision engine.

Each model should clearly define:

- Its name and version.
- Required features and data.
- Parameters and defaults.
- How it is fitted, if applicable.
- How it produces predictions.
- Any limitations or data requirements.

A prediction result should use a common structure and include, as applicable:

- Reference price and timestamp.
- Forecast horizon.
- Expected return or price distribution.
- Probability estimates.
- Uncertainty or prediction intervals.
- Diagnostics and explanatory metadata.

### Initial models

Implement only a small baseline set:

1. **Historical baseline:** empirical return distributions for relevant horizons, providing a simple benchmark.
2. **Simple statistical/probabilistic model:** for example, logistic regression estimating the probability of a defined price event, using a small set of features.
3. **Scenario simulation:** for example, bootstrap simulation of historical returns to estimate plausible price paths and downside/upside scenarios.

The exact order can be adjusted based on implementation effort. First establish a valid baseline and backtesting framework; then add the simplest model that can be evaluated reliably.

Do not start with deep learning, reinforcement learning, or complex trading algorithms. Additional models must demonstrate value through out-of-sample testing before being recommended.

### Active versus experimental models

Maintain a clear distinction between:

- **Active/approved models:** used by recommendation mode.
- **Experimental models:** available to backtesting but not used in normal recommendations unless explicitly promoted through configuration.

Model parameters should be explicit and reproducible. Backtesting must not silently modify the production configuration.

---

## 8. Decision Engine

Keep the decision engine separate from individual models. It should transform model outputs and data-quality information into a clear recommendation.

Possible recommendation states:

- `SELL_NOW`: during the regular session, evidence favors selling now.
- `PREPARE_FOR_OPEN`: outside the regular session, evidence favors considering a sale around the next open; this is advisory and does not place an order.
- `WAIT`: evidence favors waiting and reassessing later.
- `INSUFFICIENT_DATA`: data is stale, missing, inconsistent, or insufficient for a defensible recommendation.

The exact rules and score should be defined only after the baseline and backtesting framework exist. Avoid arbitrary scores that look precise without empirical justification.

The decision should account for:

- Current reference price.
- Estimated upside from waiting.
- Probability of achieving that upside.
- Downside risk and uncertainty.
- Remaining forecast horizon.
- Data freshness and quality.
- Market state and relevant corporate events.

The report must explain **why** the recommendation was made and identify its most important uncertainties. A recommendation should not be produced as if it were reliable when required data is missing.

Do not automatically infer that a high expected future price means “wait”; the distribution and downside risk matter.

---

## 9. Backtesting Requirements

Backtesting is a core project feature and must be implemented carefully.

### Baseline strategies

Compare the model against simple, realistic alternatives, such as:

- Sell on the first eligible trading session of a rolling period.
- Sell on a fixed trading-session number.
- Sell when a pre-defined return threshold is reached.
- The proposed model-based strategy.

A hindsight oracle that sells at the maximum realized price may be reported as a theoretical upper bound only. It is not an executable strategy and must be clearly labeled as such.

### Evaluation metrics

Consider reporting:

- Sale price and return relative to the starting reference price.
- Regret: difference between the realized maximum and the chosen sale price.
- Fraction of the available upside captured.
- Frequency with which waiting outperformed selling immediately.
- Drawdown or adverse movement while waiting.
- Time until a sell decision.
- Performance across different market regimes and years.
- Number of observations and confidence/uncertainty around reported metrics.

Metrics must be defined precisely, especially when comparing a strategy that can wait indefinitely with one that sells within a fixed period.

### Avoiding look-ahead bias

This is mandatory:

- For each historical decision timestamp, use only data that would have been available at that time.
- Compute rolling features from past data only.
- Do not use future maxima/minima as features.
- Avoid using revised or future-known event information as though it were available earlier.
- Account for market-session timing, delayed data, and overnight gaps.
- Split training, validation, and test periods chronologically.
- Prefer walk-forward evaluation when feasible.
- Tune parameters only on training/validation data, never on the final test period.
- Clearly distinguish model training from evaluation.

Backtesting should share the live feature, model, and decision code where practical. A backtest that uses a different decision process from recommendation mode is not sufficient evidence of live usefulness.

### Reproducibility

Record the configuration, model versions, historical period, provider/data metadata, and relevant random seeds. The first version can produce reports and files without a database; durable experiment tracking can be added later.

---

## 10. Transparent CLI and Debugging

The interface should be a clear, step-by-step terminal experience rather than a black box.

For each run, show numbered stages, for example:

1. Initialization and configuration.
2. Market-state detection.
3. Data collection.
4. Data validation.
5. Feature calculation.
6. Model execution and decision.
7. Report generation.

For each stage, show:

- Status and elapsed time.
- Relevant record counts and timestamps.
- Warnings and fallback behavior.
- A concise description of what was computed.

Use standard logging levels (`DEBUG`, `INFO`, `WARNING`, `ERROR`). Normal output should explain the process; debug output should expose more detailed diagnostics. Avoid dumping huge dataframes to the terminal by default.

If an error occurs, identify the stage and provider involved and provide an actionable message. Do not silently replace missing data with fabricated values or continue with an invalid dataset.

The report should show the data reference time prominently, so the user can distinguish a current-session signal from one based on the previous close.

---

## 11. Report Outputs

The first version should generate:

### Console summary

- Recommendation state: sell now, prepare for open, wait, or insufficient data.
- Reference price and timestamp.
- Market state.
- Model outputs and relevant probabilities.
- Main reasons for the recommendation.
- Main risks and limitations.
- Upcoming earnings/event warning, if reliable data is available.
- Data-quality warnings.

### Detailed report

Include tables and charts such as:

- CDNS price history with technical indicators.
- Recent returns and volatility.
- Model forecast distributions or scenario ranges.
- Estimated probabilities for relevant price events.
- Historical backtest comparisons.
- Diagnostics explaining how the final recommendation was formed.

HTML, PNG, or JSON output can be considered. Keep report generation separate from analysis logic. Do not make a database mandatory just to generate reports.

Never present illustrative or simulated prices as actual quotes. All examples and forecasts must be labeled clearly.

---

## 12. Local Storage: Future Extension, Not an Initial Dependency

The initial version must operate without a local database. It can fetch historical data into memory on each run.

However, do not make data collection and feature calculation inseparable from the API. Keep a clean boundary that could later support:

- A local disk cache.
- SQLite for historical prices, calculated features, and prior run results.
- Reuse of previously downloaded data during backtests.
- Reproducible experiment records.

First measure runtime and identify the actual bottleneck. Only introduce storage if it materially improves performance or reliability.

Any future cache must track source, retrieval time, timestamp coverage, adjustment method, and freshness. Recent data should still be refreshed before a live recommendation.

---

## 13. Proposed Project Structure

Use a Python package layout. Adjust the exact number of modules pragmatically; avoid excessive abstraction before it is needed.

```text
cdns_sell_advisor/
├── pyproject.toml
├── README.md
├── config.yaml
├── src/
│   └── cdns_advisor/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       ├── config.py
│       ├── market_state.py
│       ├── data/
│       │   ├── base.py
│       │   ├── yfinance_provider.py
│       │   ├── validation.py
│       │   └── calendar.py
│       ├── features/
│       │   ├── technical.py
│       │   ├── volatility.py
│       │   └── market_context.py
│       ├── models/
│       │   ├── base.py
│       │   ├── historical_baseline.py
│       │   ├── logistic_probability.py
│       │   └── scenario_simulation.py
│       ├── strategy/
│       │   └── decision_engine.py
│       ├── backtesting/
│       │   ├── engine.py
│       │   ├── metrics.py
│       │   └── baselines.py
│       └── reports/
│           ├── console.py
│           └── charts.py
└── tests/
    ├── test_data_validation.py
    ├── test_features.py
    ├── test_models.py
    ├── test_decision_engine.py
    └── test_backtesting.py
```

This is a starting proposal, not a requirement to create every file immediately. Implement incrementally and keep the project easy to navigate.

---

## 14. Suggested Technology Stack

- **Python:** supported, stable version selected during setup.
- **pandas / NumPy:** data processing and numerical work.
- **yfinance:** candidate initial data provider, subject to validation of current capabilities.
- **scikit-learn:** simple statistical models and evaluation utilities.
- **SciPy:** statistical distributions and supporting calculations.
- **Matplotlib or Plotly:** report charts.
- **pytest:** unit and regression tests.
- **Typer or argparse:** CLI; choose one and keep the interface simple.
- **Rich:** optional, for readable terminal progress and tables.
- **PyYAML or equivalent:** configuration parsing.

Avoid unnecessary dependencies. Before implementation, verify current package compatibility and provider behavior rather than assuming that free API capabilities remain unchanged.

---

## 15. Implementation Milestones

### Milestone 1 — Project skeleton and data collection

- Set up package, configuration, CLI, and logging.
- Implement the initial provider interface.
- Fetch CDNS daily history and selected benchmark history.
- Validate timestamps, missing values, adjustment behavior, and data freshness.
- Add tests and a data-summary report.

**Acceptance criteria:** the data command can run reproducibly, reports the source and last observation, and fails clearly when data is inadequate.

### Milestone 2 — Features and analysis

- Implement initial technical indicators and rolling statistics.
- Add feature-level tests.
- Generate an exploratory report without a sell recommendation.

**Acceptance criteria:** features are deterministic, documented, and free from future-data leakage.

### Milestone 3 — Model interface and baseline

- Define the common model and prediction-result interfaces.
- Implement a historical baseline.
- Add the first simple probabilistic model only after the baseline works.
- Keep active and experimental models distinct.

**Acceptance criteria:** a new model can be added without changing the CLI or decision engine.

### Milestone 4 — Backtesting engine

- Implement historical decision simulation.
- Add baseline strategies and performance metrics.
- Enforce point-in-time data access.
- Add chronological validation and out-of-sample evaluation.

**Acceptance criteria:** the backtest is reproducible, avoids look-ahead bias, and compares the model against simple alternatives.

### Milestone 5 — Decision engine and recommendation mode

- Detect regular-session, pre-market, and post-market states.
- Select the best available data for the current state.
- Combine model outputs using a transparent decision rule.
- Produce `SELL_NOW`, `PREPARE_FOR_OPEN`, `WAIT`, or `INSUFFICIENT_DATA`.

**Acceptance criteria:** recommendation mode clearly explains its data reference time, rationale, and uncertainty, without executing trades.

### Milestone 6 — Reports and refinement

- Add charts and detailed reports.
- Measure runtime and improve only proven bottlenecks.
- Document configuration, data limitations, and how to add a model.
- Review backtest results before treating any model as approved.

**Acceptance criteria:** the program is understandable, testable, and useful as an advisory tool.

---

## 16. Development Guidelines for Codex

When implementing this project:

1. **Work incrementally.** Complete one milestone at a time, run tests, and summarize the result before moving on.
2. **Inspect current provider capabilities.** Do not assume free real-time, intraday, or extended-hours access.
3. **Do not overengineer.** No database, server, news-processing system, brokerage integration, or automated order placement in the initial version.
4. **Keep modules replaceable.** Data providers, features, models, decision logic, backtesting, and reports should have clear responsibilities.
5. **Explain the runtime flow.** Every major stage should have visible progress and useful diagnostics.
6. **Test time-sensitive logic.** Include tests for timezones, daylight saving, weekends, holidays, stale data, and market-state boundaries.
7. **Prevent look-ahead bias.** Treat this as a correctness requirement, not an optional enhancement.
8. **Separate experimental and approved models.** Never silently change the live recommendation behavior as a side effect of backtesting.
9. **Be conservative with claims.** Report uncertainty and historical performance honestly; past results do not guarantee future results.
10. **Keep a working README.** Include installation, configuration, example commands, provider limitations, tests, and known issues.
11. **Do not begin with a complex predictive model.** Establish the data pipeline, baseline, and backtesting methodology first.
12. **Do not place trades.** The application only advises; the user decides and executes manually.

### Recommended first Codex task

Start with **Milestone 1 only**: inspect the environment, create the package skeleton, configure the CLI and logging, implement the initial provider abstraction and one free historical-data provider, and add data validation tests. Do not implement forecasting or sell recommendations until the data pipeline has been validated.

---

## 17. Definition of Success

The first version is successful when it can:

- Run a recommendation with one command.
- Run a backtest with another command.
- Fetch and validate available CDNS and benchmark data from a replaceable provider.
- Clearly explain every processing stage.
- Produce an interpretable, uncertainty-aware sell recommendation.
- Compare strategies using a credible, leakage-free backtest.
- Support new models without major architectural changes.
- Operate without a local database.
- Leave a straightforward path to caching, persistent historical storage, scheduled runs, and alerts in the future.
- Never execute trades automatically.

**The priority is a transparent, testable decision-support tool—not a black-box promise to predict the exact monthly high.**
