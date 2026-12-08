import csv
import json
import os
import time

from flask import Flask, jsonify, redirect, request

import config
import risk as riskl

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
TRADES = os.path.join(DATA, "paper_trades.csv")
STOP = os.path.join(DATA, "STOP")

app = Flask(__name__)

PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>quant-lab paper</title>
<style>
body{font-family:monospace;background:#111;color:#0f0;margin:2em}
a{color:#7af;margin-right:1em}.cur{font-weight:bold;color:#fff}
table{border-collapse:collapse;margin-top:1em}
td,th{border:1px solid #333;padding:4px 10px}
.loss{color:#f66}.win{color:#0f0}button{margin:2px;font-family:monospace}
input{font-family:monospace}#spark{border:1px solid #333;margin:1em 0}
</style></head><body>
<h2>quant-lab — PAPER ONLY</h2>
<div id="tabs"></div>
<p id="stats"></p>
<svg id="spark" width="600" height="80" viewBox="0 0 600 80" preserveAspectRatio="none"></svg>
<p id="market"></p><p id="risk"></p>
<div>
<form method="post" action="/control" style="display:inline"><input type="hidden" name="action" value="stop"><button>STOP</button></form>
<form method="post" action="/control" style="display:inline"><input type="hidden" name="action" value="resume"><button>RESUME</button></form>
<form method="post" action="/control" style="display:inline"><input type="hidden" name="action" value="pause6h"><button>PAUSE 6H</button></form>
<form method="post" action="/control" style="display:inline"><input type="hidden" name="action" value="reset_balance"><button>RESET BALANCE</button></form>
</div>
<form method="post" action="/config" id="cfg"></form>
<table><thead><tr><th>ts</th><th>price</th><th>side</th><th>symbol</th><th>pf</th><th>dd</th><th>result</th><th>exit</th><th>pnl</th></tr></thead>
<tbody id="tbody"></tbody></table>
<script>
let sym = new URLSearchParams(location.search).get('symbol');
async function poll(){
  const r = await fetch('/api/state' + (sym ? '?symbol=' + sym : ''));
  const s = await r.json();
  if (!sym) sym = s.symbol;
  document.getElementById('tabs').innerHTML =
    s.symbols.map(x => '<a href="?symbol=' + x + '" class="' + (x === s.symbol ? 'cur' : '') + '">' + x + '</a>').join('');
  document.getElementById('stats').textContent =
    'Virtual balance $' + s.balance + ' | Win ' + s.winrate + '% | PF ' + s.pf +
    ' | MaxDD ' + s.max_dd + '% | Open ' + s.open + ' / Closed ' + s.closed +
    ' | KILL SWITCH: ' + (s.stopped ? 'ACTIVE' : 'off');
  const c = s.curve, svg = document.getElementById('spark');
  if (c.length > 1) {
    const min = Math.min(...c), max = Math.max(...c), rng = (max - min) || 1;
    const pts = c.map((v, i) => (i / (c.length - 1) * 600).toFixed(1) + ',' + (70 - (v - min) / rng * 60).toFixed(1)).join(' ');
    svg.innerHTML = '<polyline points="' + pts + '" fill="none" stroke="#0f0" stroke-width="2"/>';
  } else { svg.innerHTML = ''; }
  document.getElementById('market').textContent = 'Market: ' + JSON.stringify(s.market);
  document.getElementById('risk').textContent = 'Risk: ' + JSON.stringify(s.risk);
  document.getElementById('tbody').innerHTML = s.trades.slice().reverse().map(t =>
    '<tr class="' + t.result + '"><td>' + t.timestamp + '</td><td>' + t.price + '</td><td>' + t.side +
    '</td><td>' + t.symbol + '</td><td>' + t.pf + '</td><td>' + t.dd + '</td><td>' + t.result +
    '</td><td>' + t.exit_price + '</td><td>' + t.pnl + '</td></tr>').join('');
  document.getElementById('cfg').innerHTML = s.editable.map(k =>
    k + ' <input name="' + k + '" value="' + s.config[k] + '" size="7">').join(' ') +
    ' <button>SAVE CONFIG</button>';
}
poll(); setInterval(poll, 5000);
</script></body></html>"""


def load_json(name, default):
    p = os.path.join(DATA, name)
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    return default


def load_trades():
    if not os.path.exists(TRADES):
        return []
    with open(TRADES) as f:
        return list(csv.DictReader(f))


def symbol_stats(symbol, cfg):
    trades = [t for t in load_trades() if t.get("symbol", "BTCUSDT") == symbol]
    closed = [t for t in trades if t.get("result") in ("win", "loss")]
    wins = [t for t in closed if t["result"] == "win"]
    losses = [t for t in closed if t["result"] == "loss"]
    gross_p = sum((float(t["exit_price"]) - float(t["price"])) / float(t["price"]) for t in wins)
    gross_l = sum((float(t["price"]) - float(t["exit_price"])) / float(t["price"]) for t in losses)
    pf = gross_p / gross_l if gross_l > 0 else (99.0 if gross_p > 0 else 0.0)
    curve = [cfg["start_balance"]]
    equity, peak, max_dd = cfg["start_balance"], cfg["start_balance"], 0.0
    for t in closed:
        pnl = float(t["pnl"]) if t.get("pnl") else (
            (float(t["exit_price"]) - float(t["price"])) / float(t["price"]) * cfg["start_balance"] * cfg["stake_pct"])
        equity += pnl
        peak = max(peak, equity)
        max_dd = max(max_dd, (peak - equity) / peak)
        curve.append(round(equity, 2))
    return {
        "trades": trades, "open": len(trades) - len(closed), "closed": len(closed),
        "winrate": round(100 * len(wins) / len(closed), 1) if closed else 0.0,
        "pf": round(pf, 2), "max_dd": round(100 * max_dd, 1), "curve": curve,
    }


@app.route("/")
def index():
    return PAGE


@app.route("/api/state")
def api_state():
    cfg = config.load()
    symbol = request.args.get("symbol") or cfg["symbols"][0]
    if symbol not in cfg["symbols"]:
        symbol = cfg["symbols"][0]
    s = symbol_stats(symbol, cfg)
    return jsonify({
        "symbol": symbol,
        "symbols": cfg["symbols"],
        "market": load_json("market_%s.json" % symbol, {}),
        "risk": load_json("risk.json", {}),
        "balance": load_json("balance.json", {"balance": cfg["start_balance"]}).get("balance"),
        "stopped": os.path.exists(STOP),
        "config": cfg,
        "editable": config.EDITABLE,
        "open": s["open"], "closed": s["closed"], "winrate": s["winrate"],
        "pf": s["pf"], "max_dd": s["max_dd"], "curve": s["curve"],
        "trades": s["trades"],
    })


@app.route("/control", methods=["POST"])
def control():
    action = request.form.get("action")
    cfg = config.load()
    if action == "stop":
        with open(STOP, "w") as f:
            f.write("stopped via dashboard\n")
    elif action == "resume":
        if os.path.exists(STOP):
            os.remove(STOP)
    elif action == "pause6h":
        r = riskl.load()
        r["pause_until"] = int(time.time()) + int(cfg["pause_s"])
        riskl.save(r)
    elif action == "reset_balance":
        with open(os.path.join(DATA, "balance.json"), "w") as f:
            json.dump({"balance": cfg["start_balance"]}, f)
    return redirect("/?symbol=" + cfg["symbols"][0])


@app.route("/config", methods=["POST"])
def edit_config():
    cfg = config.load()
    for k in config.EDITABLE:
        v = request.form.get(k)
        if v not in (None, ""):
            cfg[k] = int(v) if k in config.INT_KEYS else float(v)
    config.save(cfg)
    return redirect("/")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8501)
