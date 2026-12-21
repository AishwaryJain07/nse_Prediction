import csv
import io
import json
import subprocess
import re
import os
from django.core.cache import cache
from datetime import date

import numpy as np
from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from tempfile import NamedTemporaryFile
from app import daily_history, research, resolve_symbol, search_stocks
from django.views.decorators.cache import cache_page

STOCKS = {"RELIANCE.NS":"Reliance", "TCS.NS":"TCS", "INFY.NS":"Infosys (INFY)",
          "HDFCBANK.NS":"HDFC Bank", "ICICIBANK.NS":"ICICI Bank"}


def datasets():
    stocks = STOCKS.copy()
    for path in sorted((settings.BASE_DIR / 'cache' / 'history').glob('*.*y.csv')):
        stocks[path.stem] = path.stem.replace('.NS.', ' · ')
    return stocks


@require_GET
def dashboard(request):
    classic = request.GET.get("view") == "classic"
    return render(request, "classic.html" if classic else "index.html", {
        "classic": classic,
        "stocks": datasets().items(),
        "source": "Yahoo Finance historical daily prices.",
    })

def nse_directory():
    companies = cache.get('nse-equities')
    if companies is not None:
        return companies
    try:
        raw = subprocess.check_output([
            'curl.exe' if os.name == 'nt' else 'curl', '-fsS', '--max-time', '6',
            'https://archives.nseindia.com/content/equities/EQUITY_L.csv'])
        companies = {row[0].strip()+'.NS': row[1].strip()
                     for row in csv.reader(io.StringIO(raw.decode('utf-8-sig')))
                     if len(row)>2 and row[0]!='SYMBOL' and re.fullmatch(r'[A-Z0-9&-]{1,24}', row[0])}
    except (OSError, subprocess.SubprocessError, UnicodeError, csv.Error):
        companies = {}
    cache.set('nse-equities', companies, 86400 if companies else 60)
    return companies


@require_GET
@cache_page(900)
def suggestions(request):
    query = request.GET.get('q', '').strip().upper()
    if not 1 <= len(query) <= 80:
        return JsonResponse({'matches': {}})
    matches = {ticker:name for ticker,name in STOCKS.items()
               if ticker.startswith(query) or name.upper().startswith(query)}
    for ticker,name in nse_directory().items():
        if ticker.startswith(query) or name.upper().startswith(query):
            matches[ticker] = name
    if 'ACCENTURE'.startswith(query) or 'ACN'.startswith(query):
        matches['ACN'] = 'Accenture plc'
    if len(query)>=2:
        try:
            matches.update(search_stocks(query))
        except ValueError:
            if not matches:
                return JsonResponse({'matches':{}, 'offline':True}, status=503)
    ordered = sorted(matches, key=lambda ticker: (ticker not in (query,query+'.NS'), ticker not in STOCKS, ticker))
    return JsonResponse({'matches':{ticker:matches[ticker] for ticker in ordered[:40]}})


@require_POST
def fetch_dataset(request):
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict):
            raise ValueError('Enter a stock name and years.')
        years = int(str(data.get('years', 5)))
        if not 1 <= years <= 20:
            raise ValueError('Years must be between 1 and 20.')
        symbol = resolve_symbol(data.get('stock', ''))
        if isinstance(symbol, dict):
            return JsonResponse({'matches':symbol})
        rows = daily_history(symbol, years)
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(['Date', 'Open', 'Close'])
        writer.writerows(rows)
        key = f'{symbol}.{years}y'
        if len(rows) >= 320:
            folder = settings.BASE_DIR / 'cache' / 'history'
            folder.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile('w', dir=folder, delete=False, newline='') as handle:
                handle.write(stream.getvalue())
            (folder / handle.name).replace(folder / (key+'.csv'))
        return JsonResponse({'symbol':symbol, 'key':key, 'name':key.replace('.NS.', ' · '),
                             'rows':len(rows), 'csv':stream.getvalue()})
    except OSError:
        return JsonResponse({'error':'Could not save history on this server.'},status=503)
    except (TypeError, ValueError, KeyError, json.JSONDecodeError) as exc:
        return JsonResponse({'error': str(exc) or 'Enter a stock name and years.'}, status=400)


@require_POST
def analyze(request):
    if request.content_type != "application/json":
        return JsonResponse({"error":"Expected JSON."}, status=415)
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict):
            raise ValueError
        if data.get("csv"):
            contents = data["csv"].lstrip("\ufeff")
            meta = {"status":"Uploaded CSV"}
        elif isinstance(data.get("symbol"), str):
            # Older dashboard tabs uppercase the year suffix when submitting.
            available = {key.casefold(): key for key in datasets()}
            key = available.get(data["symbol"].casefold())
            if key is None:
                return JsonResponse({"error":"Unknown stock."}, status=400)
            folder = 'data' if key in STOCKS else 'cache/history'
            path = settings.BASE_DIR / folder / (key + ".csv")
            try:
                contents = path.read_text(encoding="utf-8")
            except OSError:
                return JsonResponse({"error":"History unavailable. Select another stock or import CSV."}, status=503)
            meta = {"status":"Yahoo Finance historical prices"}
        else:
            return JsonResponse({"error":"Unknown stock."}, status=400)
        rows = []
        for row in csv.DictReader(io.StringIO(contents)):
            if len(rows) >= 10000:
                raise ValueError
            rows.append((date.fromisoformat(row["Date"]).isoformat(),
                         float(row["Open"]), float(row["Close"])))
        results = research(rows, float(data["bps"]))
        usd = not data.get("csv") and key not in STOCKS and '.NS.' not in key
        meta['currency'] = 'USD' if usd else 'INR'
        if usd:
            for strategy in ('rule','ml','hold','band'):
                for trade in results['study'][strategy]['log']:
                    for field in ('whyBuy','whySell'):
                        trade[field] = trade[field].replace('₹', '$')
        return JsonResponse({**meta, **results}, json_dumps_params={"allow_nan":False})
    except RequestDataTooBig:
        return JsonResponse({"error":"Request must be under 4 MB."}, status=413)
    except (TypeError, KeyError, ValueError, AttributeError, csv.Error, OverflowError, np.linalg.LinAlgError):
        return JsonResponse({"error":"Check ticker, costs (0–100 bps) and 320–10,000 unique Date, Open, Close rows with positive prices."}, status=400)
