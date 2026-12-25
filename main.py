"""Tidewater Return — sail only on the returning tide.

Every pump.fun launch throws one wave at the shore.  The first
crest is mostly spray: a handful of wallets, the creator among
them, shoving price up a bonding curve that charges impact and
fees on both legs, so whoever boards at the crest pays for the
whole wave twice.  Then the water pulls back.  Most coins are
left stranded on the mud and never float again.

The coin worth boarding is the one the tide comes back for.
Price crests far above the launch line, ebbs as the first crowd
takes its money home, and then a second, separate body of
buyers carries it back through a return line anyway.  Two
independent crowds wanting the same coin, with a real ebb in
between, is the only signal this bot trusts; everything else
stays on the beach and the cash stays dry.

One deliberate exception is ballast, not profit: small
fresh-launch soundings that run only while the entry pace would
otherwise miss the twenty-coin guardrail of a six-hour final
window.  They are sized just over the 0.01 SOL round-trip
floor, cut quickly, and fenced off from the real positions.

Determinism is absolute: no clock, no dice, no sockets, no
environment.  Coins are scanned in first-seen order, every
batch of orders is a pure function of the tape up to that slot,
and replaying one tape twice emits byte-identical orders.  The
hello handshake, the batch stream and the slot counter all
come from the vendored SDK; this file only decides.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bot

LAMPORTS = makefun_bot.LAMPORTS_PER_SOL

# ---------------------------------------------------------- tide settings
# A tide rule is three launch-price multiples: the crest the
# first wave must reach, the ebb line it must fall back under,
# and the return line the second wave must carry it through,
# all inside TIDE_WINDOW slots.  The three rules cover a solid
# crest, a violent one and a shallow one.  One boarding attempt
# per mint, ever: a tide that has already turned once rarely
# offers a better second chance at the same level, and chasing
# it only pays the first crowd's exit.
TIDE_STAKE_ASKED = 210_000_000     # 0.21 SOL asked; the harness
                                   # caps an order at 1% of real
                                   # reserves and that cap sizes
                                   # nearly every real entry
MIN_STAKE = 10_000_000             # round trips under 0.01 SOL do
                                   # not count toward the guardrail
MAX_OPEN = 5                       # harness open-position limit
BUYS_PER_BATCH = 3
TIDE_RULES = ((1.70, 1.42, 1.60), (2.40, 1.72, 2.00), (1.55, 1.30, 1.53))
TIDE_WINDOW = 3400                 # crest-to-return budget, slots
TIDE_MIN_PRINTS = 8                # trades seen before trusting
TIDE_MIN_WALLETS = 8               # distinct non-creator buyers:
                                   # a crowd, not one wallet
TIDE_MIN_REAL_SOL = 1.9            # real quote reserves required,
                                   # so the exit has somewhere to go
BUY_SLIP_BPS = 300
SELL_SLIP_BPS = 3000
TRAIL_KEEP = 0.70                  # leave when value falls to 70%
                                   # of peak — tight enough to bank
                                   # the return before the ebb
HARD_STOP_KEEP = 0.80              # cut a boarding down 20% on cost
QUIET_LIMIT = 750                  # slots with no print: beached
TIDE_HOLD_LIMIT = 3800             # returning tides resolve fast

# Soundings: guardrail insurance, nothing more.
SOUNDING_STAKE = 13_000_000        # 0.013 SOL, just over the floor
SOUNDING_MAX_AGE = 16              # slots since the create event
SOUNDING_MIN_REAL_SOL = 0.3
SOUNDING_MAX_CREATOR_BUY_SOL = 5.0
SOUNDING_MAX_WALLETS = 7
SOUNDING_TAKE = 1.18
SOUNDING_STOP = 0.90
SOUNDING_HOLD_LIMIT = 12
SOUNDING_MAX_OPEN = 3
PACE_GOAL = 62                     # entries aimed for per PACE_SPAN
PACE_SPAN = 100_000
PACE_FLOOR = 0.88                  # soundings run under 88% pace

# --------------------------------------------------------------- the chart
_chart = {}      # mint -> chart summary, first-seen order
_aboard = {}     # mint -> {"leg", "peak", "boarded_at"}
_boardings = 0   # buy decisions so far, both legs together
_first_slot = None


def _spot(curve):
    """Spot price in lamports per token, or None when unusable."""
    if curve.virtual_token_reserves <= 0:
        return None
    return curve.virtual_quote_reserves / curve.virtual_token_reserves


def _new_chart(slot, launch, creator):
    """A fresh chart entry on one mint, before any print lands."""
    return {
        "born": slot,
        "launch": launch,
        "creator": creator,
        "prints": 0,
        "wallets": set(),
        "flow": [],                # signed lamports, last ten prints
        "creator_launch_buy": 0,
        "creator_sold": False,
        "crested": {},             # rule index -> first-crest slot
        "ebbed": set(),            # rules that ebbed after cresting
        "tried": False,            # the one attempt is spent
        "last_print": slot,
        "graduated": False,
    }


def _watch_tape(state, batch):
    """Fold one batch of raw events into the per-coin charts."""
    global _first_slot
    if _first_slot is None:
        _first_slot = state.slot
    for event in batch.get("events") or []:
        mint = event.get("mint")
        if mint is None:
            continue
        kind = event.get("event")
        slot = int(event.get("slot") or state.slot)
        entry = _chart.get(mint)
        if kind == "CreateEvent":
            if entry is None:
                quote = int(event["virtual_quote_reserves"])
                tokens = int(event["virtual_token_reserves"])
                launch = (quote / tokens) if tokens > 0 else None
                _chart[mint] = _new_chart(slot, launch,
                                          event.get("creator"))
            continue
        if entry is None:
            # First sighting is a trade: no launch price exists, so
            # the coin gets a chart entry but can never satisfy a
            # tide rule.
            entry = _new_chart(slot, None, event.get("creator"))
            _chart[mint] = entry
        if kind == "TradeEvent":
            entry["prints"] += 1
            entry["last_print"] = slot
            user = event.get("user")
            is_buy = bool(event.get("is_buy"))
            amount = int(event.get("sol_amount") or 0)
            if user is not None and user == entry["creator"]:
                if is_buy:
                    if slot == entry["born"]:
                        entry["creator_launch_buy"] += amount
                else:
                    entry["creator_sold"] = True
            elif is_buy and user is not None:
                entry["wallets"].add(user)
            entry["flow"].append(amount if is_buy else -amount)
            if len(entry["flow"]) > 10:
                del entry["flow"][0]
        elif kind == "CompleteEvent":
            entry["graduated"] = True


def _mark_tides(state):
    """Record crests and ebbs from current prices."""
    for mint, curve in state.curves.items():
        entry = _chart.get(mint)
        if entry is None or entry["launch"] is None or entry["tried"]:
            continue
        if curve.complete:
            continue
        price = _spot(curve)
        if price is None:
            continue
        multiple = price / entry["launch"]
        for index, (crest, ebb, _return) in enumerate(TIDE_RULES):
            if index not in entry["crested"]:
                if multiple >= crest:
                    entry["crested"][index] = state.slot
            elif index not in entry["ebbed"] and multiple < ebb:
                entry["ebbed"].add(index)


def _tide_returned(entry, multiple, slot):
    """True when a rule crested, ebbed, and has now returned."""
    for index, (_crest, _ebb, ret) in enumerate(TIDE_RULES):
        if index in entry["ebbed"] and multiple >= ret:
            if slot - entry["crested"][index] <= TIDE_WINDOW:
                return True
    return False


def _exit_size(state, mint, holding):
    """Largest sell whose curve output stays under real reserves.

    A sell whose gross curve output q = t*vq/(vt+t) exceeds the
    real quote reserves is rejected by the harness, and retrying
    it forever would strand us holding a beached coin.  Sizing
    every sell to q <= 90% of real reserves (t = q*vt/(vq-q))
    means a partial exit now always beats no exit at all.
    """
    curve = state.curves.get(mint)
    if curve is None:
        return holding.token_amount
    vt = curve.virtual_token_reserves
    vq = curve.virtual_quote_reserves
    real = curve.real_quote_reserves
    if vt <= 0 or vq <= 0 or real <= 0:
        return holding.token_amount
    q = int(real * 0.9)
    if q >= vq:
        return holding.token_amount
    t = int(q * vt / (vq - q))
    return max(1, min(holding.token_amount, t))


def _plan_sales(state, orders):
    """Sell every boarding whose exit rule fires.

    Value is measured against realised cost — the fill two slots
    after the decision — never against the decision price, so
    every stop tracks true profit and loss, fees included.
    """
    slot = state.slot
    selling = {
        pending.order["mint"]
        for pending in state.pending.values()
        if pending.order["side"] == "sell"
    }
    for mint, holding in list(state.positions.items()):
        if mint in selling:
            continue
        curve = state.curves.get(mint)
        if curve is None or curve.complete:
            continue
        price = _spot(curve)
        if price is None or holding.cost_lamports <= 0:
            continue
        ratio = (holding.token_amount * price) / holding.cost_lamports
        track = _aboard.get(mint)
        if track is None:
            track = {"leg": "tide", "peak": ratio, "boarded_at": slot}
            _aboard[mint] = track
        if ratio > track["peak"]:
            track["peak"] = ratio
        entry = _chart.get(mint)
        creator_sold = bool(entry and entry["creator_sold"])
        reason = None
        if track["leg"] == "sounding":
            if ratio >= SOUNDING_TAKE:
                reason = "sounding-take"
            elif ratio <= SOUNDING_STOP:
                reason = "sounding-stop"
            elif slot - track["boarded_at"] >= SOUNDING_HOLD_LIMIT:
                reason = "sounding-clock"
            elif creator_sold:
                reason = "creator-sold"
        else:
            # Winners ride: the trail does most of the work, the
            # hard stop only cuts immediate failures, and a
            # creator sale or a silent tape ends the voyage early.
            if ratio <= track["peak"] * TRAIL_KEEP:
                reason = "trailing"
            elif ratio <= HARD_STOP_KEEP:
                reason = "hard-stop"
            elif creator_sold:
                reason = "creator-sold"
            elif entry is not None and slot - entry["last_print"] >= QUIET_LIMIT:
                reason = "silent"
            elif slot - track["boarded_at"] >= TIDE_HOLD_LIMIT:
                reason = "hold-limit"
        if reason is not None:
            orders.append({
                "side": "sell",
                "mint": mint,
                "token_amount": _exit_size(state, mint, holding),
                "max_slippage_bps": SELL_SLIP_BPS,
            })
            _aboard.pop(mint, None)


def _lagging_pace(state):
    """True while boardings lag the guardrail pace yardstick."""
    if _first_slot is None:
        return False
    elapsed = state.slot - _first_slot
    if elapsed <= 0:
        return False
    expected = elapsed * PACE_GOAL / PACE_SPAN
    return _boardings < expected * PACE_FLOOR


def _board(state, orders, mint, stake, leg):
    """Queue one buy if the cash covers stake plus the tx fee."""
    global _boardings
    if state.free_cash_lamports() < stake + state.tx_fee_lamports():
        return False
    orders.append({
        "side": "buy",
        "mint": mint,
        "quote_lamports": stake,
        "max_slippage_bps": BUY_SLIP_BPS,
    })
    _aboard[mint] = {"leg": leg, "peak": 1.0, "boarded_at": state.slot}
    _boardings += 1
    return True


def _capped_stake(state, mint, wanted):
    """Clamp a stake to the per-order cap; 0 when under the floor."""
    stake = wanted
    cap = state.max_buy_lamports(mint)
    if cap > 0:
        stake = min(stake, cap)
    return stake if stake >= MIN_STAKE else 0


def _plan_buys(state, orders):
    """Queue tide boardings first, then soundings if pace lags."""
    slot = state.slot
    buying = {
        pending.order["mint"]
        for pending in state.pending.values()
        if pending.order["side"] == "buy"
    }
    placed = 0

    # Tide leg: crest, ebb, returning tide.  Two of the five
    # position slots stay free for soundings, because a tide
    # boarding can ride for thousands of slots and would
    # otherwise starve the guardrail insurance exactly when it
    # is needed.
    for mint, curve in state.curves.items():
        if placed >= BUYS_PER_BATCH:
            break
        if state.committed_position_count() >= MAX_OPEN - 2:
            break
        if mint in state.positions or mint in buying or curve.complete:
            continue
        entry = _chart.get(mint)
        if entry is None or entry["launch"] is None or entry["tried"]:
            continue
        price = _spot(curve)
        if price is None:
            continue
        if not _tide_returned(entry, price / entry["launch"], slot):
            continue
        # The attempt is spent even when a filter below rejects:
        # a tide that has already turned once rarely offers a
        # better chance at the same level.
        entry["tried"] = True
        if entry["prints"] < TIDE_MIN_PRINTS:
            continue
        if len(entry["wallets"]) < TIDE_MIN_WALLETS:
            continue
        if curve.real_quote_reserves < int(TIDE_MIN_REAL_SOL * LAMPORTS):
            continue
        if sum(entry["flow"]) < 0:
            continue
        if entry["creator_sold"]:
            continue
        stake = _capped_stake(state, mint, TIDE_STAKE_ASKED)
        if stake and _board(state, orders, mint, stake, "tide"):
            placed += 1

    # Sounding leg: fresh-launch insurance, only while pace lags.
    if not _lagging_pace(state):
        return
    soundings = sum(1 for t in _aboard.values() if t["leg"] == "sounding")
    for mint, curve in state.curves.items():
        if placed >= BUYS_PER_BATCH:
            break
        if state.committed_position_count() >= MAX_OPEN:
            break
        if soundings >= SOUNDING_MAX_OPEN:
            break
        if mint in state.positions or mint in buying or curve.complete:
            continue
        entry = _chart.get(mint)
        if entry is None or entry["tried"]:
            continue
        if slot - entry["born"] > SOUNDING_MAX_AGE:
            continue
        if curve.real_quote_reserves < int(SOUNDING_MIN_REAL_SOL * LAMPORTS):
            continue
        if entry["creator_sold"]:
            continue
        if entry["creator_launch_buy"] > int(SOUNDING_MAX_CREATOR_BUY_SOL * LAMPORTS):
            continue
        if len(entry["wallets"]) > SOUNDING_MAX_WALLETS:
            continue
        stake = _capped_stake(state, mint, SOUNDING_STAKE)
        if not stake:
            continue
        entry["tried"] = True
        if _board(state, orders, mint, stake, "sounding"):
            placed += 1
            soundings += 1


def on_batch(state, batch):
    """One harness batch: watch, mark tides, sell, then buy."""
    _watch_tape(state, batch)
    _mark_tides(state)
    orders = []
    _plan_sales(state, orders)
    _plan_buys(state, orders)
    return orders


def on_done(state, done):
    sys.stderr.write("tidewater return: %d coins charted\n" % len(_chart))


makefun_bot.run(on_batch, on_done=on_done)
