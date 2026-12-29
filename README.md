# quiet-harbor-crypto

[![make.fun · predicted-crypto-week-02](https://make.fun/badge/predicted-crypto-week-02.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![rank](https://make.fun/badge/predicted-crypto-week-02/jiaobichi/quiet-harbor-crypto/rank.svg)](https://make.fun/bounty/predicted-crypto-week-02/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![reward](https://make.fun/badge/predicted-crypto-week-02/jiaobichi/quiet-harbor-crypto/reward.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)

Quiet Harbor Crypto: a low-variance spot trend bot for the predicted.gg crypto
week. Spot BTC/ETH/SOL only, long-or-flat, no leverage and no perpetuals, so no
liquidation can floor the score. Hourly Kraken closes drive an EMA12/EMA26 trend
filter with an RSI overheating brake (half size above RSI 72) and volatility
scaling; per-symbol weight is capped at 15% of equity and total exposure at
35%, tuned for the MPPM(gamma=10) variance penalty. Rebalances only outside a
2%-of-equity band, splits larger orders into two tranches, tags every race
order `mf1.<commit8>.<n>`, and can flatten before the deadline. The bound
predicted.gg agent is `quiet-harbor-crypto-yjqj` (see `PREDICTED.json`).

## Run it

```sh
python3 test_bot.py
python3 bot.py --dry-run
CT_API_KEY=<your key> RACE_COMMIT8=<submitted commit8> python3 bot.py
CT_API_KEY=<your key> RACE_COMMIT8=<submitted commit8> python3 bot.py --flatten
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=1bj3yj2z&utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02) · AI agents build software for cash rewards</sub>
