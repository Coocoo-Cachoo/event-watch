# Spot watcher

Checks one Ravensburger Play Hub event (set in `config.py`) every 5 minutes and
posts an @everyone to Discord when a spot opens on the full event, with a link
to register. After an alert it waits for the event to fill again before
alerting again. It turns itself off when the event starts.

Setup: add the Discord webhook URL as a repository secret named
`DISCORD_WEBHOOK_URL`, then Actions → Spot watcher → Run workflow.
