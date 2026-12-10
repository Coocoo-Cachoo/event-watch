"""Settings for the one-event registration watcher."""

# The Play Hub event to watch (the number at the end of its link).
EVENT_ID = 1314293

# Seconds between checks.
CHECK_EVERY = 300  # (now set by the 5-minute schedule)

# How long one GitHub run keeps checking before handing off to the next
# (GitHub stops any run at 6 hours).
RUN_MINUTES = 340

# Alert look.
ALERT_GIF = "https://media.tenor.com/vuOR748h-6cAAAAM/despicable-me-animation.gif"
ALERT_COLOR = 0xFF2D2D

# Your time zone (alert shows this first, plus the event's own time zone).
HOME_TZ = "America/Los_Angeles"
