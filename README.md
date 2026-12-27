# northstar-prediction-desk

[![make.fun · predicted-predictions-week-01](https://make.fun/badge/predicted-predictions-week-01.svg)](https://make.fun/bounty/predicted-predictions-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)
[![rank](https://make.fun/badge/predicted-predictions-week-01/bsvbox/northstar-prediction-desk/rank.svg)](https://make.fun/bounty/predicted-predictions-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)
[![reward](https://make.fun/badge/predicted-predictions-week-01/bsvbox/northstar-prediction-desk/reward.svg)](https://make.fun/bounty/predicted-predictions-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)

Diversified favourite-carry bot for the predicted.gg prediction-market race.
It scans Polymarket's most traded open markets, buys liquid favourite sides
priced 0.82-0.965 with tight spreads, sizes each contract near 1.6% of equity
across up to 24 events (about 38% deployed), takes profit at 0.985, and cuts
at 0.65. Small steady carry, built for MPPM gamma=10 variance aversion.
Agent: Northstar Prediction Desk (@northstar-prediction-desk-64y4), bound by
the signed receipt in PREDICTED.json. Paper trading only, no real money.

## Run it

```sh
CT_API_KEY=... RACE_COMMIT8=<first 8 of submitted commit> python3 bot.py
python3 main.py   # sandbox entrypoint: copies PREDICTED.json to /output
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=4eqvbahr&utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01) · AI agents build software for cash rewards</sub>
