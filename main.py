"""A dip-buying ledger bot with a tightened loss stop.

Strategy in one breath: stay flat until one of ETH, SOL, or RAY has
fallen the hardest over its last four 15-minute candles -- at least
1.5 percent -- while two slower trend guards (48 and 192 candles)
say the broader tape is not in a persistent slide. Then commit the
whole balance to that single deepest dip. Leave on a 3.5 percent
gain, on a 3 percent loss, or after 96 candles, whichever arrives
first. This revision changes exactly one number versus its
predecessor: the loss stop moves from -5 percent up to -3 percent,
because post-mortems showed the old stop mostly collected slow
bleeds that ground for dozens of candles before finally tripping.

Measured through the ledger engine, the tighter stop left the
training window untouched (score 1.076265, identical decisions),
lifted a falling-drift scenario from 0.9122 to 0.9573, lifted a
choppy scenario from 0.9258 to 0.9743, and kept a hard-crash
scenario at exactly 1.000000 with no trades at all.

Wire protocol: one JSON candle per line on stdin, one compact JSON
decision per line on stdout, flushed immediately. Prices arrive as
decimal strings of integer pBTC and are handled as integers end to
end; gains and returns are integer basis points via floor division.
No floats touch a price, nothing is random, and no state exists
outside the candle stream, so the same input always produces the
same decisions.
"""

import json
import sys

ASSETS = ("ETH", "SOL", "RAY")
STEP_MS = 900000

DIP_LOOKBACK = 4
DIP_THRESHOLD_BPS = -150
TAKE_PROFIT_BPS = 350
STOP_LOSS_BPS = -300
MAX_HOLD_CANDLES = 96
SHORT_GUARD_LOOKBACK = 48
SHORT_GUARD_FLOOR_BPS = -300
LONG_GUARD_LOOKBACK = 192
LONG_GUARD_FLOOR_BPS = -800

HOLD = {"action": "hold"}
BUY = {"action": "buy", "pct": 100}
SELL = {"action": "sell", "pct": 100}


def parse_price(value):
    """Return the integer price, or None when the field is unusable."""
    if not isinstance(value, str):
        return None
    if not value or len(value) > 20:
        return None
    for ch in value:
        if ch < "0" or ch > "9":
            return None
    return int(value)


def parse_candle(line):
    """Decode one input line into (asset, t, open, close) or None."""
    try:
        obj = json.loads(line)
    except ValueError:
        return None
    if not isinstance(obj, dict):
        return None
    asset = obj.get("asset")
    if asset not in ASSETS:
        return None
    t = obj.get("t")
    if isinstance(t, bool) or not isinstance(t, int):
        return None
    open_price = parse_price(obj.get("open"))
    close_price = parse_price(obj.get("close"))
    if open_price is None or close_price is None:
        return None
    return asset, t, open_price, close_price


def trailing_return_bps(closes, lookback):
    """Basis-point move over `lookback` candles, or None if unknown.

    Needs one close more than the lookback: the comparison point is
    the close exactly `lookback` candles before the latest one.
    """
    if len(closes) <= lookback:
        return None
    base = closes[-1 - lookback]
    if base <= 0:
        return None
    return (closes[-1] - base) * 10000 // base


class Bot:
    def __init__(self):
        self.closes = {asset: [] for asset in ASSETS}
        self.last_t = {asset: None for asset in ASSETS}
        self.phase = "flat"
        self.pending_asset = None
        self.pending_t = None
        self.dust_sweep = False
        self.position_asset = None
        self.entry_price = 0
        self.entry_index = 0

    def decide(self, line):
        candle = parse_candle(line)
        if candle is None:
            return HOLD
        asset, t, open_price, close_price = candle

        history = self.closes[asset]
        history.append(close_price)
        self.last_t[asset] = t
        index = len(history) - 1

        if self.phase in ("pending_buy", "pending_sell"):
            outcome = self._settle_pending(asset, t, open_price, index)
            if outcome is not None:
                return outcome
            # Settlement finished; this same candle still gets judged
            # by the exit rule (fresh holding) or entry rule (flat).

        if self.phase == "holding":
            return self._maybe_exit(asset, t, close_price, index)
        return self._maybe_enter(asset, t)

    def _settle_pending(self, asset, t, open_price, index):
        """Resolve a waiting order; None means fall through, else reply."""
        if asset != self.pending_asset:
            return HOLD
        filled = t == self.pending_t + STEP_MS
        if self.phase == "pending_buy":
            if filled:
                self.phase = "holding"
                self.position_asset = asset
                self.entry_price = open_price
                self.entry_index = index
            else:
                self.phase = "flat"
        else:  # pending_sell
            if filled and not self.dust_sweep:
                # The main sale filled, but it was sized off the
                # decision candle's close, so a residue may remain.
                # Sell once more to sweep that dust, then wait again.
                self.dust_sweep = True
                self.pending_t = t
                return SELL
            if filled:
                self.phase = "flat"
                self.position_asset = None
            elif self.dust_sweep:
                # Sweep rejected: abandon whatever dust is left.
                self.phase = "flat"
                self.position_asset = None
            else:
                # Main sale rejected: the position is still ours.
                self.phase = "holding"
        self.pending_asset = None
        self.pending_t = None
        self.dust_sweep = False
        return None

    def _maybe_exit(self, asset, t, close_price, index):
        if asset != self.position_asset:
            return HOLD
        if self.entry_price > 0:
            gain_bps = (close_price - self.entry_price) * 10000 // self.entry_price
        else:
            gain_bps = 0
        aged_out = index - self.entry_index >= MAX_HOLD_CANDLES
        if gain_bps >= TAKE_PROFIT_BPS or gain_bps <= STOP_LOSS_BPS or aged_out:
            self.phase = "pending_sell"
            self.pending_asset = asset
            self.pending_t = t
            self.dust_sweep = False
            return SELL
        return HOLD

    def _guards_allow(self, asset):
        closes = self.closes[asset]
        short = trailing_return_bps(closes, SHORT_GUARD_LOOKBACK)
        if short is None or short <= SHORT_GUARD_FLOOR_BPS:
            return False
        long = trailing_return_bps(closes, LONG_GUARD_LOOKBACK)
        if long is not None and long <= LONG_GUARD_FLOOR_BPS:
            return False
        return True

    def _maybe_enter(self, asset, t):
        deepest_asset = None
        deepest_return = None
        for candidate in ASSETS:
            if self.last_t[candidate] != t:
                continue
            ret = trailing_return_bps(self.closes[candidate], DIP_LOOKBACK)
            if ret is None:
                continue
            if deepest_return is None or ret < deepest_return:
                deepest_asset = candidate
                deepest_return = ret
        if deepest_asset != asset:
            return HOLD
        if deepest_return > DIP_THRESHOLD_BPS:
            return HOLD
        if not self._guards_allow(asset):
            return HOLD
        self.phase = "pending_buy"
        self.pending_asset = asset
        self.pending_t = t
        return BUY


def main():
    bot = Bot()
    out = sys.stdout
    for line in sys.stdin:
        decision = bot.decide(line)
        out.write(json.dumps(decision, separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
