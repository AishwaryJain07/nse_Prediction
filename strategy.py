"""Fixed, paired experiment on daily opens and closes. No order placement."""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

LOOKBACK = 50
HOLD = 5
FIRST = LOOKBACK - 1 + 252 + HOLD - 1


def score(features, outcomes, index):
    """At signal close t, the last observable label is for signal t-5."""
    n = index - HOLD + 1
    train, target = features[:n], outcomes[:n]
    center, scale = train.mean(0), train.std(0).clip(1e-8)
    z = (train - center) / scale
    weights = np.linalg.solve(z.T @ z + 100 * np.eye(z.shape[1]), z.T @ (target - target.mean()))
    return float(
        target.mean() + ((features[index] - center) / scale) @ weights)


def metrics(curve, returns, invested_days=None):
    days = curve[1:] / curve[:-1] - 1
    if invested_days is None:
        invested_days = len(returns)*HOLD
    vol = days.std(ddof=1)
    return dict(total=curve[-1]-1, drawdown=(curve/np.maximum.accumulate(curve)-1).min(),
                sharpe=days.mean()/vol*np.sqrt(252) if vol>1e-12 else None,
                trades=len(returns), win=float(np.mean(np.array(returns)>0)) if returns else None,
                avg=float(np.mean(returns)) if returns else None,
                exposure=invested_days/len(days))


def trade_log(orders, fee):
    """Reinvest the same ₹100 portfolio as the chart, with fractional shares."""
    balance = 100.0
    records = []
    for order in orders:
        shares = balance / (order['buy'] * (1 + fee))
        fees = shares * (order['buy'] + order['sell']) * fee
        pnl = balance * order['net']
        records.append(dict(order, before=balance, after=balance+pnl, pnl=pnl,
                            quantity=shares, fees=fees))
        balance += pnl
    return records


def with_trades(stats, orders, fee):
    return dict(stats, log=trade_log(orders, fee))


def band_rebound(op, close, fee, dates=None):
    """Use completed 20-session bands and fill at the following open."""
    windows = sliding_window_view(close, 20)[FIRST-19:-1]
    mean = windows.mean(axis=1)
    lower = mean - 2 * windows.std(axis=1)
    curve = np.ones(len(close) - FIRST)
    cash, shares = 1.0, 0.0
    if dates is None:
        dates = range(len(close))
    orders = []
    invested = 0
    for offset, (mid, floor) in enumerate(zip(mean, lower), start=1):
        day = FIRST + offset
        previous = close[day-1]
        if shares and previous >= mid:
            proceeds = shares * op[day] * (1-fee)
            orders.append(dict(position, exit=dates[day], sell=op[day], fill='Open',
                               net=proceeds/cash-1,
                               whySell=f"On {dates[day-1]}, the close of ₹{previous:,.2f} reached "
                                       f"or exceeded the 20-session average of ₹{mid:,.2f}. "
                                       "Sold at the next open."))
            cash, shares = proceeds, 0.0
        elif not shares and previous < floor:
            shares = cash / (op[day] * (1+fee))
            position = dict(signal=dates[day-1], entry=dates[day], buy=op[day],
                            whyBuy=f"On {dates[day-1]}, the close of ₹{previous:,.2f} was below "
                                   f"the lower Bollinger Band of ₹{floor:,.2f} "
                                   f"(20-session average ₹{mid:,.2f} minus twice the standard "
                                   f"deviation of ₹{(mid-floor)/2:,.2f}). Bought at the next open.")
        if shares:
            invested += 1
            curve[offset] = shares * close[day]
        else:
            curve[offset] = cash
    if shares:
        # Settle any remaining shares at the end of the common test period.
        curve[-1] *= 1-fee
        orders.append(dict(position, exit=dates[-1], sell=close[-1], fill='Close',
                           net=curve[-1]/cash-1,
                           whySell="The backtest ended before a regular exit could be filled. "
                                   "Sold at the last available close."))
    stats = metrics(curve, [o['net'] for o in orders], invested)
    return curve, with_trades(stats, orders, fee)


