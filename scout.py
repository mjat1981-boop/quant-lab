import csv
import json
import os
import subprocess
import sys
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
MARKET = os.path.join(DATA, "market.json")
HISTORY = os.path.join(DATA, "history.csv")
TRADES = os.path.join(DATA, "paper_trades.csv")
STOP = os.path.join(DATA, "STOP")
START_BALANCE = 10000.0


def fetch_klines(limit=600):
    url = "https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=5m&limit=%d" % limit
    with urllib.request.urlopen(url, timeout=15) as r:
        return json.loads(r.read())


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


def append_history(klines):
    seen = set()
    if os.path.exists(HISTORY):
        with open(HISTORY) as f:
            seen = {line.split(",")[0] for line in f.readlines()[1:]}
    with open(HISTORY, "a") as f:
        if not seen:
            f.write("ts,open,high,low,close,volume\n")
        for k in klines:
            if str(k[0]) not in seen:
                f.write("%s,%s,%s,%s,%s,%s\n" % (k[0], k[1], k[2], k[3], k[4], k[5]))


def mark_open_trades(price, now):
    if not os.path.exists(TRADES):
        return
    with open(TRADES) as f:
        rows = list(csv.reader(f))
    if len(rows) < 2:
        return
    changed = False
    realized = 0.0
    for row in rows[1:]:
        if len(row) >= 11 and row[6] == "open":
            entry, side, stake = float(row[1]), row[2], float(row[8])
            if side == "long" and price >= entry * 1.02:
                row[6], row[7] = "win", str(price)
            elif side == "long" and price <= entry * 0.99:
                row[6], row[7] = "loss", str(price)
            if row[6] in ("win", "loss"):
                row[10] = str(round((float(row[7]) - entry) / entry * stake, 2))
                realized += float(row[10])
                changed = True
    if changed:
        with open(TRADES, "w", newline="") as f:
            csv.writer(f).writerows(rows)
        bal_file = os.path.join(DATA, "balance.json")
        bal = START_BALANCE
        if os.path.exists(bal_file):
            with open(bal_file) as f:
                bal = json.load(f).get("balance", START_BALANCE)
        with open(bal_file, "w") as f:
            json.dump({"balance": round(bal + realized, 2)}, f)
        subprocess.run([sys.executable, os.path.join(BASE, "risk.py"), "close"], check=False)


def main():
    if os.path.exists(STOP):
        return
    klines = fetch_klines()
    closes = [float(k[4]) for k in klines]
    price = closes[-1]
    snapshot = {
        "ts": int(time.time()),
        "price": price,
        "rsi14": round(rsi(closes), 2),
        "ema9": round(ema(closes, 9), 2),
        "ema21": round(ema(closes, 21), 2),
    }
    prev_rsi = None
    if os.path.exists(MARKET):
        with open(MARKET) as f:
            prev_rsi = json.load(f).get("rsi14")
    with open(MARKET, "w") as f:
        json.dump(snapshot, f, indent=2)
    append_history(klines)
    mark_open_trades(price, snapshot["ts"])
    if prev_rsi is not None and abs(snapshot["rsi14"] - prev_rsi) > 2:
        subprocess.run([sys.executable, os.path.join(BASE, "quant.py")], check=False)


if __name__ == "__main__":
    main()
