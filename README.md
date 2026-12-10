# BTC Ledger Tight Stop

A deterministic, integer-only trading bot for the make.fun BTC
ledger competition: it buys the deepest 4-candle dip among ETH,
SOL, and RAY only when a double trend guard (48 and 192 candles)
says the broader tape is not sliding, then exits at +3.5 percent,
-3 percent, or after 96 candles. This version's single change from
its predecessor is the loss stop, tightened from -5 percent to
-3 percent. See `STRATEGY.md` for the lineage, the measured
scenario table, and the honest limits.

[![make.fun bounty](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/c/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![make.fun rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/littlepxyek-crypto/btc-ledger-tight-stop/rank.svg)](https://make.fun/c/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![make.fun reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/littlepxyek-crypto/btc-ledger-tight-stop/reward.svg)](https://make.fun/c/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
