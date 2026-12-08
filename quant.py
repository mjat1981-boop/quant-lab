import csv
import json
import os
import subprocess
import sys

import config

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
SIGNAL = os.path.join(DATA, "signal.json")
STOP = os.path.join(DATA, "STOP")


def ema_series(values, period):
    k = 2.0 / (period + 1)
    out = [values[0]]
    for v in values[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def rsi_series(closes, period=14):
    out = [50.0] * period
    for i in range(period, len(closes)):
        gains = losses = 0.0
        for j in range(i - period + 1, i + 1):
            d = closes[j] - closes[j - 1]
            if d > 0:
                gains += d
            else:
                losses -= d
        if losses == 0:
            out.append(100.0)
        else:
            rs = (gains / period) / (losses / period)
            out.append(100.0 - 100.0 / (1.0 + rs))
    return out


def backtest(closes, fast, slow, rsi_period, fee):
    e_fast, e_slow = ema_series(closes, fast), ema_series(closes, slow)
    r = rsi_series(closes, rsi_period)
    equity, peak, max_dd, in_pos, entry = 100.0, 100.0, 0.0, False, 0.0
    gross_p = gross_l = 0.0
    for i in range(1, len(closes)):
        if not in_pos and e_fast[i - 1] <= e_slow[i - 1] and e_fast[i] > e_slow[i] and r[i] < 70:
            in_pos, entry = True, closes[i]
        elif in_pos and (e_fast[i] < e_slow[i] or r[i] > 80):
            pnl = (closes[i] - entry) / entry - 2 * fee
            equity *= 1 + pnl
            if pnl > 0:
                gross_p += pnl
            else:
                gross_l += -pnl
            in_pos = False
        peak = max(peak, equity)
        max_dd = max(max_dd, (peak - equity) / peak)
    pf = gross_p / gross_l if gross_l > 0 else (99.0 if gross_p > 0 else 0.0)
    return pf, max_dd * 100


def window_starts(n, windows):
    size = int(n * 0.6)
    if windows <= 1 or size >= n:
        return [0]
    step = (n - size) // (windows - 1)
    return [i * step for i in range(windows)]


TEMPLATES = [
    {"name": "ema9x21_rsi14", "fast": 9, "slow": 21, "rsi": 14},
    {"name": "ema12x26_rsi14", "fast": 12, "slow": 26, "rsi": 14},
    {"name": "ema8x21_rsi14", "fast": 8, "slow": 21, "rsi": 14},
    {"name": "ema10x30_rsi14", "fast": 10, "slow": 30, "rsi": 14},
    {"name": "ema9x21_rsi12", "fast": 9, "slow": 21, "rsi": 12},
    {"name": "ema14x28_rsi14", "fast": 14, "slow": 28, "rsi": 14},
    {"name": "ema7x25_rsi14", "fast": 7, "slow": 25, "rsi": 14},
    {"name": "ema11x24_rsi14", "fast": 11, "slow": 24, "rsi": 14},
    {"name": "ema9x21_rsi21", "fast": 9, "slow": 21, "rsi": 21},
    {"name": "ema13x34_rsi14", "fast": 13, "slow": 34, "rsi": 14},
    {"name": "ema6x20_rsi14", "fast": 6, "slow": 20, "rsi": 14},
    {"name": "ema15x40_rsi14", "fast": 15, "slow": 40, "rsi": 14},
    {"name": "ema9x21_rsi10", "fast": 9, "slow": 21, "rsi": 10},
    {"name": "ema10x26_rsi14", "fast": 10, "slow": 26, "rsi": 14},
    {"name": "ema12x30_rsi14", "fast": 12, "slow": 30, "rsi": 14},
    {"name": "ema8x26_rsi14", "fast": 8, "slow": 26, "rsi": 14},
    {"name": "ema16x32_rsi14", "fast": 16, "slow": 32, "rsi": 14},
    {"name": "ema9x34_rsi14", "fast": 9, "slow": 34, "rsi": 14},
    {"name": "ema20x50_rsi14", "fast": 20, "slow": 50, "rsi": 14},
    {"name": "ema7x21_rsi14", "fast": 7, "slow": 21, "rsi": 14},
]


def main():
    symbol = sys.argv[1] if len(sys.argv) > 1 else "BTCUSDT"
    if os.path.exists(STOP):
        return
    cfg = config.load()
    market = os.path.join(DATA, "market_%s.json" % symbol)
    history = os.path.join(DATA, "history_%s.csv" % symbol)
    if not all(os.path.exists(p) for p in (market, history)):
        return
    with open(market) as f:
        m = json.load(f)
    with open(history) as f:
        closes = [float(r[4]) for r in list(csv.reader(f))[1:]][-cfg["candles"]:]
    if len(closes) < 100:
        return
    fee = cfg["fee_pct"] / 100.0
    size = int(len(closes) * 0.6)
    best = None
    for t in TEMPLATES:
        pfs, dds, ok = [], [], True
        for start in window_starts(len(closes), cfg["windows"]):
            seg = closes[start:start + size]
            if len(seg) < 100:
                ok = False
                break
            pf, dd = backtest(seg, t["fast"], t["slow"], t["rsi"], fee)
            pfs.append(pf)
            dds.append(dd)
            if pf <= cfg["pf_min"] or dd >= cfg["dd_max"]:
                ok = False
                break
        if ok:
            avg_pf = sum(pfs) / len(pfs)
            if best is None or avg_pf > best["pf"]:
                best = {"template": t["name"], "pf": round(avg_pf, 3),
                        "dd": round(max(dds), 2), "symbol": symbol}
    if best:
        best.update({"ts": m["ts"], "price": m["price"], "side": "long"})
        with open(SIGNAL, "w") as f:
            json.dump(best, f, indent=2)
        subprocess.run([sys.executable, os.path.join(BASE, "exec_paper.py")], check=False)


if __name__ == "__main__":
    main()
