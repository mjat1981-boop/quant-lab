import csv
import json
import os
import sys
import time

import config

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
RISK = os.path.join(DATA, "risk.json")
STOP = os.path.join(DATA, "STOP")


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
    cfg = config.load()
    r = load()
    now = int(time.time())
    today = time.strftime("%Y-%m-%d")
    if r["date"] != today:
        r["date"], r["trades_today"] = today, 0
    if now < r["pause_until"]:
        return False
    if r["trades_today"] >= cfg["max_trades_day"]:
        return False
    if now - r["last_trade_ts"] < cfg["cooldown_s"]:
        return False
    return True


def record_open(ts):
    r = load()
    r["last_trade_ts"] = ts
    r["trades_today"] = r.get("trades_today", 0) + 1
    save(r)


def record_close(win):
    cfg = config.load()
    r = load()
    r["consec_losses"] = 0 if win else r.get("consec_losses", 0) + 1
    if not win and r["consec_losses"] >= 2:
        r["pause_until"] = int(time.time()) + cfg["pause_s"]
        r["consec_losses"] = 0
    save(r)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "close":
        trades = os.path.join(DATA, "paper_trades.csv")
        last = None
        if os.path.exists(trades):
            with open(trades) as f:
                rows = [r for r in csv.reader(f) if len(r) >= 8 and r[7] in ("win", "loss")]
                if rows:
                    last = rows[-1][7]
        if last:
            record_close(last == "win")
