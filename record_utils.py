"""Input identity and report time, independent of the damage decision rules."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo


def element_code(value):
    code = str(value or "").strip()
    match = re.fullmatch(r"([SsKkPpMm])([0-9]{1,6})", code)
    if not match:
        return code
    return f"{match[1].upper()}{int(match[2]):02d}"


def duplicate_photo(store, key, digest):
    """Allow the same upload to be measured again, but skip pixel-identical copies."""
    return next((item for other, item in store.items()
                 if other != key and item.get("hash") == digest and not item.get("error")), None)


def report_time(when=None):
    zone = ZoneInfo("Europe/Istanbul")
    if when is None:
        return datetime.now(zone)
    return when.astimezone(zone) if when.tzinfo else when.replace(tzinfo=zone)
