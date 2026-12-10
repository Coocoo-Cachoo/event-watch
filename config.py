"""Settings for Spot Watch."""

# Play Hub events to watch: the number at the end of each event's link.
# Add a line to watch another event. The bot posts one quiet "now watching"
# message for each new event, then an @everyone whenever you can register:
# when registration opens, or when a spot opens on a full event.
EVENTS = [
    1314293,  # Primetime Sportscards: Hyperia City LQ Set Championship (Jan 9)
]

# Seconds between checks. 30 is quick and still gentle on Play Hub.
CHECK_EVERY = 30

# How long one GitHub run keeps checking before the next run takes over
# (GitHub stops any run at 6 hours).
RUN_MINUTES = 340

# How Spot Watch looks in Discord, so it's easy to tell apart from the
# Set Champs bot (red alerts, gold list).
BOT_NAME = "Spot Watch"
BOT_AVATAR = ""  # optional image link; blank uses the webhook's own picture
ALERT_COLOR = 0x00D1FF  # electric blue
ALERT_GIF = "https://media.tenor.com/vuOR748h-6cAAAAM/despicable-me-animation.gif"

# Your time zone (shown first, plus the event's own time zone).
HOME_TZ = "America/Los_Angeles"
