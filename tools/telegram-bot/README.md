# HempCoin announcement bot

Watches the explorer and posts to a Telegram channel and to X: mega and wildcard jackpot blocks, wallets asleep since 2019 waking up, quantum vault milestones, claim milestones, and a daily recap. It never posts prices, market caps or anything about returns.

## Setup

1. Make a Telegram bot with @BotFather, add it to your channel as an admin, and put the token and channel in `bot.env` (copy `bot.env.example`).
2. For X, create a project at developer.x.com with read and write access and paste the four keys. Leave them blank to skip X.
3. Run it with `DRY_RUN=1` first to see what it would post, then set `DRY_RUN=0`.

```
python3 thc_bot.py --env bot.env
```

To keep it running on the explorer server, copy `thc-bot.service.example` to `/etc/systemd/system/thc-bot.service`, then `systemctl enable --now thc-bot`.

The first run only records where things stand, so it never floods the channel with old events.
