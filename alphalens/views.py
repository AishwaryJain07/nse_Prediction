import csv
import io
import json
from datetime import date

import numpy as np
from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from app import market, research

STOCKS = {"RELIANCE.NS":"Reliance", "TCS.NS":"TCS", "INFY.NS":"Infosys (INFY)",
          "HDFCBANK.NS":"HDFC Bank", "ICICIBANK.NS":"ICICI Bank"}


@require_GET
def dashboard(request):
    stocks = [(key, name) for key, name in STOCKS.items()
              if (settings.BASE_DIR / "cache" / (key + ".json")).is_file()]
    return render(request, "index.html", {
        "stocks": stocks or [("DEMO", "Synthetic demo")],
        "source": "Saved Yahoo Finance snapshots." if stocks else "Synthetic demo prices. No actual stock history included.",
    })


def demo_rows():
    rng = np.random.default_rng(42)
    days = np.busday_offset("2022-01-03", np.arange(800))
    close = 100 * np.exp(rng.normal(0, .015, len(days)).cumsum())
    opening = np.r_[100, close[:-1]] * np.exp(rng.normal(0, .005, len(days)))
    return list(zip(days.astype(str).tolist(), opening, close))


@require_POST
def analyze(request):
    if request.content_type != "application/json":
        return JsonResponse({"error":"Expected JSON."}, status=415)
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict):
            raise ValueError
        if data.get("csv"):
            table = csv.DictReader(io.StringIO(data["csv"].lstrip("\ufeff")))
            rows = []
            for row in table:
                if len(rows) >= 10000:
                    raise ValueError
                rows.append((date.fromisoformat(row["Date"]).isoformat(),
                             float(row["Open"]), float(row["Close"])))
            meta = {"status":"Uploaded CSV"}
        elif data["symbol"] == "DEMO":
            rows, meta = demo_rows(), {"status":"Synthetic demo · simulated prices"}
        elif data["symbol"] in STOCKS:
            rows, meta = market(data["symbol"], offline=True)
        else:
            return JsonResponse({"error":"Unknown stock."}, status=400)
        results = research(rows, float(data["bps"]))
        return JsonResponse({**meta, **results}, json_dumps_params={"allow_nan":False})
    except RequestDataTooBig:
        return JsonResponse({"error":"Request must be under 4 MB."}, status=413)
    except (TypeError, KeyError, ValueError, AttributeError, csv.Error, OverflowError, np.linalg.LinAlgError):
        return JsonResponse({"error":"Check ticker, costs (0–100 bps) and 320–10,000 unique Date, Open, Close rows with positive prices."}, status=400)
