"""Print the strategy comparison using the same engine as the dashboard."""
import sys
from app import market, research

if __name__ == '__main__':
    print('Ticker         Rule       ML     Hold     Band     Kept    Beat random     Window')
    for ticker in ('HDFCBANK', 'ICICIBANK', 'INFY', 'RELIANCE', 'TCS'):
        try:
            rows, meta = market(ticker+'.NS', offline='--refresh' not in sys.argv)
            s = research(rows, 5)['study']
            beat = f"{s['random']['beat']:.1%}" if s['random'] else 'N/A'
            print(f"{ticker:10} {s['rule']['total']:8.2%} {s['ml']['total']:8.2%} "
                  f"{s['hold']['total']:8.2%} {s['band']['total']:8.2%}  {s['ml']['trades']:3}/{s['rule']['trades']:<4} "
                  f"{beat:>9}       {s['series'][0][0]} to {rows[-1][0]} | {meta['status']}")
        except (OSError, ValueError) as exc:
            print(ticker, exc)

