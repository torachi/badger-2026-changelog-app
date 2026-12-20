# The local UTC offset, found from the badge's public IP address.
#
# ipwho.is answers with the offset in seconds (daylight saving included);
# ipapi.co, the fallback, with "+0900". Both are free, HTTPS and keyless, and
# the app asks at most every few hours. VPNs, tethering and venue proxies can
# place the badge in another time zone; Settings > Time zone can fix it by hand.

SOURCES = (
    ("https://ipwho.is/", "ipwhois"),
    ("https://ipapi.co/json/", "ipapi"),
)
MIN_OFFSET, MAX_OFFSET = -12 * 60, 14 * 60   # minutes


def parse(kind, payload):
    """The UTC offset in minutes from a SOURCES response, or None."""
    if not isinstance(payload, dict):
        return None
    try:
        if kind == "ipwhois":
            zone = payload.get("timezone")
            minutes = int(zone["offset"]) // 60 if isinstance(zone, dict) else None
        else:
            text = str(payload["utc_offset"])
            if len(text) != 5 or text[0] not in "+-":
                return None
            minutes = int(text[1:3]) * 60 + int(text[3:5])
            if text[0] == "-":
                minutes = -minutes
    except (KeyError, TypeError, ValueError):
        return None
    if minutes is None or not MIN_OFFSET <= minutes <= MAX_OFFSET or minutes % 15:
        return None
    return minutes
