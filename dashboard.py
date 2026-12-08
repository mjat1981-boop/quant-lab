import csv
import json
import os

from flask import Flask, render_template_string

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
START_BALANCE = 10000.0
STAKE = 0.02

app = Flask(__name__)


def load_json(name, default):
    p = os.path.join(DATA, name)
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    return default


def stats():
    trades = []
    p = os.path.join(DATA, "paper_trades.csv")
    if os.path.exists(p):
        with open(p) as f:
            for r in csv.DictReader(f):
                trades.append(r)
    closed = [t for t in trades if t.get("result") in ("win", "loss")]
    wins = [t for t in closed if t["result"] == "win"]
    equity, peak, max_dd = START_BALANCE, START_BALANCE, 0.0
    curve = [START_BALANCE]
    for t in closed:
        pnl = (float(t["exit_price"]) - float(t["price"])) / float(t["price"]) * START_BALANCE * STAKE
        equity += pnl
        peak = max(peak, equity)
        max_dd = max(max_dd, (peak - equity) / peak)
        curve.append(round(equity, 2))
    gross_p = sum((float(t["exit_price"]) - float(t["price"])) / float(t["price"]) for t in wins)
    losses = [t for t in closed if t["result"] == "loss"]
    gross_l = sum((float(t["price"]) - float(t["exit_price"])) / float(t["price"]) for t in losses)
    pf = gross_p / gross_l if gross_l > 0 else (99 if gross_p > 0 else 0)
    balance = load_json("balance.json", {"balance": START_BALANCE}).get("balance", START_BALANCE)
    return {
        "trades": trades, "open": len(trades) - len(closed),
        "closed": len(closed), "wins": len(wins),
        "winrate": round(100 * len(wins) / len(closed), 1) if closed else 0,
        "pf": round(pf, 2), "max_dd": round(100 * max_dd, 1),
        "equity": round(balance, 2), "curve": curve,
    }


PAGE = """
<html><head><meta http-equiv="refresh" content="30"><title>quant-lab paper</title>
<style>body{font-family:monospace;background:#111;color:#0f0;margin:2em}
table{border-collapse:collapse}td,th{border:1px solid #333;padding:4px 10px}
.loss{color:#f66}.win{color:#0f0}</style></head><body>
<h2>quant-lab — PAPER ONLY</h2>
<p>Virtual balance: <b>${{ s.equity }}</b> (start $10,000) |
Win rate: {{ s.winrate }}% | Profit factor: {{ s.pf }} |
Max DD: {{ s.max_dd }}% | Open: {{ s.open }} / Closed: {{ s.closed }}</p>
<p>Equity curve: {{ s.curve }}</p>
<p>Market: {{ m }}</p><p>Risk: {{ r }}</p>
<table><tr><th>ts</th><th>price</th><th>side</th><th>pf</th><th>dd</th><th>result</th><th>exit</th><th>pnl</th></tr>
{% for t in s.trades %}<tr class="{{ t.result }}"><td>{{ t.timestamp }}</td><td>{{ t.price }}</td>
<td>{{ t.side }}</td><td>{{ t.pf }}</td><td>{{ t.dd }}</td><td>{{ t.result }}</td><td>{{ t.exit_price }}</td><td>{{ t.pnl }}</td></tr>{% endfor %}
</table></body></html>"""


@app.route("/")
def index():
    s = stats()
    m = load_json("market.json", {})
    r = load_json("risk.json", {})
    return render_template_string(PAGE, s=s, m=m, r=r)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8501)
