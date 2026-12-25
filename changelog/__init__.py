import json
import os
import sys

APP_DIR = "/system/apps/changelog"
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

from badgeware import State

import clock
import net
import news
import ui

badge.mode(HIRES | VSYNC)
screen.antialias = image.X2

ui.init(font.load("/system/assets/fonts/MonaSans-Medium.af"))

# ---- configuration -----------------------------------------------------------------

MAX_ITEMS = 120                # kept in /state (7 days was 40 stories, 74 KB)
MIN_ITEMS = 10                 # kept only when no story at all is inside the chosen days
REFRESH_EVERY_S = 30 * 60      # automatic refresh while the app stays open
RETRY_MS = (60_000, 120_000, 300_000)
REPEAT_DELAY_MS = 380          # up/down auto-repeat when held
REPEAT_EVERY_MS = 110
SELECT_HOLD_MS = 1000          # hold SELECT this long for a screenshot
AUTO_HOLD_MS = 800             # hold UP or DOWN this long on a story to start the signage
RELOAD_HOLD_MS = 800           # hold RIGHT (the middle button) this long on a story or the list to refresh
SCROLL_STEP_PX = 60            # a press of UP or DOWN scrolls the story text this far
SHOT_PATH = "/changelog_screen.raw"
SHOT_NOTE_MS = 5000           # how long the screenshot's path stays on screen
TZ_EVERY_MS = 6 * 3600 * 1000  # how often the automatic time zone is looked up again
DEFAULT_WATCHED = ["Copilot", "Actions"]
TZ_STEP = 30                   # minutes
TZ_MIN, TZ_MAX = -12 * 60, 14 * 60
STORY_SECONDS = (8, 12, 20, 30)  # signage: time per story, at least
DAYS = (2, 3, 7, 14)           # how many local days of stories to fetch (2 = today and yesterday)
SCROLL_PX_S = 14               # signage: text scroll speed
SCROLL_HOLD_MS = 2500          # signage: pause before the text scrolls and after its last line reaches the top

# "tz" is "auto" or a UTC offset in minutes; "tz_auto" is the last offset found
# for "auto" (UTC+9 until the first lookup).
SETTINGS_VERSION = 2   # 2: the time zone can be "auto"
settings = {"watched": list(DEFAULT_WATCHED), "tab": "watched", "tz": "auto", "tz_auto": 9 * 60,
            "start": "sign", "story": 12, "days": 7, "v": 0}   # a file without "v" is version 1
State.load("changelog", settings)
if settings.get("v") != SETTINGS_VERSION:
    # version 1 stored a fixed offset only because there was no automatic one;
    # a fresh install has nothing to migrate and already defaults to "auto"
    settings["tz"] = "auto"
    settings["v"] = SETTINGS_VERSION
    State.save("changelog", settings)
# A damaged or hand-edited state file must not stop the app from starting.
if not isinstance(settings.get("watched"), list):
    settings["watched"] = list(DEFAULT_WATCHED)
settings["watched"] = [w for w in settings["watched"] if isinstance(w, str)]
if settings.get("tab") not in ("watched", "all"):
    settings["tab"] = "watched"
if settings.get("tz") != "auto" and (not isinstance(settings.get("tz"), int)
                                    or not TZ_MIN <= settings["tz"] <= TZ_MAX):
    settings["tz"] = "auto"
if not isinstance(settings.get("tz_auto"), int) or not TZ_MIN <= settings["tz_auto"] <= TZ_MAX:
    settings["tz_auto"] = 9 * 60
if settings.get("start") not in ("sign", "list"):
    settings["start"] = "sign"
if settings.get("story") not in STORY_SECONDS:
    settings["story"] = 12
if settings.get("days") not in DAYS:
    settings["days"] = 7

CACHE_EMPTY = {"at": 0, "items": []}
cache = dict(CACHE_EMPTY)
State.load("changelog_cache", cache)
if not isinstance(cache.get("items"), list):
    cache = dict(CACHE_EMPTY)
