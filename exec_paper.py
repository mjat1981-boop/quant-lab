import csv
import json
import os
import sys

if os.environ.get("MODE") != "paper":
    sys.exit("REFUSED: MODE must be 'paper'. No live trading in this codebase.")

import config

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
SIGNAL = os.path.join(DATA, "signal.json")
TRADES = os.path.join(DATA, "paper_trades.csv")
BALANCE = os.path.join(DATA, "balance.json")
STOP = os.path.join(DATA, "STOP")


def get_balance(cfg):
    if os.path.exists(BALANCE):
        with open(BALANCE) as f:
            return json.load(f).get("balance", cfg["start_balance"])
    return cfg["start_balance"]


def main():
    if os.path.exists(STOP) or not os.path.exists(SIGNAL):
        return
    if "ccxt" in sys.modules:
        sys.exit("REFUSED: ccxt is not allowed in paper mode.")
    with open(SIGNAL) as f:
        sig = json.load(f)
    sys.path.insert(0, BASE)
    import risk
    cfg = config.load()
    if not risk.can_trade():
        return
    balance = get_balance(cfg)
    stake = round(balance * cfg["stake_pct"], 2)
    header = ["timestamp", "price", "side", "symbol", "pf", "dd", "template", "result",
              "exit_price", "stake", "entry_balance", "pnl"]
    new = not os.path.exists(TRADES)
    with open(TRADES, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(header)
        w.writerow([sig["ts"], sig["price"], sig["side"], sig.get("symbol", "BTCUSDT"),
                    sig["pf"], sig["dd"], sig["template"], "open", "",
                    stake, round(balance, 2), ""])
    risk.record_open(sig["ts"])
    os.remove(SIGNAL)


if __name__ == "__main__":
    main()
