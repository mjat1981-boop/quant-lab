import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
PATH = os.path.join(DATA, "config.json")

DEFAULTS = {
    "symbols": ["BTCUSDT"],
    "rsi_trigger": 2.0,
    "pf_min": 1.3,
    "dd_max": 15.0,
    "fee_pct": 0.1,
    "stake_pct": 0.02,
    "start_balance": 10000.0,
    "max_trades_day": 3,
    "cooldown_s": 3600,
    "pause_s": 21600,
    "windows": 3,
    "candles": 500,
    "mark_win": 1.02,
    "mark_loss": 0.99,
}

EDITABLE = ["rsi_trigger", "pf_min", "dd_max", "fee_pct", "stake_pct",
            "max_trades_day", "cooldown_s", "pause_s"]

INT_KEYS = ("max_trades_day", "cooldown_s", "pause_s")


def load():
    cfg = dict(DEFAULTS)
    if os.path.exists(PATH):
        with open(PATH) as f:
            cfg.update(json.load(f))
    return cfg


def save(cfg):
    os.makedirs(DATA, exist_ok=True)
    with open(PATH, "w") as f:
        json.dump(cfg, f, indent=2)