cache["items"] = [i for i in cache["items"]
                  if isinstance(i, dict) and isinstance(i.get("t"), str) and isinstance(i.get("u"), str)
                  and isinstance(i.get("c"), list) and isinstance(i.get("at"), int)]

# ---- app state ------------------------------------------------------------------------

mode = "story" if settings["start"] == "sign" else "list"   # "story", "qr", "list" or "menu"
auto = settings["start"] == "sign"   # the story screen runs as signage
order = []             # items on the current tab, top stories first
top_count = 0
counts = {"watched": 0, "all": 0}
selected = 0
first = 0
qr_image = None
qr_url = None
menu_page = "main"     # "main", or the setting whose choices are shown
menu_index = 0
menu_first = 0
menu_rows = []
menu_keys = []         # what each row acts on
tz_checked_at = None   # badge.ticks of the last automatic time-zone lookup
story_elapsed = 0      # ms the story has run in automatic mode
story_offset = 0       # px its text is scrolled
story_overflow = 0     # px the text can scroll (until its last line reaches the top)
story_url = None       # the story those belong to
story_started = 0      # badge.ticks when it was shown (the headline runs from then)
qr_resume = False      # the QR code screen was opened from AUTO, so going back resumes it
newest_pending = None  # link of the newest story a refresh added; AUTO shows it next

job = None
saver = None           # the cache being written, a story per frame
last_error = None
last_detail = None
failures = 0
next_auto = 0          # badge.ticks when the next automatic refresh may start
rebuild_at = 0
clock_known = False    # the order depends on "today", so it is rebuilt once the clock is set
repeat_at = {}
down_at = {}           # button -> badge.ticks when it went down (for tap / hold)
fired = set()          # buttons whose current press already counted as a hold
shot_pending = False
shot_note = None
shot_note_until = None


def offset():
    """The local UTC offset in seconds."""
    minutes = settings["tz_auto"] if settings["tz"] == "auto" else settings["tz"]
    return minutes * 60


def now():
    return clock.now(badge.ticks)


def current():
    return order[selected] if 0 <= selected < len(order) else None


def rebuild(keep=None):
    """Recompute the tab's order; keep the selection on `keep` (a link) when it is still shown."""
    global order, top_count, selected, first, rebuild_at
    keep = keep or (current() or {}).get("u")
    watched = set(settings["watched"])
    items = cache["items"]
    counts["all"] = len(items)
    counts["watched"] = len(news.visible(items, watched, "watched"))
    order, top_count = news.arrange(news.visible(items, watched, settings["tab"]), now(), offset())
    selected = 0
    for index, item in enumerate(order):
        if item["u"] == keep:
            selected = index
            break
    first = list_first(selected, first, len(order), rows_visible())
    rebuild_at = badge.ticks + 60_000   # "today" and "yesterday" move with the clock


