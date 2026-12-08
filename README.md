# quant-lab — paper-only trading lab (LOCAL WSL ONLY)

24/7 paper-only quant bot. NEVER trades real money — it only logs simulated
trades to `data/paper_trades.csv`. No exchange keys exist anywhere in the code.

## Files

- `Dockerfile`, `requirements.txt`, `docker-compose.yml` — container setup
- `scout.py` — cron entrypoint: fetches BTCUSDT 5m candles (Binance public API),
  computes RSI/EMA, marks open trades win/loss at +2%/−1%, triggers `quant.py`
  if RSI moved >2 points
- `quant.py` — backtests 20 EMA-cross + RSI templates on the last 500 candles;
  writes `data/signal.json` if Profit Factor > 1.3 and Max DD < 15%
- `exec_paper.py` — the only file that logs trades; enforces `MODE=paper`,
  refuses ccxt, stakes 2% of the virtual balance per trade
- `risk.py` — max 3 trades/day, 60-min cooldown, 6h pause after 2 consecutive
  losses, `data/STOP` kill switch
- `dashboard.py` — read-only Flask dashboard on `127.0.0.1:8501`

## Deploy (Kali WSL)

```bash
cd ~ && git clone git@github.com:mjat1981-boop/quant-lab.git && cd quant-lab
mkdir -p data
echo '{"balance": 10000}' > data/balance.json
touch data/STOP                      # kill switch ON at start
docker-compose up -d --build
echo "*/5 * * * * cd ~/quant-lab && docker exec quant-lab python scout.py" | crontab -
rm data/STOP                         # enable paper trading when ready
```

## Check results

```bash
cat data/paper_trades.csv
```

Dashboard from Windows: `ssh -L 8501:localhost:8501 mathew@<wsl-ip>` then open
`http://localhost:8501` (localhost-only; never expose it).

## Stop

`touch data/STOP` pauses all bots; `docker-compose down` stops everything.

## Rules

Keep it local and paper-only. Do not add API keys, ccxt, or live-execution
code. Review the CSV weekly; if ever going live, use an FCA-authorised broker,
tiny size, no leverage.
