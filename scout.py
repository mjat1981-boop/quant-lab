import csv
import json
import os
import subprocess
import sys
import time
import urllib.request

import config

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
TRADES = os.path.join(DATA, "paper_trades.csv")
STOP = os.path.join(DATA, "STOP")


def fetch_klines(symbol, limit=600):
    url = ("https://api.binance.com/api/v3/klines?symbol=%s&interval=5m&limit=%d"
           % (symbol, limit))
    with urllib.request.urlopen(url, timeout=15) as r:
        return json.loads(r.read())


def last_close_from_history(symbol):
    hist = os.path.join(DATA, "history_%s.csv" % symbol)
    if not os.path.exists(hist):
        return None
    with open(hist) as f:
        rows = list(csv.reader(f))
    if len(rows) < 2:
        return None
    return float(rows[-1][4])


def ema(values, period):
    k = 2.0 / (period + 1)
    e = values[0]
    for v in values[1:]:
        e = v * k + e * (1 - k)
    return e


def rsi(closes, period=14):
    gains = losses = 0.0
    for i in range(len(closes) - period, len(closes)):
        d = closes[i] - closes[i - 1]
        if d > 0:
            gains += d
        else:
            losses -= d
    if losses == 0:
        return 100.0
    rs = (gains / period) / (losses / period)
    return 100.0 - 100.0 / (1.0 + rs)


def append_history(symbol, klines):
    hist = os.path.join(DATA, "history_%s.csv" % symbol)
    seen = set()
    if os.path.exists(hist):
        with open(hist) as f:
            seen = {line.split(",")[0] for line in f.readlines()[1:]}
    with open(hist, "a") as f:
        if not seen:
            f.write("ts,open,high,low,close,volume\n")
        for k in klines:
            if str(k[0]) not in seen:
                f.write("%s,%s,%s,%s,%s,%s\n" % (k[0], k[1], k[2], k[3], k[4], k[5]))


def mark_open_trades(symbol, price, cfg):
    if not os.path.exists(TRADES):
        return
    with open(TRADES) as f:
        rows = list(csv.reader(f))
    if len(rows) < 2:
        return
    changed = False
    realized = 0.0
    for row in rows[1:]:
        if len(row) >= 12 and row[3] == symbol and row[7] == "open":
            entry, side, stake = float(row[1]), row[2], float(row[9])
            if side == "long" and price >= entry * cfg["mark_win"]:
                row[7], row[8] = "win", str(price)
            elif side == "long" and price <= entry * cfg["mark_loss"]:
                row[7], row[8] = "loss", str(price)
            if row[7] in ("win", "loss"):
                row[11] = str(round((float(row[8]) - entry) / entry * stake, 2))
                realized += float(row[11])
                changed = True
    if changed:
        with open(TRADES, "w", newline="") as f:
            csv.writer(f).writerows(rows)
        bal_file = os.path.join(DATA, "balance.json")
        bal = cfg["start_balance"]
        if os.path.exists(bal_file):
            with open(bal_file) as f:
                bal = json.load(f).get("balance", cfg["start_balance"])
        with open(bal_file, "w") as f:
            json.dump({"balance": round(bal + realized, 2)}, f)
        subprocess.run([sys.executable, os.path.join(BASE, "risk.py"), "close"], check=False)


def scan_symbol(symbol, cfg):
    market = os.path.join(DATA, "market_%s.json" % symbol)
    try:
        klines = fetch_klines(symbol)
        closes = [float(k[4]) for k in klines]
        price = closes[-1]
        source = "live"
    except Exception as e:
        price = last_close_from_history(symbol)
        if price is None:
            print("WARN %s: fetch failed and no history (%s)" % (symbol, e))
            return
        closes = None
        source = "offline"
    snapshot = {"ts": int(time.time()), "symbol": symbol, "price": price, "source": source}
    if closes is not None:
        snapshot.update({
            "rsi14": round(rsi(closes), 2),
            "ema9": round(ema(closes, 9), 2),
            "ema21": round(ema(closes, 21), 2),
        })
        append_history(symbol, klines)
    prev_rsi = None
    if os.path.exists(market):
        with open(market) as f:
            prev_rsi = json.load(f).get("rsi14")
    with open(market, "w") as f:
        json.dump(snapshot, f, indent=2)
    mark_open_trades(symbol, price, cfg)
    if (closes is not None and prev_rsi is not None
            and abs(snapshot["rsi14"] - prev_rsi) > cfg["rsi_trigger"]):
        subprocess.run([sys.executable, os.path.join(BASE, "quant.py"), symbol], check=False)


def main():
    if os.path.exists(STOP):
        return
    cfg = config.load()
    for symbol in cfg["symbols"]:
        scan_symbol(symbol, cfg)


if __name__ == "__main__":
    main()
