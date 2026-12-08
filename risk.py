import csv
import json
import os
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
RISK = os.path.join(DATA, "risk.json")
STOP = os.path.join(DATA, "STOP")

MAX_TRADES_DAY = 3
COOLDOWN_S = 3600
PAUSE_S = 6 * 3600


def load():
    if os.path.exists(RISK):
        with open(RISK) as f:
            return json.load(f)
    return {"date": "", "trades_today": 0, "last_trade_ts": 0, "pause_until": 0, "consec_losses": 0}


def save(r):
    with open(RISK, "w") as f:
        json.dump(r, f, indent=2)


def can_trade():
    if os.path.exists(STOP):
        return False
    r = load()
    now = int(time.time())
    today = time.strftime("%Y-%m-%d")
    if r["date"] != today:
        r["date"], r["trades_today"] = today, 0
    if now < r["pause_until"]:
        return False
    if r["trades_today"] >= MAX_TRADES_DAY:
        return False
    if now - r["last_trade_ts"] < COOLDOWN_S:
        return False
    return True


def record_open(ts):
    r = load()
    r["last_trade_ts"] = ts
    r["trades_today"] = r.get("trades_today", 0) + 1
    save(r)


def record_close(win):
    r = load()
    r["consec_losses"] = 0 if win else r.get("consec_losses", 0) + 1
    if not win and r["consec_losses"] >= 2:
        r["pause_until"] = int(time.time()) + PAUSE_S
        r["consec_losses"] = 0
    save(r)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "close":
        trades = os.path.join(DATA, "paper_trades.csv")
        last = None
        if os.path.exists(trades):
            with open(trades) as f:
                rows = [r for r in csv.reader(f) if len(r) >= 7 and r[6] in ("win", "loss")]
                if rows:
                    last = rows[-1][6]
        if last:
            record_close(last == "win")
