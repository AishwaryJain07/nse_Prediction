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

from app import research

STOCKS = {"RELIANCE.NS":"Reliance", "TCS.NS":"TCS", "INFY.NS":"Infosys (INFY)",
          "HDFCBANK.NS":"HDFC Bank", "ICICIBANK.NS":"ICICI Bank"}


@require_GET
def dashboard(request):
    classic = request.GET.get("view") == "classic"
    return render(request, "classic.html" if classic else "index.html", {
        "classic": classic,
        "stocks": STOCKS.items(),
        "source": "Yahoo Finance historical daily prices.",
    })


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
        elif data["symbol"] in STOCKS:
            path = settings.BASE_DIR / "data" / (data["symbol"] + ".csv")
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
        return JsonResponse({**meta, **results}, json_dumps_params={"allow_nan":False})
    except RequestDataTooBig:
        return JsonResponse({"error":"Request must be under 4 MB."}, status=413)
    except (TypeError, KeyError, ValueError, AttributeError, csv.Error, OverflowError, np.linalg.LinAlgError):
        return JsonResponse({"error":"Check ticker, costs (0–100 bps) and 320–10,000 unique Date, Open, Close rows with positive prices."}, status=400)
