import json, re, subprocess, time
from datetime import datetime, timezone, timedelta

from pathlib import Path
import numpy as np
from strategy import experiment

IST = timezone(timedelta(hours=5, minutes=30))
def local(t):
    return datetime.fromtimestamp(t, IST)

def market(symbol, offline=True):
    if not re.fullmatch(r'[A-Z0-9&-]{1,24}\.NS', symbol):
        raise ValueError("Use an NSE symbol ending in .NS")
    path = Path(__file__).parent / 'cache' / (symbol+'.json')
    path.parent.mkdir(exist_ok=True)
    status = 'Cached within 60 seconds'
    if offline and not path.is_file():
        raise ValueError('No saved history for this ticker. Import a CSV.')
    if offline:
        status = 'Saved snapshot'
    elif not path.exists() or time.time()-path.stat().st_mtime >= 60:
        try:
            url = 'https://query1.finance.yahoo.com/v8/finance/chart/'+symbol.replace('&','%26')+'?range=5y&interval=1d'
            raw = subprocess.check_output(['curl.exe' if __import__('os').name=='nt' else 'curl','-fsS','--max-time','12','-A','Mozilla/5.0',url])
            data = json.loads(raw)['chart']['result'][0]
            assert data['meta']['symbol']==symbol and len(data['timestamp'])>300
            path.write_bytes(raw)
            status = 'Fetched from Yahoo Finance'
        except Exception:
            if not path.exists():
                raise ValueError('Feed unavailable. Check symbol or import a CSV.')
            status = 'OFFLINE · Last saved snapshot'
    r = json.loads(path.read_bytes())['chart']['result'][0]
    m = r['meta']
    q = r['indicators']['quote'][0]
    rows = []
    now = datetime.now(IST)
    for t,o,c in zip(r['timestamp'],q['open'],q['close']):
        day = local(t).date()
        if day < now.date() or (day==now.date() and now.hour>=16):
            if o and c:
                rows.append((day.isoformat(),o,c))
    tick = local(m['regularMarketTime'])
    return rows, dict(status=status, price=m['regularMarketPrice'], stamp=tick.strftime('%d %b %Y %H:%M IST'),
                      gap=tick.date().isoformat()>rows[-1][0])

def research(rows,bps):
    if not 0<=bps<=100 or not 320<=len(rows)<=10000:
        raise ValueError('Provide 320–10,000 daily rows and costs of 0–100 bps per side.')
    dates,op,cl = zip(*sorted(rows))
    if len(set(dates))!=len(dates):
        raise ValueError('Duplicate dates')
    o,c = np.array([op,cl],float)
    if not np.isfinite([o,c]).all() or min(o.min(),c.min())<=0:
        raise ValueError('Prices must be finite and positive.')
    # Feature row t is available after close t. Targets end at t+1.
    i = np.arange(20,len(c))
    ret = c[1:]/c[:-1]-1
    x = np.column_stack([c[i]/c[i-k]-1 for k in (1,5,10,20)]+
        [c[i]/o[i]-1, np.lib.stride_tricks.sliding_window_view(ret,20).std(axis=1)])
    y = np.column_stack((ret[20:],c[21:]/o[21:]-1))
    def predict(n,end):
        train = x[:n]
        scale = train.std(0).clip(1e-8)
        z = (train-train.mean(0))/scale
        w = np.linalg.solve(z.T@z+100*np.eye(z.shape[1]),z.T@y[:n])
        return y[:n].mean(0)+(x[n:end]-train.mean(0))/scale@w
    start = 252
    pred = np.vstack([predict(j,min(j+21,len(y))) for j in range(start,len(y),21)])
    latest = predict(len(y),len(x))[0]
    actual = y[start:]
    fee = bps/10000
    take = pred[:,1] > (1+fee)/(1-fee)-1
    pnl = np.where(take,(1+actual[:,1])*(1-fee)/(1+fee)-1,0)
    equity = np.r_[1,np.cumprod(1+pnl)]
    base = c[20+start:]/c[20+start]
    error = np.abs(pred[:,0]-actual[:,0])*c[20+start:-1]
    return dict(study=experiment(dates,o,c,bps),day=dates[-1],close=c[-1],forecast=c[-1]*(1+latest[0]),intraday=latest[1],
        mae=error.mean(),naive=np.abs(np.diff(c[20+start:])).mean(),trades=int(take.sum()),
        drawdown=(equity/np.maximum.accumulate(equity)-1).min(),
        series=list(zip(dates[20+start:],equity,base,c[20+start:], [None]+list(c[20+start:-1]*(1+pred[:,0])),[None]+list(map(int,take)))))
