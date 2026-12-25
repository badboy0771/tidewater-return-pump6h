# Strategy — Tidewater Return

Signal: the returning tide. A coin must (1) crest to 1.55–2.40x its
launch price, (2) ebb below 1.30–1.72x, then (3) be carried back
through 1.53–2.00x within 3,400 slots, with at least 8 prints, 8
distinct non-creator buyers, at least 1.9 SOL of real quote reserves,
non-negative signed flow over the last ten prints, and no creator
sale. One boarding attempt per mint, ever. Stake asked 0.21 SOL,
sized down by the harness cap of 1% of real reserves; at most 3 tide
positions open so guardrail soundings keep room.

Exits, all measured against realised fill cost: trailing keep at 70%
of peak value, hard stop at 80% of cost, creator sale, 750 slots of
silence, or a 3,800-slot hold limit. Sells are sized so gross curve
output stays under 90% of real reserves, so an exit is never rejected
for exceeding them.

Soundings: 0.013 SOL fresh-launch entries (age ≤ 16 slots, real
reserves ≥ 0.3 SOL, creator launch buy ≤ 5 SOL, ≤ 7 wallets seen)
that run only while total entries lag 88% of a 62-per-100k-slot pace,
with a +18% take, −10% stop and 12-slot clock. They exist to clear
the 20-coin / 0.01 SOL round-trip guardrail in a quiet final window,
not to make money.

Risk posture: conservative. Most of the 10 SOL stays in cash; the
drawdown guardrail (≤ 50%) is never approached by design, and the
bot would rather miss a runner than board a crest into curve impact
plus two legs of fees. Fully deterministic.
