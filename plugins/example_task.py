import datetime


PLUGIN_NAME = "Show Current Time"
PLUGIN_DESCRIPTION = "Returns the current system time"


def run():
    now = datetime.datetime.now()
    return f"Current time: {now:%Y-%m-%d %H:%M:%S}"

