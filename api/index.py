"""DTZ Channel Poster — Vercel serverless endpoint that posts to Telegram channels.

Routes (single dispatcher, same pattern as the DTZ AI Chat Bot):
  GET  /api/health  -> {"status": "online", "bot_configured": bool, "channels": [...]}
  POST /api/post    -> header X-Post-Key must match env POST_SECRET (fail-closed).
                       Body JSON: {"text": "...", "channels": ["-100...", ...]}
                       "channels" is optional; default = env CHANNEL_IDS
                       (comma-separated) or the main DTZ channel.
                       Sends via Telegram Bot API sendMessage using env
                       TELEGRAM_BOT_TOKEN. Returns per-channel results.
  anything else     -> 404

The bot token and the post secret live ONLY in Vercel environment variables.
They are never logged, never returned, and never accepted from anywhere else.
The bot must be an admin in every target channel.
"""
import json
import os
import urllib.error
import urllib.request

DEFAULT_CHANNELS = ["-1002823129342"]  # DarkTechZone2 (main)
MAX_TEXT = 4096


def _env(name):
    return (os.environ.get(name) or "").strip()


def _channels():
    raw = _env("CHANNEL_IDS")
    if raw:
        return [c.strip() for c in raw.split(",") if c.strip()]
    return list(DEFAULT_CHANNELS)


def _send_message(token, chat_id, text):
    """Call Bot API sendMessage. Returns (ok, detail). Never raises."""
    url = "https://api.telegram.org/bot" + token + "/sendMessage"
    payload = json.dumps({"chat_id": chat_id, "text": text}).encode("utf-8")
    req = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            data = json.loads(e.read().decode("utf-8"))
            return False, data.get("description") or ("HTTP " + str(e.code))
        except Exception:
            return False, "HTTP " + str(e.code)
    except Exception as e:
        return False, type(e).__name__
    if data.get("ok"):
        return True, (data.get("result") or {}).get("message_id")
    return False, data.get("description") or "unknown error"


def handle(method, path, headers, body_bytes):
    """Pure request handler (testable without a server).

    Returns (status_code, dict).
    """
    headers = {k.lower(): v for k, v in (headers or {}).items()}

    if method == "GET" and path == "/api/health":
        return 200, {
            "status": "online",
            "bot_configured": bool(_env("TELEGRAM_BOT_TOKEN")),
            "post_key_configured": bool(_env("POST_SECRET")),
            "channels": _channels(),
        }

    if method == "POST" and path == "/api/post":
        secret = _env("POST_SECRET")
        if not secret:
            return 503, {"ok": False, "error": "POST_SECRET is not configured"}
        if headers.get("x-post-key", "") != secret:
            return 401, {"ok": False, "error": "invalid post key"}
        token = _env("TELEGRAM_BOT_TOKEN")
        if not token:
            return 503, {"ok": False, "error": "TELEGRAM_BOT_TOKEN is not configured"}
        try:
            body = json.loads(body_bytes.decode("utf-8") or "{}")
        except Exception:
            return 400, {"ok": False, "error": "body must be JSON"}
        text = (body.get("text") or "").strip()
        if not text:
            return 400, {"ok": False, "error": "text is required"}
        if len(text) > MAX_TEXT:
            return 400, {"ok": False, "error": "text too long (max 4096)"}
        targets = body.get("channels") or _channels()
        if not isinstance(targets, list) or not targets:
            return 400, {"ok": False, "error": "channels must be a non-empty list"}
        results = []
        for chat_id in targets:
            ok, detail = _send_message(token, str(chat_id), text)
            entry = {"channel": str(chat_id), "ok": ok}
            if ok:
                entry["message_id"] = detail
            else:
                entry["error"] = detail
            results.append(entry)
        return 200, {"ok": all(r["ok"] for r in results), "results": results}

    return 404, {"ok": False, "error": "not found"}


# --- Vercel entrypoint -------------------------------------------------------
try:
    from http.server import BaseHTTPRequestHandler

    class handler(BaseHTTPRequestHandler):
        def _dispatch(self, method):
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            path = self.path.split("?")[0].rstrip("/") or "/"
            if path == "/api":
                path = "/api/health"
            status, payload = handle(method, path, dict(self.headers), body)
            data = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def log_message(self, *args):  # keep logs clean, no request details
            pass

except Exception:  # pragma: no cover - import guard for non-server contexts
    handler = None
