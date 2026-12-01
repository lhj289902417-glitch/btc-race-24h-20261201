# Two-clock trend rider for cbBTC on 1-minute bars.
#
# Idea: 1-minute noise is far smaller than a round trip's cost (about 26-40 bps
# in fees, slippage and pool impact), so this bot never scalps the noise. It
# only rides multi-hour trends, and only when two independent clocks agree the
# trend is up:
#
#   clock 1 (slow momentum): a fast EMA (70 bars) above a slow EMA (210 bars),
#   clock 2 (trailing return): the close at least 15 bps above the close 120
#   bars ago.
#
# Entry: flat, both clocks bullish -> buy with all the cash (one position, long
# only). The entry test is a level test, not a cross, so a trend that is already
# under way when the EMAs finish warming up is still entered, and a buy the
# market refuses is retried on the next bar while the clocks stay bullish.
#
# Exit: holding, and either the fast EMA crosses back under the slow EMA,
# or the close falls 200 bps below the highest close since entry (trailing
# guard), or the position is worth 300 bps under its cost (hard stop). The
# exit used to wait for both clocks to turn bearish together, but the 120-bar
# trailing return lags the EMA turn by hours, so the bot kept riding a
# falling market after momentum had already flipped; the trailing-return
# clock now only gates entries. The whole position is sold at once. Any exit
# reason that stays true is retried on the next bar if a sell is refused.
#
# Everything is integer arithmetic on the bars' raw prices (no floats, no clock,
# no environment, no randomness), so two runs on the same bars give the same
# orders byte for byte. The only order fields are the ones the protocol needs;
# max_slippage_bps is 100 (1% past the close the order was decided on).

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# --- strategy constants (bars are 1 minute) -------------------------------
FAST_SPAN = 70        # fast EMA span, in bars
SLOW_SPAN = 210       # slow EMA span, in bars
LOOKBACK_BARS = 120   # trailing-return lookback, in bars
ENTRY_RETURN_BPS = 15  # close must beat the lookback close by this much to enter
TRAIL_BPS = 200       # exit when the close is this far under the peak since entry
STOP_BPS = 300        # exit when the position is worth this far under its cost
MAX_SLIPPAGE_BPS = 100
EMA_SCALE = 1000      # fixed-point scale for the EMAs (raw price units * 1000)


class TrendRider:
    """Keeps the two clocks and the position's peak; decides one reply's orders."""

    def __init__(self):
        self.closes = []          # raw closes, oldest first
        self.fast_ema = None      # fast EMA, scaled by EMA_SCALE
        self.slow_ema = None      # slow EMA, scaled by EMA_SCALE
        self.peak = None          # highest raw close since entry (None while flat)

    def _feed(self, close):
        """Fold one bar's close into the clocks (warm-up bars included)."""
        self.closes.append(close)
        scaled = close * EMA_SCALE
        if self.fast_ema is None:
            self.fast_ema = scaled
            self.slow_ema = scaled
            return
        # Integer EMA step: ema += (close - ema) * 2 // (span + 1), in scaled units.
        self.fast_ema += (scaled - self.fast_ema) * 2 // (FAST_SPAN + 1)
        self.slow_ema += (scaled - self.slow_ema) * 2 // (SLOW_SPAN + 1)

    def _trailing_return_bullish(self, close):
        """True when the close beats the lookback close by ENTRY_RETURN_BPS or more."""
        then = self.closes[-LOOKBACK_BARS - 1]
        return (close - then) * 10000 >= ENTRY_RETURN_BPS * then

    def on_batch(self, state, batch):
        close = state.close(SYMBOL)
        if close is None:
            return []
        self._feed(close)

        # No orders on a warm-up batch, and none before both clocks have history.
        if state.warming_up:
            return []
        if len(self.closes) <= max(SLOW_SPAN, LOOKBACK_BARS):
            return []

        holding = state.positions.get(SYMBOL)
        ema_bullish = self.fast_ema > self.slow_ema

        if holding is None:
            if ema_bullish and self._trailing_return_bullish(close):
                spend = state.cash
                if spend < int(state.hello["fees"]["min_notional_quote_units"]):
                    return []
                self.peak = close
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": spend,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []

        # Holding: track the peak, then test the three exit reasons.
        if self.peak is None or close > self.peak:
            self.peak = close
        ema_bearish = not ema_bullish
        trailed_off = (self.peak - close) * 10000 >= TRAIL_BPS * self.peak
        value = state.value(SYMBOL, holding.qty)
        stopped_out = value * 10000 <= holding.cost * (10000 - STOP_BPS)
        if ema_bearish or trailed_off or stopped_out:
            self.peak = None
            return [{"side": "sell", "symbol": SYMBOL, "qty": holding.qty,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []


def main():
    rider = TrendRider()
    makefun_bars.run(rider.on_batch)


if __name__ == "__main__":
    main()
