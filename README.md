# Registration watcher

Watches one Ravensburger Play Hub event (set in `config.py`) about every 30
seconds and posts an @everyone to Discord the moment registration opens, with
a link to register. Then it turns itself off.

Setup: add the Discord webhook URL as a repository secret named
`DISCORD_WEBHOOK_URL`, then Actions → Registration watcher → Run workflow.
It posts a quiet "Now watching" message first so you know it's working.

To watch a different event later: change `EVENT_ID` in `config.py`, delete
`data/state.json`, and turn the workflow back on in the Actions tab.
