# Which stories to show, in which order, and the "yesterday" digest. Pure
# functions over the item dicts from feed.py, so they are tested on desktop.

import clock

DAY = 86400
TOP_MAX = 4          # at most this many stories are lifted to the top


def local_day(epoch, offset):
    return (int(epoch) + int(offset)) // DAY


def is_recent(item, now, offset):
    """Published today or yesterday in local time (or the newest day when the time is unknown)."""
    if now is None:
        return False
    return local_day(item["at"], offset) >= local_day(now, offset) - 1


def priority(item):
    """2 for Copilot model news, 1 for retirements, 0 otherwise."""
    if item.get("m"):
        return 2
    if item.get("k") == "retired":
        return 1
    return 0


def visible(items, watched, tab):
    """The items on a tab: "watched" keeps items with a watched label, "all" keeps everything."""
    if tab == "all":
        return list(items)
    return [i for i in items if any(label in watched for label in i["c"])]


def arrange(items, now, offset):
    """(ordered items, how many are top stories).

    Recent model news and retirements come first, the most important first,
    then everything else newest first.
    """
    items = sorted(items, key=lambda i: -i["at"])
    top = [i for i in items if priority(i) and is_recent(i, now, offset)]
    top.sort(key=lambda i: (-priority(i), -i["at"]))
    top = top[:TOP_MAX]
    rest = [i for i in items if not any(i is t for t in top)]
    return top + rest, len(top)


def digest(items, now, offset):
    """Counts for local yesterday: {"new": n, "improved": n, "retired": n, "model": n}.

    None when the clock is unknown, because "yesterday" cannot be placed.
    """
    if now is None:
        return None
    yesterday = local_day(now, offset) - 1
    counts = {"new": 0, "improved": 0, "retired": 0, "model": 0}
    for item in items:
        if local_day(item["at"], offset) != yesterday:
            continue
        if item["k"] in counts:
            counts[item["k"]] += 1
        if item.get("m"):
            counts["model"] += 1
    return counts


def ago(epoch, now, offset):
    """Short age label: "now", "12m", "5h", "Yesterday", or "Dec 16"."""
    if now is not None and epoch:
        delta = now - epoch
        if delta < 0:            # the badge clock is behind the feed
            return "now"
        if delta < 3600:
            return "%dm" % max(1, delta // 60)
        day = local_day(epoch, offset)
        today = local_day(now, offset)
        if delta < 12 * 3600 or day == today:
            return "%dh" % (delta // 3600)
        if day == today - 1:
            return "Yesterday"
    if not epoch:
        return ""
    _, month, d, _, _, _ = clock.civil(epoch, offset)
    return "%s %d" % (clock.MONTHS[month - 1], d)


def stamp(epoch, offset):
    """Full local date for the article view: "Fri Dec 18, 19:18"."""
    if not epoch:
        return ""
    _, month, d, hh, mm, wd = clock.civil(epoch, offset)
    return "%s %s %d, %02d:%02d" % (clock.WEEKDAYS[wd], clock.MONTHS[month - 1], d, hh, mm)


def oldest(items):
    return min((i["at"] for i in items if i["at"]), default=0)


def labels(items):
    """Every label seen in the items, most frequent first."""
    counts = {}
    for item in items:
        for label in item["c"]:
            counts[label] = counts.get(label, 0) + 1
    return [k for k, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def fmt_offset(minutes):
    sign = "-" if minutes < 0 else "+"
    minutes = abs(minutes)
    if minutes % 60:
        return "UTC%s%d:%02d" % (sign, minutes // 60, minutes % 60)
    return "UTC%s%d" % (sign, minutes // 60)
