# DTZ Channel Poster

A tiny Vercel serverless endpoint that posts messages to Dark Tech Zone
Telegram channels through a bot. Built so daily social posts can reach
Telegram without anyone pasting tokens into chats or scripts.

## Endpoints

- `GET /api/health` — status, whether the bot token / post key are configured,
  and the default channel list. Never exposes secrets.
- `POST /api/post` — header `X-Post-Key: <POST_SECRET>`, JSON body
  `{"text": "...", "channels": ["-1002823129342"]}` (`channels` optional).
  Returns per-channel results with Telegram message IDs.

## Setup (owner only)

1. Create the bot with @BotFather and add it as **admin** in every channel
   it should post to.
2. In Vercel → this project → Settings → Environment Variables, set:
   - `TELEGRAM_BOT_TOKEN` — the bot token
   - `POST_SECRET` — any long random string (callers send it as `X-Post-Key`)
   - `CHANNEL_IDS` — optional, comma-separated channel IDs
3. Redeploy, then open `/api/health` — `bot_configured` and
   `post_key_configured` should both be `true`.

Dark Tech Zone — Learn. Build. Secure.
