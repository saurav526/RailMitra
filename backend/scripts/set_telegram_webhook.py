"""Register the RailMitra Telegram webhook with Bot API."""

import argparse
import os
import sys

import httpx


def main() -> None:
    parser = argparse.ArgumentParser(description="Set Telegram Bot webhook URL.")
    parser.add_argument("--url", required=True, help="Public HTTPS webhook URL")
    args = parser.parse_args()

    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    secret = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
    if not token:
        print("ERROR: TELEGRAM_BOT_TOKEN is not set", file=sys.stderr)
        sys.exit(1)

    resp = httpx.post(
        f"https://api.telegram.org/bot{token}/setWebhook",
        json={"url": args.url, "secret_token": secret},
        timeout=10.0,
    )
    print(resp.status_code, resp.text)


if __name__ == "__main__":
    main()