def rows_visible():
    return max(1, int((ui.LIST_BOTTOM - ui.LIST_TOP) // ui.ROW_H))


def list_first(index, top, total, visible):
    if index < top:
        top = index
    elif index >= top + visible:
        top = index - visible + 1
    return max(0, min(top, max(0, total - visible)))


# ---- refresh ----------------------------------------------------------------------------

def window_start():
    """Unix time of the local midnight that starts the chosen days, None without a clock."""
    t = now()
    if t is None:
        return None
    return (news.local_day(t, offset()) - (settings["days"] - 1)) * news.DAY - offset()


def need_more(items):
    """Fetch older pages until the chosen days are covered."""
    start = window_start()
    if start is None or not items:
        return False
    return news.oldest(items) > start


def start_refresh(reason):
    global job, last_error
    print("[changelog] refresh (%s)" % reason)
    job = net.Refresh(badge.ticks, need_more, want_tz=tz_due())
    last_error = None


def tz_due():
    return settings["tz"] == "auto" and (tz_checked_at is None
                                         or badge.ticks - tz_checked_at > TZ_EVERY_MS)


def finish_refresh():
    global job, last_error, last_detail, failures, next_auto, tz_checked_at, newest_pending
    done, job = job, None
    if done.want_tz and done.tz is not None:
        tz_checked_at = badge.ticks
        if done.tz != settings["tz_auto"]:
            settings["tz_auto"] = done.tz
            State.save("changelog", settings)
            rebuild()
    if done.error:
        last_error = done.error
        last_detail = done.detail
        failures += 1
        next_auto = badge.ticks + RETRY_MS[min(failures, len(RETRY_MS)) - 1]
        return
    failures = 0
    last_error = None
    items = sorted(done.items, key=lambda i: -i["at"])
    start = window_start()
    if start is not None:
        inside = [i for i in items if i["at"] >= start]
        # stories older than the chosen days are dropped from the badge; only
        # when none is left, the newest page stays so the screen is not empty
        items = inside or items[:MIN_ITEMS]
    items = items[:MAX_ITEMS]
    # stories that were not there before: AUTO goes to the newest of them next
    known = set(i["u"] for i in cache["items"])
    fresh = [i for i in items if i["u"] not in known]
    if known and fresh:
        newest_pending = max(fresh, key=lambda i: i["at"])["u"]
        print("[changelog] %d new stories; AUTO continues with the newest" % len(fresh))
    t = now()
    cache["at"] = t or 0
    cache["items"] = items
    start_saving()
    next_auto = badge.ticks + REFRESH_EVERY_S * 1000
    rebuild()
    print("[changelog] %d stories, %d pages" % (len(items), done.page))


CACHE_PATH = "/state/changelog_cache.json"   # where State.load("changelog_cache") reads
CACHE_TMP = CACHE_PATH + ".tmp"


def remove_tmp():
    """Delete a half-written cache left by an interrupted save."""
    try:
        os.remove(CACHE_TMP)
    except OSError:
        pass


def start_saving():
    global saver
    finish_saving()          # a save still running is superseded
    saver = save_steps()


def save_steps():
    """Write the cache a story per frame: State.save of 40 stories (74 KB) stops
    the badge for over a second. The file is written beside the old one and
    swapped in at the end, so an interrupted save keeps the previous cache."""
    tmp = CACHE_TMP
    with open(tmp, "w") as f:
        f.write('{"at": %d, "items": [' % cache["at"])
        for index, item in enumerate(cache["items"]):
            if index:
                f.write(", ")
            f.write(json.dumps(item))
            yield
        f.write("]}")
    try:
        os.remove(CACHE_PATH)
    except OSError:
        pass
    os.rename(tmp, CACHE_PATH)


def step_saving():
    global saver
    if saver is not None:
        try:
            next(saver)
        except StopIteration:
            saver = None
        except OSError as e:
            print("[changelog] saving the stories failed:", e)
            saver = None
            remove_tmp()


def finish_saving():
    while saver is not None:
        step_saving()


def refresh_due():
    if job is not None or badge.ticks < next_auto:
        return False
    # outside the signage, wait while a button is held so a refresh does not stall input
    if mode != "story" and badge.held() and next_auto:
        return False
    return True


# ---- input ------------------------------------------------------------------------------

def repeat(button):
    """True on a press and then repeatedly while the button is held."""
    if badge.pressed(button):
        repeat_at[button] = badge.ticks + REPEAT_DELAY_MS
        return True
    if badge.held(button) and badge.ticks >= repeat_at.get(button, 1 << 30):
        repeat_at[button] = badge.ticks + REPEAT_EVERY_MS
        return True
    return False


def press_event(button, hold_ms):
    """"tap" when `button` is released before `hold_ms`, "hold" once it has been
    held that long (once per press), else None."""
    if badge.pressed(button):
        down_at[button] = badge.ticks
        fired.discard(button)
    if button not in down_at:
        return None
    if button not in fired and badge.held(button) and badge.ticks - down_at[button] >= hold_ms:
        fired.add(button)
        return "hold"
    if badge.released(button):
        del down_at[button]
        if button not in fired:
            return "tap"
    return None


def right_event():
    """RIGHT on the list and on a story: a hold refreshes the feed; True on a tap."""
    event = press_event(BUTTON_RIGHT, RELOAD_HOLD_MS)
    if event == "hold" and job is None:
        start_refresh("manual")
    return event == "tap"


def make_qr():
    global qr_image, qr_url
    item = current()
    if item is None or item["u"] == qr_url:
        return
    try:
        qr_image = image.qr(item["u"], image.QR_LOW, 2)
    except Exception as e:  # noqa: BLE001 - shown as a missing code
        print("[changelog] qr failed:", e)
        qr_image = None
    qr_url = item["u"]


# ---- the story screen (manual, or automatic as signage) -----------------------------------

def open_story(automatic):
    global mode, auto, newest_pending
    newest_pending = None      # a story chosen by hand wins over the pending jump
    mode = "story"
    auto = automatic
    restart_story()


def restart_story():
    """Show the selected story from its start: timer, scroll and QR code."""
    global story_elapsed, story_overflow, story_url, story_offset, story_started
    story_elapsed = 0
    story_started = badge.ticks
    story_offset = 0
    item = current()
    story_url = item["u"] if item else None
    story_overflow = ui.sign_overflow(item) if item else 0
    make_qr()


def story_ms():
    """How long a story stays in automatic mode: the story time, or longer when its
    text needs it to scroll until the last line reaches the top and rest there."""
    scroll_ms = story_overflow * 1000 // SCROLL_PX_S
    return max(settings["story"] * 1000, (2 * SCROLL_HOLD_MS + scroll_ms) if story_overflow else 0)


def auto_offset():
    """Automatic text scroll in pixels for the time the story has been shown."""
    moving = story_elapsed - SCROLL_HOLD_MS
    if moving <= 0 or not story_overflow:
        return 0
    return min(story_overflow, moving * SCROLL_PX_S // 1000)


def set_auto(on):
    """Switch automatic mode, keeping the text where it is."""
    global auto, story_elapsed, story_offset
    if on and not auto:
        # carry on scrolling from the current position
        story_elapsed = SCROLL_HOLD_MS + story_offset * 1000 // SCROLL_PX_S if story_offset else 0
    elif auto and not on:
        story_offset = auto_offset()
    auto = on


def step_story():
    """Advance the automatic clock; move to the next story when this one is done."""
    global story_elapsed, selected, story_offset
    if not order:
        return
    item = current()
    if item is None or item["u"] != story_url:   # the order changed under us
        selected = min(selected, len(order) - 1)
        restart_story()
        return
    if not auto:
        return
    story_elapsed += badge.ticks_delta
    story_offset = auto_offset()
    if story_elapsed >= story_ms():
        selected = next_story()
        restart_story()


def next_story():
    """The story AUTO shows next: the newest new story after a refresh brought
    some (when it is on this tab), else the one after the current story."""
    global newest_pending
    url, newest_pending = newest_pending, None
    if url is not None:
        for index, item in enumerate(order):
            if item["u"] == url:
                return index
    return (selected + 1) % len(order)


def handle_story(select):
    global story_offset, mode, qr_resume
    if current() is None:
        open_list()
        return
    if select == "tap":
        # the QR code screen pauses AUTO; coming back resumes it
        qr_resume = auto
        set_auto(False)
        mode = "qr"
        make_qr()
        return
    if badge.pressed(BUTTON_LEFT):
        set_auto(False)
        open_list()
        return
    right_event()
    for button, step in ((BUTTON_UP, -1), (BUTTON_DOWN, 1)):
        event = press_event(button, AUTO_HOLD_MS)
        if event == "hold":
            set_auto(True)
        elif auto and badge.pressed(button):
            set_auto(False)              # a press stops the signage where it is
            fired.add(button)            # ...and its release does not scroll
        elif event == "tap":
            # scroll on release, so a press that becomes a hold does not move the text
            story_offset = max(0, min(story_overflow, story_offset + step * SCROLL_STEP_PX))


def handle_qr(select):
    global mode
    if select == "tap":
        mode = "story"
        set_auto(qr_resume)
    elif badge.pressed(BUTTON_LEFT):
        open_list()


# ---- the story list -----------------------------------------------------------------------

def open_list():
    global mode, first
    mode = "list"
    down_at.pop(BUTTON_RIGHT, None)   # a press begun on a story does not count here
    first = list_first(selected, first, len(order), rows_visible())


def handle_list(select):
    global selected, first
    if select == "tap":
        settings["tab"] = "all" if settings["tab"] == "watched" else "watched"
        State.save("changelog", settings)
        rebuild()
    opened = right_event()        # before the check below: an empty list can reload too
    if not order:
        return
    if repeat(BUTTON_DOWN):
        selected = (selected + 1) % len(order)
    if repeat(BUTTON_UP):
        selected = (selected - 1) % len(order)
    first = list_first(selected, first, len(order), rows_visible())
    if opened:
        open_story(False)


def handle_input():
    global shot_pending
    select = press_event(BUTTON_SELECT, SELECT_HOLD_MS)
    if select == "hold":
        shot_pending = True       # saved after this frame is drawn
        return
    if mode not in ("list", "story"):
        # a press that started on another screen is not a tap or a hold here
        down_at.pop(BUTTON_RIGHT, None)
    if mode == "list" and badge.pressed(BUTTON_LEFT):
        open_menu()
        return
    if mode == "story":
        handle_story(select)
    elif mode == "qr":
        handle_qr(select)
    elif mode == "list":
        handle_list(select)
    elif mode == "menu":
        handle_menu(select)


# ---- settings ----------------------------------------------------------------------------
#
# The main page lists one row per setting; a setting with several choices opens
# its own page. Up/Down move, Right or SELECT opens or chooses, Left goes back.

MAIN = "main"
TITLES = {MAIN: "SETTINGS", "stories": "STORIES", "labels": "WATCHED LABELS", "days": "FETCH",
          "start": "START SCREEN", "story": "STORY TIME", "tz": "TIME ZONE"}
MAIN_KEYS = ("refresh", "stories", "labels", "days", "start", "story", "tz")


def tz_name():
    auto = news.fmt_offset(settings["tz_auto"])
    return ("Auto, " + auto) if settings["tz"] == "auto" else news.fmt_offset(settings["tz"])


def known_labels():
    labels = news.labels(cache["items"])
    for label in settings["watched"]:
        if label not in labels:
            labels.append(label)
    return labels


def choices(page):
    """(value, label) pairs on a choice page."""
    if page == "stories":
        return (("watched", "Watched labels"), ("all", "All stories"))
    if page == "days":
        return tuple((n, "Today and yesterday" if n == 2 else "Last %d days" % n) for n in DAYS)
    if page == "start":
        return (("sign", "Signage (story in AUTO)"), ("list", "Story list"))
    if page == "story":
        return tuple((n, "%d s" % n) for n in STORY_SECONDS)
    if page == "tz":
        offsets = list(range(TZ_MIN, TZ_MAX + 1, TZ_STEP))
        if settings["tz_auto"] not in offsets:          # e.g. UTC+5:45
            offsets.append(settings["tz_auto"])
            offsets.sort()
        return (("auto", "Auto (%s)" % news.fmt_offset(settings["tz_auto"])),) + \
            tuple((m, news.fmt_offset(m)) for m in offsets)
    return ()


SETTING = {"stories": "tab", "days": "days", "start": "start", "story": "story", "tz": "tz"}


def build_menu():
    """Rows (label, value, kind) for ui.menu, and the key each row acts on."""
    global menu_rows, menu_keys
    if menu_page == MAIN:
        labels = known_labels()
        watched = sum(1 for label in labels if label in settings["watched"])
        menu_rows = [
            ("Refresh now", "Updating" if job else None, "action"),
            ("Stories", "Watched" if settings["tab"] == "watched" else "All", "sub"),
            ("Watched labels", "%d of %d" % (watched, len(labels)), "sub"),
            ("Fetch", "%d days" % settings["days"], "sub"),
            ("Start screen", "Signage" if settings["start"] == "sign" else "List", "sub"),
            ("Story time", "%d s" % settings["story"], "sub"),
            ("Time zone", tz_name(), "sub"),
        ]
        menu_keys = list(MAIN_KEYS)
    elif menu_page == "labels":
        labels = known_labels()
        menu_rows = [(label, label in settings["watched"], "check") for label in labels]
        menu_keys = labels
    else:
        current_value = settings[SETTING[menu_page]]
        pairs = choices(menu_page)
        menu_rows = [(label, value == current_value, "radio") for value, label in pairs]
        menu_keys = [value for value, _ in pairs]


def open_menu():
    global mode
    mode = "menu"
    goto_page(MAIN)


def goto_page(page, index=None):
    global menu_page, menu_index, menu_first
    menu_page = page
    build_menu()
    if index is None:
        # a choice page opens on the current choice
        index = 0
        for i, row in enumerate(menu_rows):
            if row[2] == "radio" and row[1]:
                index = i
    menu_index = index
    menu_first = 0


def close_menu():
    State.save("changelog", settings)
    rebuild()
    open_list()


def handle_menu(select):
    """Up/Down move, Right or SELECT opens / chooses / toggles, Left goes back."""
    global menu_index, menu_first, tz_checked_at
    if badge.pressed(BUTTON_LEFT):
        if menu_page == MAIN:
            close_menu()
        else:
            goto_page(MAIN, menu_keys_main_index(menu_page))
        return
    if repeat(BUTTON_DOWN):
        menu_index = (menu_index + 1) % len(menu_rows)
    if repeat(BUTTON_UP):
        menu_index = (menu_index - 1) % len(menu_rows)
    if select == "tap" or badge.pressed(BUTTON_RIGHT):
        key = menu_keys[menu_index]
        kind = menu_rows[menu_index][2]
        if kind == "action":
            if job is None:
                start_refresh("manual")
        elif kind == "sub":
            goto_page(key)
            return
        elif kind == "check":
            if key in settings["watched"]:
                settings["watched"].remove(key)
            else:
                settings["watched"].append(key)
        elif kind == "radio":
            changed = settings[SETTING[menu_page]] != key
            settings[SETTING[menu_page]] = key
            if menu_page == "days" and changed and job is None:
                start_refresh("days")         # fetch (or trim to) the new range now
            if menu_page == "tz" and key == "auto":
                tz_checked_at = None          # look it up again on the next refresh
                if job is None:
                    start_refresh("time zone")
            goto_page(MAIN, menu_keys_main_index(menu_page))
            return
    build_menu()
    visible = int((ui.LIST_BOTTOM - ui.HEADER_H - 20) // 20)
    menu_first = list_first(menu_index, menu_first, len(menu_rows), visible)


def menu_keys_main_index(page):
    return MAIN_KEYS.index(page)


# ---- screenshot ---------------------------------------------------------------------------

def save_screenshot():
    """Write the frame just drawn (screen.raw) to SHOT_PATH, then show the result
    in a popup for SHOT_NOTE_MS (drawn from the next frame, so it is not in the file)."""
    global shot_note_until, shot_note
    try:
        with open(SHOT_PATH, "wb") as f:
            f.write(screen.raw)
        print("[changelog] screenshot saved to %s (%dx%d)" % (SHOT_PATH, screen.width, screen.height))
        shot_note = ("Screenshot saved", SHOT_PATH, False)
    except OSError as e:
        print("[changelog] screenshot failed:", e)
        shot_note = ("Screenshot failed", str(e)[:30], True)
    shot_note_until = None


# ---- view model ---------------------------------------------------------------------------

def fmt_clock(epoch, with_day):
    _, month, d, hh, mm, wd = clock.civil(epoch, offset())
    if with_day:
        return "%s %s %d  %02d:%02d" % (clock.WEEKDAYS[wd], clock.MONTHS[month - 1], d, hh, mm)
    return "%02d:%02d" % (hh, mm)


def header_date():
    t = now()
    return fmt_clock(t, True) if t else ""


def status():
    if job is not None:
        return {"busy": True, "text": job.label() or "Updating", "progress": job.progress()}
    if last_error:
        return {"error": last_error}
    return None


def list_view():
    t = now()
    view = {
        "items": order,
        "selected": selected,
        "first": first,
        "top": top_count,
        "tab": settings["tab"],
        "tabs": (("watched", "Watched", counts["watched"]), ("all", "All", counts["all"])),
        "date": header_date(),
        "ago": lambda item: news.ago(item["at"], t, offset()),
        "digest": news.digest(order if settings["tab"] == "watched" else cache["items"], t, offset())
        if t else None,
        "status": status(),
    }
    if not order:
        if job is not None:
            view["empty"], view["empty_hint"] = "Fetching the changelog...", ""
        elif cache["items"]:
            view["empty"] = "Nothing on this tab"
            view["empty_hint"] = "Press SELECT for All, or LEFT to choose labels"
        else:
            view["empty"] = "No stories yet"
            view["empty_hint"] = "Hold RIGHT to reload (needs Wi-Fi)"
    return view


def story_view():
    item = current()
    t = now()
    return {
        "item": item,
        "age": news.ago(item["at"], t, offset()),
        "offset": story_offset,
        "title_ms": badge.ticks - story_started,
        "overflow": story_overflow,
        "qr": qr_image if qr_url == item["u"] else None,
        "index": selected,
        "total": len(order),
        "top": selected < top_count,
        "auto": auto,
        "progress": story_elapsed / max(1, story_ms()),
        "status": status(),
        "clock": fmt_clock(t, False) if t else "",
    }


# ---- main loop ----------------------------------------------------------------------------

def update():
    global shot_pending, shot_note, shot_note_until, clock_known
    handle_input()

    step_saving()
    if job is not None:
        job.step(badge.ticks)
        if job.done():
            finish_refresh()
    elif refresh_due():
        start_refresh("auto")
    if (now() is not None) != clock_known:
        clock_known = not clock_known
        rebuild()
    elif badge.ticks >= rebuild_at and mode in ("list", "story"):
        rebuild()

    if mode == "story":
        step_story()
        if order:
            ui.sign(story_view())
        else:
            ui.sign_empty({"status": status(), "empty": list_view().get("empty")})
    elif mode == "qr":
        if current() is None:
            open_list()
        else:
            ui.qr({"item": current(), "qr": qr_image if qr_url == current()["u"] else None,
                   "auto": qr_resume})
    elif mode == "list":
        ui.news_list(list_view())
    elif mode == "menu":
        ui.menu({"rows": menu_rows, "selected": menu_index, "first": menu_first,
                 "date": header_date(), "title": TITLES[menu_page], "main": menu_page == MAIN})

    if shot_pending:
        shot_pending = False
        save_screenshot()
    elif shot_note:
        if shot_note_until is None:
            shot_note_until = badge.ticks + SHOT_NOTE_MS
        if badge.ticks < shot_note_until:
            ui.toast(*shot_note)
        else:
            shot_note = None


def on_exit():
    finish_saving()
    if job is not None:
        job.cancel()
    State.save("changelog", settings)


# Cached stories show at once; a fresh copy is fetched at every launch (the
# clock is unknown until NTP answers, so the cache's age cannot be judged).
remove_tmp()
rebuild()
run(update)
