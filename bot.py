from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from strategy import evaluate_market


def env_bool(name: str, default: bool = True) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def load_users(path: str = "users.json") -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        return []
    return [u for u in data if isinstance(u, dict) and u.get("enabled", False)]


def send_telegram(token: str, chat_id: str, text: str) -> None:
    if not token or not chat_id:
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = urllib.parse.urlencode(
        {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": "true",
        }
    ).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        resp.read()


def format_alert(
    user: dict,
    signal: str,
    symbol: str,
    timeframe: str,
    close: float,
    fast_sma: float,
    slow_sma: float,
    dry_run: bool,
) -> str:
    mode = "DRY-RUN" if dry_run else "LIVE-DISABLED"
    name = user.get("name") or user.get("id") or "user"
    risk_pct = user.get("max_risk_pct", 1.0)
    return (
        f"[{mode}] {signal} {symbol} ({timeframe})\n"
        f"User: {name} | Cap: {risk_pct}%\n"
        f"Close: {close:.4f} | SMA9: {fast_sma:.4f} | SMA21: {slow_sma:.4f}"
    )


def run_once(dry_run: bool = True) -> None:
    exchange_id = os.getenv("EXCHANGE_ID", "binance")
    symbol = os.getenv("SYMBOL", "BTC/USDT")
    timeframe = os.getenv("TIMEFRAME", "15m")
    token = os.getenv("TELEGRAM_TOKEN", "")
    broadcast_chat_id = os.getenv("TELEGRAM_CHAT_ID", "")

    result = evaluate_market(
        exchange_id=exchange_id,
        symbol=symbol,
        timeframe=timeframe,
    )

    print(
        f"tick symbol={result.symbol} tf={result.timeframe} "
        f"close={result.close:.4f} sma9={result.fast_sma:.4f} "
        f"sma21={result.slow_sma:.4f} signal={result.signal} dry_run={dry_run}"
    )

    if result.signal == "HOLD":
        return

    users = load_users("users.json")
    if not users and broadcast_chat_id:
        users = [{"id": "broadcast", "name": "Channel", "chat_id": broadcast_chat_id, "max_risk_pct": 0}]

    for user in users:
        chat_id = str(user.get("chat_id") or broadcast_chat_id or "")
        msg = format_alert(
            user=user,
            signal=result.signal,
            symbol=result.symbol,
            timeframe=result.timeframe,
            close=result.close,
            fast_sma=result.fast_sma,
            slow_sma=result.slow_sma,
            dry_run=dry_run,
        )
        print(f"DRY_ACTION -> {msg.replace(chr(10), ' | ')}")
        if chat_id and token:
            try:
                send_telegram(token=token, chat_id=chat_id, text=msg)
            except urllib.error.URLError as exc:
                print(f"telegram_error user={user.get('id')} err={exc}")


def main() -> None:
    dry_run = env_bool("DRY_RUN", default=True)
    once = env_bool("RUN_ONCE", default=False)
    poll_seconds = int(os.getenv("POLL_SECONDS", "300"))

    while True:
        try:
            run_once(dry_run=dry_run)
        except Exception as exc:
            print(f"loop_error err={exc}")
        if once:
            break
        time.sleep(poll_seconds)


if __name__ == "__main__":
    main()
