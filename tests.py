import os
import time

import config
import quant
import risk


def test_ema_constant():
    out = quant.ema_series([50.0] * 30, 9)
    assert all(abs(v - 50.0) < 1e-9 for v in out)


def test_rsi_monotonic_up_is_100():
    closes = [100.0 + i for i in range(50)]
    r = quant.rsi_series(closes, 14)
    assert r[-1] == 100.0


def test_window_starts():
    ws = quant.window_starts(500, 3)
    assert len(ws) == 3 and ws[0] == 0
    assert ws[-1] + int(500 * 0.6) <= 500
    assert quant.window_starts(500, 1) == [0]


def test_backtest_flat_no_trades():
    closes = [100.0] * 200
    pf, dd = quant.backtest(closes, 9, 21, 14, 0.001)
    assert pf == 0.0 and dd == 0.0


def test_backtest_choppy_smoke():
    import math
    closes = [100.0 * 1.0005 ** i * (1 + 0.02 * math.sin(i / 4.0)) for i in range(300)]
    pf, dd = quant.backtest(closes, 9, 21, 14, 0.001)
    assert pf >= 0.0 and 0.0 <= dd <= 100.0


def test_config_defaults():
    cfg = config.load()
    for k in ("symbols", "pf_min", "dd_max", "fee_pct", "stake_pct", "pause_s"):
        assert k in cfg, k


def test_risk_limits():
    os.makedirs(risk.DATA, exist_ok=True)
    if os.path.exists(risk.STOP):
        os.remove(risk.STOP)
    risk.save({"date": time.strftime("%Y-%m-%d"), "trades_today": 0,
               "last_trade_ts": 0, "pause_until": 0, "consec_losses": 0})
    assert risk.can_trade()
    risk.record_open(int(time.time()))
    assert not risk.can_trade()
    risk.save({"date": time.strftime("%Y-%m-%d"), "trades_today": 3,
               "last_trade_ts": 0, "pause_until": 0, "consec_losses": 0})
    assert not risk.can_trade()
    risk.record_close(False)
    risk.record_close(False)
    r = risk.load()
    assert r["pause_until"] > int(time.time())
    with open(risk.STOP, "w") as f:
        f.write("test\n")
    assert not risk.can_trade()
    os.remove(risk.STOP)


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("test_")]

if __name__ == "__main__":
    failed = 0
    for t in TESTS:
        try:
            t()
            print("PASS", t.__name__)
        except AssertionError as e:
            failed += 1
            print("FAIL", t.__name__, e)
    print("%d/%d passed" % (len(TESTS) - failed, len(TESTS)))
    raise SystemExit(1 if failed else 0)
