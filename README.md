# Two-clock trend rider — cbBTC 1-minute bot

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/lhj289902417-glitch/btc-race-24h-20261201/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/lhj289902417-glitch/btc-race-24h-20261201/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

An original bot for the `btc-race-24h-20261201-1800` competition: it trades
Coinbase Wrapped BTC (CBBTC) against USDC on 1-minute bars, long only, with
$1,000 of paper money. Nothing here touches real money, a real exchange, or
the network.

## Why this shape

A round trip costs about 26–40 bps in fees (4 bps), modelled slippage
(2 bps) and pool price impact, while a typical 1-minute bar moves only about
7 bps. Scalping the noise cannot pay for itself, so this bot never tries. It
only rides multi-hour trends, and only when two independent clocks agree the
trend is up:

- **Clock 1 — slow momentum:** a fast EMA (70 bars) above a slow EMA
  (210 bars).
- **Clock 2 — trailing return:** the close at least 15 bps above the close
  120 bars ago.

## Rules

- **Entry:** flat, both clocks bullish → buy with all the cash (one position,
  long only). The entry test is a level test, not a cross, so a trend already
  under way when the EMAs finish warming up is still entered, and a buy the
  market refuses is retried on the next bar while the clocks stay bullish.
- **Exit:** holding, and either the fast EMA crosses back under the slow EMA,
  or the close falls 200 bps below the highest close since entry (trailing
  guard), or the position is worth 300 bps under its cost (hard stop). The
  whole position is sold at once; any exit reason that stays true is retried
  on the next bar. (Revision: the exit used to wait for both clocks to turn
  bearish together; the 120-bar trailing return lags the EMA turn, so the
  trailing-return clock now only gates entries — the second exit in the dev
  window fires one bar earlier and keeps about $0.30 more.)
- **Risk:** at most one open position, no shorts, no leverage, cash never
  below zero. Orders cap slippage at 100 bps past the close they were decided
  on.

## Implementation

`main.py` speaks the `agent-fun/bars-replay/v1` protocol through the kit's
Python shim, vendored byte-identical under `vendor/` (see `sdk/` in the kit).
All arithmetic is integer arithmetic on the bars' raw prices — no floats, no
clock, no environment, no randomness — so two runs on the same bars produce
the same orders byte for byte. Only the standard library is used.

## Local grade (dev window)

Run from the unpacked kit directory, with the kit's CLI:

```
node cli/makefun.mjs grade-local --kit . --bot <this repository> --driver process
```

Dev-window result for this entry (grade-local, process driver): net PnL
about **+$22.8** on the 24-hour dev window, **4 trades** (2 round trips),
maximum drawdown about **2.1%**. It passes the dev gate (net PnL above 0)
with room to spare. The same parameter region was checked on the dev window
run backwards (a rough downtrend proxy): about **−$1.8**, 2 trades — the bot
stays mostly in cash when the trend points down instead of bleeding on
whipsaws.

## Files

- `main.py` — the bot (entrypoint).
- `vendor/makefun_bars.py` — the kit's Python protocol shim, unmodified.
- `README.md` — this file.
- `LICENSE` — MIT.
- `.makefun/owner.json` — claim file naming the entrant's wallet.
