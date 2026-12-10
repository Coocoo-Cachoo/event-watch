"""Spot Watch: watches Play Hub events and sends @everyone whenever you can
register (registration opens, or a spot opens on a full event).

Run:   DISCORD_WEBHOOK_URL=... python watch.py
Test:  DRY_RUN=1 python watch.py   (prints instead of posting)
Exit codes: 0 = keep going, 10 = every event is over (turn the workflow off).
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
HEADERS = {
    "User-Agent": "SpotWatch/1.0 (community Discord alert)",
    "Accept": "application/json",
    "Origin": "https://tcg.ravensburgerplay.com",
    "Referer": "https://tcg.ravensburgerplay.com/",
}
ALL_DONE = 10


def now():
    return datetime.now(timezone.utc)


def stamp():
    return now().isoformat(timespec="seconds")


def load_state():
    try:
        with open(STATE_PATH) as f:
            state = json.load(f)
    except FileNotFoundError:
        state = {}
    # Older single-event state (before multiple events were supported).
    if "events" not in state:
        old = state
        state = {"events": {}}
        if old.get("announced_spots"):
            state["events"][str(C.EVENTS[0])] = {
                "announced": old["announced_spots"], "armed": old.get("armed", True), "ever_open": True}
    return state


def save_state(state):
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    with open(STATE_PATH, "w") as f:
        json.dump(state, f, indent=1, sort_keys=True)


def discord(payload):
    payload = dict(payload, username=C.BOT_NAME)
    if C.BOT_AVATAR:
        payload["avatar_url"] = C.BOT_AVATAR
    if DRY_RUN:
        print("[DRY RUN]", json.dumps(payload, indent=1, ensure_ascii=False))
        return
    data = json.dumps(payload).encode()
    for _ in range(5):
        req = urllib.request.Request(WEBHOOK + "?wait=true", data=data, method="POST", headers={
            "Content-Type": "application/json", "User-Agent": "SpotWatch/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=30):
                return
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(float(json.loads(e.read() or b"{}").get("retry_after", 2)) + 0.5)
                continue
            raise
    raise RuntimeError("Discord kept rate-limiting")


def quiet(text):
    discord({"content": text, "allowed_mentions": {"parse": []}, "flags": 4})


def get_event(event_id):
    req = urllib.request.Request(f"https://api.ravensburgerplay.com/api/v2/events/{event_id}/", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def event_url(e):
    return f"https://tcg.ravensburgerplay.com/events/{e['id']}"


def start_of(e):
    return datetime.fromisoformat(e["start_datetime"].replace("Z", "+00:00"))


def when(e):
    start = start_of(e)
    home = ZoneInfo(C.HOME_TZ)
    local = ZoneInfo(e.get("timezone") or C.HOME_TZ)
    day = start.astimezone(home)
    text = f"{day.strftime('%A, %B')} {day.day} · {day.strftime('%-I:%M%p %Z')}"
    if start.astimezone(local).utcoffset() != day.utcoffset():
        text += f" / {start.astimezone(local).strftime('%-I:%M%p %Z')}"
    return text


def spots_left(e):
    cap, reg = e.get("capacity"), e.get("registered_user_count") or 0
    return (cap - reg) if cap else None


def can_register(e):
    life = ((e.get("settings") or {}).get("event_lifecycle_status") or "").upper()
    left = spots_left(e)
    return life == "REGISTRATION_OPEN" and (left is None or left > 0)


def describe(e):
    store = (e.get("store") or {}).get("name") or "Unknown store"
    cap = e.get("capacity")
    left = spots_left(e)
    spots = f"{max(left, 0)} of {cap} spots left" if cap else "player cap not listed"
    cost = f" · ${e['cost_in_cents'] / 100:.0f}" if e.get("cost_in_cents") else ""
    return f"**{e.get('name')}**\n🏪 **{store}**\n🕑 {when(e)}\n👥 {spots}{cost}"


def alert(e, first_opening):
    left = spots_left(e)
    if first_opening:
        headline = "🎯 REGISTRATION JUST OPENED"
    else:
        headline = f"🎯 {left} SPOT{'S' if left != 1 else ''} JUST OPENED" if left else "🎯 A SPOT JUST OPENED"
    url = event_url(e)
    discord({
        "content": f"@everyone\n# {headline}",
        "allowed_mentions": {"parse": ["everyone"]},
        "embeds": [{
            "author": {"name": "SPOT WATCH"},
            "title": "⚡ GO GO GO: REGISTER NOW",
            "url": url,
            "description": f"### 👉 [Register on Play Hub]({url})\n\n{describe(e)}"
                           "\n\n-# Spots like this go in minutes.",
            "color": C.ALERT_COLOR,
            **({"image": {"url": C.ALERT_GIF}} if C.ALERT_GIF else {}),
            "footer": {"text": "Spot Watch · checks every 30 seconds"},
        }],
    })


def check(event_id, state):
    """Returns False once this event is over."""
    key = str(event_id)
    st = state["events"].setdefault(key, {})
    if st.get("over"):
        return False
    e = get_event(event_id)
    if now() >= start_of(e) or (e.get("event_status") or "").upper() in ("CANCELLED", "CANCELED"):
        st["over"] = stamp()
        print(f"{event_id}: event started or cancelled; no longer watching")
        return False

    open_now = can_register(e)
    if not st.get("announced"):
        quiet("👀 **Spot Watch is now watching this event.** You'll get an @everyone the moment you can register.\n\n"
              f"{describe(e)}\n🔗 [Play Hub]({event_url(e)})")
        st["announced"] = stamp()
        st["armed"] = not open_now  # don't alert for something already open right now
        st["ever_open"] = open_now

    if open_now and st.get("armed", True):
        alert(e, first_opening=not st.get("ever_open"))
        st.update(armed=False, ever_open=True, last_alert=stamp())
    elif not open_now:
        st["armed"] = True  # full or closed again: alert on the next opening
    return True


def main():
    state = load_state()
    stop_at = time.time() + C.RUN_MINUTES * 60
    fails = {}
    while True:
        live = 0
        for event_id in C.EVENTS:
            try:
                live += check(event_id, state)
                fails[event_id] = 0
            except Exception as err:  # noqa: BLE001
                live += 1
                fails[event_id] = fails.get(event_id, 0) + 1
                print(f"{datetime.now():%H:%M:%S} {event_id}: could not check: {err}", file=sys.stderr)
                if fails[event_id] == 60:  # about 30 minutes
                    quiet(f"⚠️ Spot Watch can't reach Play Hub for event {event_id} right now. It keeps trying.")
        save_state(state)
        if live == 0:
            print("Every watched event is over.")
            return ALL_DONE
        if time.time() + C.CHECK_EVERY >= stop_at:
            print("Run time used up; the next run takes over.")
            return 0
        time.sleep(C.CHECK_EVERY)


if __name__ == "__main__":
    sys.exit(main())
