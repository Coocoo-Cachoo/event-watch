# Spot Watch

Checks Ravensburger Play Hub events every 30 seconds and posts an @everyone to
Discord (blue alert, "Spot Watch") the moment you can register: when
registration opens, or when a spot opens on a full event. It alerts once per
opening and re-arms after the event fills again. When every watched event has
started, it turns itself off.

Add or remove events in `config.py` (`EVENTS`). Each new event gets one quiet
"now watching" message.

Setup: Discord webhook URL as repository secret `DISCORD_WEBHOOK_URL`, then
Actions → Spot Watch → Run workflow.
