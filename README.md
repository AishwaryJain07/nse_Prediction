# AlphaLens

Use Python 3.12. Run `python -m venv .venv` and `.venv\Scripts\python.exe -m pip install -r requirements.txt` on Windows. Double-click Start.cmd to open the Django app. Stop with Ctrl+C. In an activated environment run `python manage.py test` or `python manage.py runserver`.

Render can use render.yaml with Gunicorn. No database or migrations are required. Supply SECRET_KEY and RENDER_EXTERNAL_HOSTNAME when configuring manually. The saved Yahoo snapshots in cache/ stay out of Git. Django reads five historical Yahoo Finance snapshots through 2026-12-15 from data/ (Date, Open, Close). CSV uploads are also supported. Uploaded data goes to the running server for processing in memory. Only upload data you are allowed to share with that server.

## Strategy lab · 17 December 2026

Can a model identify which pullbacks in rising stocks will recover? The rule requires a close above the 50-session simple average and below the close three sessions earlier. Enter at the next available open and exit at the fifth session's close. Ignore overlapping signals and incomplete windows. Use the same windows when the model skips a trade.

At each signal, refit ridge regression with penalty 100 on all available five-session examples for that ticker, including non-signals. Only exits through the signal close are known. Standardize using the training set. Inputs are distance from the 50-session mean, 3- and 20-session returns, intraday return, 20-session log-return volatility and the product of trend distance and three-session return. Keep a setup only when forecast gross return exceeds (1 + fee) / (1 - fee) minus one.

### Cumulative results for 8 March 2023 to 15 December 2026

Five basis points per side for all three approaches. The first date is the starting valuation. Buy and hold enters at the following open. Last column shows the share of 1,000 random subsets of the same trade count beaten by the filter. The draw uses seed 42 and samples without replacement within each subset.

| Stock | Rule | Rule + ML | Hold | Kept | Random subsets beaten |
|---|---:|---:|---:|---:|---:|
| HDFC Bank | -4.41% | +6.60% | +7.16% | 32/62 | 80.4% |
| ICICI Bank | +4.73% | -5.95% | +92.09% | 48/80 | 16.3% |
| Infosys | +21.18% | +12.13% | -22.21% | 33/68 | 53.6% |
| Reliance | -13.41% | -7.96% | +13.88% | 20/60 | 32.7% |
| TCS | +12.30% | +2.61% | -22.38% | 7/60 | 55.5% |

The model improved the rule on two stocks. On Reliance the loss narrowed, yet the average net trade fell from -0.21% to -0.39%. Reducing exposure can reduce losses even with weak selection. Random subsets do not preserve market regimes, and the five stocks were already examined in earlier work. Treat these results as exploratory. A follow-up test should freeze the rules and evaluate an untouched sample.

Run python compare.py for saved snapshots. Only an explicit python compare.py --refresh requests fresh data. The two tabs use different horizons and test periods. Compare approaches within each tab.

## One-day forecast


Yahoo Finance chart endpoint, five-year daily series through 15 December 2026. The 16 December quote had no matching completed bar. Values below are cumulative test returns and forecast mean absolute errors in INR. Reruns use a rolling window and may differ.

| NSE | Ridge MAE | Previous close MAE | Strategy | Hold |
|---|---:|---:|---:|---:|
| RELIANCE |12.84|12.79|4.74%|11.29%|
| INFY |17.47|17.37|-4.81%|-24.67%|
| TCS |33.64|33.52|-4.12%|-22.42%|
| HDFCBANK |7.66|7.56|-26.75%|6.79%|
| ICICIBANK |10.60|10.58|30.20%|91.78%|

The previous close won on all five. The intraday strategy lost less on two declining stocks. Exposure differs, so this alone cannot establish predictive skill.

## Design

Two ridge outputs predict next close-to-close and next open-to-close returns. Features use only data through the signal close. Standardization and fitting use expanding training windows with a fixed penalty of 100. Each block has up to 21 predictions. The latest estimate refits on all known labels. CSV export starts with a baseline row before the first test trade.

Five basis points per side is a hypothetical combined cost. Full capital enters at the next open and exits at close when predicted intraday return clears round-trip costs. Fractional units, perfect fills, no taxes or dividends. Corporate actions and missing sessions need independent checks. This convenience sample cannot establish market-wide results.

Free unofficial Yahoo Finance endpoint for personal research. Availability and latency vary. Do not commit cached data. Check provider terms before sharing or deploying. No broker connection.


