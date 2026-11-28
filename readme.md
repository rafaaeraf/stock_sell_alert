# CDNS Monthly Sell Advisor

A transparent, advisory-only tool for evaluating potential CDNS share-sale opportunities. It does not place trades.

## Current scope: data, analysis, models, and research backtests

The application fetches and validates daily CDNS, S&P 500 (`^GSPC`), and SOXX history; calculates point-in-time-safe features; produces model diagnostics; runs calendar-month research backtests, and produces advisory recommendations. It does not place trades.

```powershell
python -m pip install -e ".[dev]"
python -m cdns_advisor data
python -m cdns_advisor analyze
python -m cdns_advisor models
python -m cdns_advisor backtest --segment test  # one compulsory sale per completed calendar month
python -m cdns_advisor simulate  # point-in-time replay of the last 36 completed months
python -m cdns_advisor recommend
python -m pytest
```

The default backtest uses non-overlapping, completed calendar months: each strategy must make exactly one sale per month, either earlier when its rule calls for it or forcibly on the final trading session. It refits models without future information and uses later prices only for scoring. It compares models with immediate sale, the tenth trading session, month-end sale, and threshold-or-month-end baselines. The optional `--backtest-mode rolling` is diagnostic only; it is not a simulation of a monthly obligation. Drawdown ends at the actual sale. Results are broken down by chronological segment, year, and decision-time S&P 500 regime.

`config.yaml` explicitly separates active from experimental models. Results are research evidence only; the experimental model cannot silently become active. `yfinance` is an unofficial Yahoo Finance interface and is used only for daily historical data at this stage.

The `recommend` command is advisory only. It detects NASDAQ regular, pre-market, after-hours, closed, holiday, and early-close states using America/New_York. It uses all models configured as active. Active models pass standardized expected-return and probability evidence into a model-neutral ensemble decision engine, so models can be added without changing decision-engine code. During regular and pre-market sessions it requires a fresh provider-supplied intraday observation and explicitly warns that provider delay is unknown. During after-hours, if that observation is unavailable or stale, it falls back to the validated official daily close and labels it as non-live. When closed it uses the latest official daily close. It may return `SELL_NOW`, `PREPARE_FOR_OPEN`, `WAIT`, or `INSUFFICIENT_DATA`; it never sends or prepares an order.

No broker connection, local database, or automated trading is included.
## Model evaluation status

The approved active models are `historical_baseline`, `ridge_return`, `logistic_probability`, and `nearest_neighbor_scenarios`. They provide standardized expected-return, positive-return-probability, and 10th/50th/90th scenario outputs, and are included in `python -m cdns_advisor models` and backtests.

The models have different return and drawdown profiles in the monthly simulation. They are all explicitly configured as active at the user's direction; recommendation mode combines all active models only.
## Recommendation notifications

`recommend` always writes the final recommendation state and timestamp to `recommendation_history.jsonl` in the current directory by default. This durable local history prevents duplicate monthly sale notifications. Use `--history-path PATH` to store it elsewhere.

```powershell
python -m cdns_advisor recommend                                # default: stdout + history only
python -m cdns_advisor recommend --notification-mode notify      # daily report to always list; sale events to sell list
python -m cdns_advisor recommend --notification-mode always      # test-deliver to both lists
```

`notify` sends every report to `recipients_always.txt`. It also sends monthly sale events to `recipients_sell.txt`: the first `SELL_NOW` or `PREPARE_FOR_OPEN` of the month, or the forced reminder after the final NASDAQ close if neither occurred. `always` test-delivers to the union of both lists. Addresses appearing in both lists receive one message, not duplicates. E-mail bodies are the recommendation command's captured stdout.

`recipients_always.txt` and `recipients_sell.txt` both initially contain `rafaaeraf@gmail.com`; add one address per line. Use `--always-recipients-path PATH` and `--sell-recipients-path PATH` to override them. The older `recipients.txt` file is no longer used. SMTP credentials stay outside the repository. Before using either e-mail mode, set `CDNS_SMTP_HOST`, `CDNS_SMTP_FROM` (or `CDNS_SMTP_USERNAME`), and normally `CDNS_SMTP_USERNAME` plus `CDNS_SMTP_PASSWORD`. Optional settings are `CDNS_SMTP_PORT` (default `587`) and `CDNS_SMTP_USE_SSL=true` for SSL SMTP.
## GitHub Actions daily run

[`.github/workflows/daily-recommendation.yml`](.github/workflows/daily-recommendation.yml) runs Monday through Friday at 15:00 UTC. That is 11:00 US Eastern during daylight saving time and 10:00 US Eastern otherwise, so it runs during the regular market session. Holidays are harmless: the program detects the closed market.

The GitHub runner is temporary, so the workflow commits `.github/state/recommendation_history.jsonl` after each run. This preserves the monthly notification history and uses a workflow concurrency lock to prevent duplicate simultaneous runs.

Until SMTP is configured, the workflow uses `default` mode: it produces the recommendation and persists history but sends no e-mail. To enable `notify`, add these repository Actions Secrets in **Settings > Secrets and variables > Actions**: `CDNS_SMTP_HOST`, `CDNS_SMTP_PASSWORD`, and either `CDNS_SMTP_USERNAME` or `CDNS_SMTP_FROM`. Optional secrets are `CDNS_SMTP_PORT` and `CDNS_SMTP_USE_SSL`. The workflow automatically switches to `notify` only when the required secrets exist.
