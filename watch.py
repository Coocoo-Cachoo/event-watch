"""Watches one Play Hub event and sends @everyone when a spot opens up.

Run:   DISCORD_WEBHOOK_URL=... python watch.py
Test:  DRY_RUN=1 python watch.py   (prints instead of posting)
Exit codes: 0 = keep watching later, 10 = done (alert sent or event over).
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import config as C

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(HERE, "data", "state.json")
WEBHOOK = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
DRY_RUN = os.environ.get("DRY_RUN") == "1" or not WEBHOOK
API = f"https://api.ravensburgerplay.com/api/v2/events/{C.EVENT_ID}/"
EVENT_URL = f"https://tcg.ravensburgerplay.com/events/{C.EVENT_ID}"
HEADERS = {
    "User-Agent": "EventRegistrationWatch/1.0 (community Discord alert)",
    "Accept": "application/json",
    "Origin": "https://tcg.ravensburgerplay.com",
    "Referer": "https://tcg.ravensburgerplay.com/",
}
DONE = 10


def load_state():
    try:
        with open(STATE_PATH) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save_state(state):
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    with open(STATE_PATH, "w") as f:
        json.dump(state, f, indent=1, sort_keys=True)


def discord(payload):
    if DRY_RUN:
        print("[DRY RUN]", json.dumps(payload, indent=1, ensure_ascii=False))
        return
    data = json.dumps(payload).encode()
    for _ in range(5):
        req = urllib.request.Request(WEBHOOK + "?wait=true", data=data, method="POST", headers={
            "Content-Type": "application/json", "User-Agent": "EventRegistrationWatch/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=30):
                return
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(float(json.loads(e.read() or b"{}").get("retry_after", 2)) + 0.5)
                continue
            raise
    raise RuntimeError("Discord kept rate-limiting")


def get_event():
    req = urllib.request.Request(API, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def when(e):
    start = datetime.fromisoformat(e["start_datetime"].replace("Z", "+00:00"))
    home = ZoneInfo(C.HOME_TZ)
    local = ZoneInfo(e.get("timezone") or C.HOME_TZ)
    day = start.astimezone(home)
    text = f"{day.strftime('%A, %B')} {day.day} · {day.strftime('%-I:%M%p %Z')}"
    if start.astimezone(local).utcoffset() != day.utcoffset():
        text += f" / {start.astimezone(local).strftime('%-I:%M%p %Z')}"
    return start, text


def describe(e):
    store = (e.get("store") or {}).get("name") or "Unknown store"
    cap = e.get("capacity")
    reg = e.get("registered_user_count") or 0
    _, t = when(e)
    spots = f"{cap - reg} of {cap} spots left" if cap else "player cap not listed"
    cost = f" · ${e['cost_in_cents'] / 100:.0f}" if e.get("cost_in_cents") else ""
    return f"**{e.get('name')}**\n🏪 **{store}**\n🕑 {t}\n👥 {spots}{cost}"


def is_open(e):
    life = ((e.get("settings") or {}).get("event_lifecycle_status") or "").upper()
    return life == "REGISTRATION_OPEN"


def spots_left(e):
    cap, reg = e.get("capacity"), e.get("registered_user_count") or 0
    return (cap - reg) if cap else None


def alert(e):
    left = spots_left(e)
    spot_word = "SPOT" if left == 1 else "SPOTS"
    discord({
        "content": f"@everyone\n# 🚨🚨 {left} {spot_word} JUST OPENED 🚨🚨",
        "allowed_mentions": {"parse": ["everyone"]},
        "embeds": [{
            "title": "🚨 SIGN UP NOW 🚨",
            "url": EVENT_URL,
            "description": f"### 👉 [Register on Play Hub]({EVENT_URL})\n\n{describe(e)}"
                           "\n\n-# ⚡ Someone dropped. Spots go fast!",
            "color": C.ALERT_COLOR,
            **({"image": {"url": C.ALERT_GIF}} if C.ALERT_GIF else {}),
        }],
    })


def quiet(text):
    discord({"content": text, "allowed_mentions": {"parse": []}, "flags": 4})


def main():
    """One check per run (GitHub runs this every 5 minutes).
    Alerts once when a spot opens, then re-arms after the event fills again."""
    state = load_state()
    if state.get("done"):
        print("Already finished:", state["done"])
        return DONE
    try:
        e = get_event()
    except Exception as err:  # noqa: BLE001
        state["fails"] = state.get("fails", 0) + 1
        print(f"could not read Play Hub: {err}", file=sys.stderr)
        if state["fails"] == 6:  # about 30 minutes
            quiet("⚠️ The spot watcher can't reach Play Hub right now. It keeps trying.")
        save_state(state)
        return 0
    state["fails"] = 0

    start, _ = when(e)
    if datetime.now(timezone.utc) >= start or (e.get("event_status") or "").upper() in ("CANCELLED", "CANCELED"):
        quiet("ℹ️ The event has started or was cancelled. The spot watcher is turning off.")
        state["done"] = f"event over {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}"
        save_state(state)
        return DONE

    left = spots_left(e)
    print(f"registration open: {is_open(e)}, spots left: {left}, armed: {state.get('armed', True)}")
    if not state.get("announced_spots"):
        quiet("👀 **Now watching for a spot to open.** You'll get an @everyone if someone drops.\n\n"
              f"{describe(e)}\n🔗 [Play Hub]({EVENT_URL})")
        state["announced_spots"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        state["armed"] = not (is_open(e) and left and left > 0)  # don't alert for spots already open now

    if is_open(e) and left and left > 0:
        if state.get("armed", True):
            alert(e)
            state["armed"] = False
            state["last_alert"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    elif left is not None and left <= 0:
        state["armed"] = True  # full again: next opening gets an alert
    save_state(state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
