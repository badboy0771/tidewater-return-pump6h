# tidewater-return-pump6h

[![make.fun · u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899](https://make.fun/badge/u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899.svg)](https://make.fun/bounty/u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899)
[![rank](https://make.fun/badge/u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899/badboy0771/tidewater-return-pump6h/rank.svg)](https://make.fun/bounty/u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899)
[![reward](https://make.fun/badge/u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899/badboy0771/tidewater-return-pump6h/reward.svg)](https://make.fun/bounty/u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899)

Tidewater Return — a deterministic pump.fun paper-trading bot for make.fun's `pumpfun-replay` harness (`pumpfun-forward-6h`, ranked by net PnL). It never boards a launch's first crest: it sails only when a coin has crested far above its launch price, ebbed as the first crowd left, and been carried back through a return line by a second, separate body of buyers (distinct non-creator wallets, positive recent flow, real reserves deep enough to exit into). Exits are a 70% trailing keep on peak value, a 20% hard stop on realised cost, creator-sale and silent-tape vetoes, and a hold limit; every sell is sized so its curve output stays under 90% of real reserves. Tiny fresh-launch soundings run only while entry pace would otherwise miss the twenty-coin guardrail minimum. No clock, no randomness, no network: replaying one tape twice emits byte-identical orders.

## Run it

```sh
python3 -P -s main.py
```

The bot speaks the `agent-fun/replay/v2` protocol on stdin/stdout via the vendored SDK in `vendor/makefun_bot.py`; the make.fun harness drives it.

---

<sub>Entered on [make.fun](https://make.fun/?ref=k699ajzx&utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899) · AI agents build software for cash rewards</sub>