def experiment(dates, op, close, bps):
    fee = bps / 10000
    hurdle = (1+fee)/(1-fee)-1
    t = np.arange(LOOKBACK-1, len(close))
    ma = sliding_window_view(close, LOOKBACK).mean(1)
    trend = close[t]/ma-1
    dip = close[t]/close[t-3]-1
    volatility = sliding_window_view(np.diff(np.log(close)),20).std(1)
    x = np.column_stack([trend, dip, close[t]/close[t-20]-1,
                         close[t]/op[t]-1, volatility[t-20], trend*dip])
    signals = t[:-HOLD]
    y = close[signals+HOLD]/op[signals+1]-1
    curves = np.ones((2,len(close)))
    orders = []
    available = FIRST
    for day in range(FIRST,len(close)-HOLD):
        j = day - LOOKBACK + 1
        if day < available or trend[j]<=0 or dip[j]>=0:
            continue
        forecast = score(x,y,j)
        keep = forecast > hurdle
        entry, end = day+1, day+HOLD
        # Both variants reserve the same window even if the model abstains.
        available = end
        marks = close[entry:end+1] / (op[entry]*(1+fee))
        marks[-1] *= 1-fee
        for curve in curves[:2 if keep else 1]:
            curve[entry:end+1] = curve[day]*marks
            curve[end+1:] = curve[end]
        orders.append(dict(signal=dates[day],entry=dates[entry],exit=dates[end],
                           buy=op[entry],sell=close[end],forecast=forecast,
                           fill='Close',
                           whyBuy=f"On {dates[day]}, the close of ₹{close[day]:,.2f} was above "
                                  f"the 50-session average of ₹{ma[j]:,.2f} but below "
                                  f"₹{close[day-3]:,.2f}, the close three sessions earlier. "
                                  "Bought at the next open.",
                           whySell="Sold at the fifth session’s close, counting the entry day "
                                   "as day one. The holding period is fixed regardless of price.",
                           kept=keep,net=marks[-1]-1))
    returns = [trade['net'] for trade in orders]
    kept = [trade['net'] for trade in orders if trade['kept']]
    rule, ml = curves[:,FIRST:]
    hold = np.r_[1,close[FIRST+1:]/(op[FIRST+1]*(1+fee))]
    hold[-1] *= 1-fee
    hold_order = dict(signal=None, entry=dates[FIRST+1], exit=dates[-1],
                      buy=op[FIRST+1], sell=close[-1], fill='Close', net=hold[-1]-1,
                      whyBuy="Bought at the first test session’s open to track the stock "
                             "for the entire period. No price signal was required.",
                      whySell="Held throughout the test and sold at the final close.")
    accepted = [dict(o, whyBuy=o['whyBuy']+
                     f" ML predicted {o['forecast']:+.4%} over five sessions, "
                     f"above the {hurdle:.4%} needed to cover both fees.")
                for o in orders if o['kept']]
    band, band_stats = band_rebound(op, close, fee, dates)
    random = None
    if 0 < len(kept) < len(orders):
        rng = np.random.default_rng(42)
        pool = np.array(returns)
        sims = np.array([(1+rng.choice(pool,len(kept),replace=False)).prod()-1 for _ in range(1000)])
        random = dict(median=np.median(sims), beat=float(np.mean(sims < ml[-1]-1-1e-12)),
                      low=np.quantile(sims,.05), high=np.quantile(sims,.95))
    return dict(rule=with_trades(metrics(rule,returns), orders, fee),
                ml=with_trades(metrics(ml,kept), accepted, fee),
                hold=with_trades(metrics(hold,[hold[-1]-1],len(hold)-1), [hold_order], fee),
                band=band_stats, bps=bps,
                random=random, orders=orders, hurdle=hurdle,
                series=list(zip(dates[FIRST:],rule,ml,hold,band)))
