# Strategy: deepest dip behind a double trend guard, tighter stop

## Lineage

This bot is the fourth iteration of one idea, and each step changed
as little as possible so the score differences stay attributable.

- **v1** held a static basket — ETH 60 / SOL 20 / RAY 20 — with a
  5 percent trailing stop. Dev score 1.063816474503. It proved the
  ledger mechanics but never actually traded an opinion.
- **v2** replaced the basket with causal mean reversion: when flat,
  buy the asset with the deepest trailing-4-candle dip (at least
  1.5 percent down) at 100 percent size; exit at +3.5 percent,
  -5 percent, or after 96 candles; sweep any dust left behind by
  the main sale with a second sell. Dev score 1.076265497378.
- **v3** kept the v2 core untouched and added a double trend guard
  (call it C1) at the buy gate only: the trailing-48-candle return
  must be known and above -300 bps, and the trailing-192-candle
  return, when known, must be above -800 bps.
- **v4 (this entry)** is v3 with exactly one number moved: the loss
  stop tightens from -500 bps to -300 bps. Nothing else differs.

## Why the trend guard exists

Auditing v2 exposed a fatal blind spot: in a persistent downtrend,
"buy the deepest dip" is just a scheduled way to catch falling
knives. On a synthetic drift of -0.15 percent per step, v2 scored
0.6135 — it kept re-entering a market that only went one way. The
48/192-candle guard pair refuses entries while the slower tape is
sliding, which lifted the worst scenarios back toward safety
without changing the training-window score at all, because the
guard never binds on the dips the training window actually offers.

## Why the stop tightened to -300 bps

A trade-by-trade autopsy of v3 showed its losses were not sudden
crashes. They were positions that turned slowly after entry and
then ground downward for 37 to 63 candles before finally reaching
the -5 percent stop — maximum pain, maximum time, no information
gained by waiting. Two alternative fixes were built and rejected:
a symmetric trend guard at the exit gate, and a 48-candle
"progress" stop. Both also killed the same training-window winners
that pay for everything, so both were discarded. A -300 bps stop
survived because it is principled rather than tuned: it is exactly
twice the -150 bps dip that triggers entry, and it balances 300 bps
of risk against the 350 bps take-profit. Crucially, the stop never
fires anywhere in the training window, so this change cannot be
accused of fitting that window — the training decisions are
bit-for-bit identical to v3.

## Measured results

The exact bot in `main.py`, run through the ledger engine, against
v3 on eight scenarios:

| Scenario | v3 | v4 |
| --- | ---: | ---: |
| Training window | 1.076265 | 1.076265 |
| Strong up-drift (+0.15%/step) | 1.080872 | 1.080872 |
| Up-drift (+0.05%/step) | 1.074028 | 1.074028 |
| Down-drift (-0.05%/step) | 0.912249 | 0.957272 |
| Crash (-0.15%/step) | 1.000000 | 1.000000 |
| Reversed window | 0.964128 | 0.964128 |
| V-shape crash then recovery | 1.080871 | 1.080871 |
| Chop | 0.925828 | 0.974276 |

The training window produces identical decisions (10 trades) under
both stops; the crash scenario produces zero trades under both,
because the trend guard never lets the bot in.

## Honest limits

All eight scenarios are transformations of a single training
window, not eight independent markets, so they measure sensitivity
to shape, not true out-of-sample performance. The tighter stop has
a real cost that these scenarios may understate: whipsaw. On the
final data, a dip that pierces -3 percent and then recovers hard
will stop this bot out of a position v3 would have ridden to the
take-profit. Finally, -300 was chosen a priori from the scaling
argument above, not picked from a grid search — that is a
deliberate anti-overfitting stance, but it also means nobody has
verified that -300 beats, say, -275 or -325.

## Mechanics

Prices arrive as decimal strings of integer pBTC and are parsed
straight to Python integers; every return and gain is integer basis
points computed with floor division. No float ever touches a
price, there is no randomness, and there is no state outside the
candle stream, so identical input yields identical decisions. An
order is treated as filled only when the next candle for that
asset arrives exactly one 900000 ms step after the decision
candle; any other gap means the ledger rejected it and the state
rolls back. After a main sell fills, the bot immediately sells
once more to sweep residual dust left by sizing the first sale off
the decision candle's close. Two smaller rules keep the stream
unambiguous: a malformed input line is answered with `hold` and
changes no state at all, and when two assets show the identical
deepest dip, the tie breaks in the fixed order ETH, then SOL, then
RAY — never by arrival order or by chance.
