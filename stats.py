import csv
import os
import time

import config

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
TRADES = os.path.join(DATA, "paper_trades.csv")


def load_trades():
    if not os.path.exists(TRADES):
        return []
    with open(TRADES) as f:
        return list(csv.DictReader(f))


def summarize(trades, cfg):
    closed = [t for t in trades if t.get("result") in ("win", "loss")]
    wins = [t for t in closed if t["result"] == "win"]
    losses = [t for t in closed if t["result"] == "loss"]
    gross_p = sum((float(t["exit_price"]) - float(t["price"])) / float(t["price"]) for t in wins)
    gross_l = sum((float(t["price"]) - float(t["exit_price"])) / float(t["price"]) for t in losses)
    pf = gross_p / gross_l if gross_l > 0 else (99.0 if gross_p > 0 else 0.0)
    pnls = [float(t["pnl"]) for t in closed if t.get("pnl")]
    total_pnl = round(sum(pnls), 2)
    expectancy = round(total_pnl / len(closed), 2) if closed else 0.0
    streak, max_win_streak, max_loss_streak = 0, 0, 0
    for t in closed:
        streak = streak + 1 if t["result"] == "win" else -(streak + 1) if streak < 0 else -1
        max_win_streak = max(max_win_streak, streak if streak > 0 else 0)
        max_loss_streak = max(max_loss_streak, -streak if streak < 0 else 0)
    return {
        "trades": len(trades), "open": len(trades) - len(closed),
        "closed": len(closed), "wins": len(wins),
        "winrate": round(100 * len(wins) / len(closed), 1) if closed else 0.0,
        "pf": round(pf, 2), "total_pnl": total_pnl, "expectancy": expectancy,
        "max_win_streak": max_win_streak, "max_loss_streak": max_loss_streak,
    }


def main():
    cfg = config.load()
    trades = load_trades()
    week_ago = int(time.time()) - 7 * 86400
    recent = [t for t in trades if t.get("timestamp") and int(t["timestamp"]) >= week_ago]
    print("quant-lab paper stats (start balance $%s)" % cfg["start_balance"])
    for label, subset in (("all-time", trades), ("last 7 days", recent)):
        s = summarize(subset, cfg)
        print("[%s] closed=%d open=%d winrate=%s%% pf=%s pnl=$%s expectancy=$%s "
              "streaks W%d/L%d" % (label, s["closed"], s["open"], s["winrate"], s["pf"],
                                   s["total_pnl"], s["expectancy"], s["max_win_streak"],
                                   s["max_loss_streak"]))


if __name__ == "__main__":
    main()
