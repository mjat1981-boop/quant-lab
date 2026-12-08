# quant-lab — paper-only trading lab (LOCAL WSL ONLY)

24/7 paper-only quant bot. NEVER trades real money — it only logs simulated
trades to `data/paper_trades.csv`. No exchange keys exist anywhere in the code.

## Files

- `Dockerfile`, `requirements.txt`, `docker-compose.yml` — container setup
- `config.py` + `data/config.json` — all thresholds (symbols, RSI trigger,
  PF/DD limits, fees, stake %, risk limits); editable live from the dashboard
- `scout.py` — cron entrypoint: per-symbol BTC-style public candles (Binance),
  RSI/EMA, marks open trades win/loss, triggers `quant.py <symbol>` when RSI
  jumps; falls back to replaying local history if the fetch fails
- `quant.py` — walk-forward backtest (3 windows) of 20 EMA-cross + RSI
  templates with fee modeling; writes `data/signal.json` only if every window
  passes PF/DD thresholds
- `exec_paper.py` — the only file that logs trades; enforces `MODE=paper`,
  refuses ccxt, stakes `stake_pct` of the virtual balance per trade
- `risk.py` — max trades/day, cooldown, pause after 2 consecutive losses,
  `data/STOP` kill switch (limits come from config)
- `dashboard.py` — interactive control panel on `127.0.0.1:8501` (see below)
- `stats.py` — weekly win rate / PF / expectancy / streaks from the CSV

## Deploy (Kali WSL)

```bash
cd ~ && git clone -b quant-lab git@github.com:mjat1981-boop/quant-lab.git && cd quant-lab
mkdir -p data
echo '{"balance": 10000}' > data/balance.json
touch data/STOP                      # kill switch ON at start
docker-compose up -d --build
crontab -l 2>/dev/null | grep -v quant-lab > /tmp/cron.txt
echo "*/5 * * * * cd ~/quant-lab && docker exec quant-lab python scout.py >> data/cron.log 2>&1" >> /tmp/cron.txt
echo "0 9 * * 0 cd ~/quant-lab && docker exec quant-lab python stats.py >> data/cron.log 2>&1" >> /tmp/cron.txt
crontab /tmp/cron.txt
rm data/STOP                         # enable paper trading when ready
```

## Dashboard (interactive, localhost only)

From Windows: `ssh -L 8501:localhost:8501 mathew@<wsl-ip>` then open
`http://localhost:8501`. The page live-polls every 5s (price, RSI/EMA, equity
sparkline, trade table), has a symbol switcher, and control buttons:
**STOP / RESUME** (kill switch), **PAUSE 6H**, **RESET BALANCE**, plus a config
editor for the whitelisted numeric settings. Never expose port 8501 beyond
localhost.

## Check results

```bash
cat data/paper_trades.csv
tail data/cron.log
```

## Stop

`touch data/STOP` (or the STOP button) pauses all bots; `docker-compose down`
stops everything.

## Rules

Keep it local and paper-only. Do not add API keys, ccxt, or live-execution
code. Review stats weekly; if ever going live, use an FCA-authorised broker,
tiny size, no leverage.
