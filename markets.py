"""A timestamped tape. An unavailable quote keeps its own previous timestamp."""

import json
from datetime import datetime, timezone
from urllib.parse import quote
from zoneinfo import ZoneInfo
from news import fetch

# Label, market symbol, unit, decimals.
QUOTES = {
    "S&P 500": ("^GSPC", "points", 2),
    "Nasdaq": ("^IXIC", "points", 2),
    "Chips": ("^SOX", "points", 2),
    "VIX": ("^VIX", "points", 2),
    "US 10Y": ("^TNX", "%", 3),
    "Brent": ("BZ=F", "USD/bbl", 2),
    "Gold": ("GC=F", "USD/oz", 2),
    "Bitcoin": ("BTC-USD", "USD", 0),
    "Nifty 50": ("^NSEI", "points", 2),
    "USD/INR": ("INR=X", "INR", 2),
    "WTI": ("CL=F", "USD/bbl", 2),
    "Copper": ("HG=F", "USD/lb", 3),
    "USD/CNY": ("CNY=X", "CNY", 4),
    "Nvidia": ("NVDA", "USD", 2),
    "Carnival": ("CCL", "USD", 2),
    "Royal Caribbean": ("RCL", "USD", 2),
    "Norwegian": ("NCLH", "USD", 2),
    "Freight": ("SEA", "USD", 2),
    "DXY": ("DX-Y.NYB", "points", 2),
}


def history(name):
    symbol, unit, digits = QUOTES[name]
    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/"
        + quote(symbol, safe="")
        + "?range=3mo&interval=1d"
    )
    data = json.loads(fetch(url))["chart"]["result"][0]
    meta = data["meta"]
    if meta["symbol"] != symbol:
        raise ValueError("Instrument mismatch")
    zone = ZoneInfo(meta["exchangeTimezoneName"])
    if symbol.endswith("=F") or symbol == "BTC-USD":
        zone = timezone.utc
    rows = {}
    for t, v in zip(
        data["timestamp"], data["indicators"]["quote"][0]["close"], strict=True
    ):
        if v is not None and v > 0:
            day = datetime.fromtimestamp(t, zone).date().isoformat()
            rows[day] = round(v, digits)
    stamp = datetime.fromtimestamp(meta["regularMarketTime"], timezone.utc)
    # Replace the current day with the last reported quote, preserving the previous session.
    day = stamp.astimezone(zone).date().isoformat()
    rows[day] = round(meta["regularMarketPrice"], digits)
    if len(rows) < 31:
        raise ValueError("Insufficient series")
    return dict(
        rows=dict(sorted(rows.items())[-60:]),
        stamp=stamp.isoformat(),
        unit=unit,
        digits=digits,
        label=meta.get("shortName", name),
        url="https://finance.yahoo.com/quote/" + quote(symbol, safe="") + "/",
    )


def values(asset):
    return list(asset["rows"].values())


def change(asset, period=1):
    v = values(asset)
    return (v[-1] / v[-1 - period] - 1) * 100


def price(asset, short=False):
    value = values(asset)[-1]
    precision = asset["digits"]
    if short and value >= 1000:
        precision = 0
    return f"{value:,.{precision}f}" + ("%" if asset["unit"] == "%" else "")
