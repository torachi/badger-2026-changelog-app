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

ui.init(font.load("/system/assets/fonts/MonaSans-Medium.af"), font.nope)

# ---- configuration -----------------------------------------------------------------

MAX_ITEMS = 30
REFRESH_EVERY_S = 30 * 60      # automatic refresh while the app stays open
RETRY_MS = (60_000, 120_000, 300_000)
REPEAT_DELAY_MS = 380          # up/down auto-repeat when held
REPEAT_EVERY_MS = 110
SELECT_HOLD_MS = 1000          # hold SELECT this long for the settings
AUTO_HOLD_MS = 800             # hold UP or DOWN this long on a story to start the signage
SCROLL_STEP_PX = 60            # a press of UP or DOWN scrolls the story text this far
SHOT_PATH = "/changelog_screen.raw"
SHOT_NOTE_MS = 2000
DEFAULT_WATCHED = ["Copilot", "Actions"]
TZ_STEP = 30                   # minutes
TZ_MIN, TZ_MAX = -12 * 60, 14 * 60
STORY_SECONDS = (8, 12, 20, 30)  # signage: time per story, at least
SCROLL_PX_S = 14               # signage: text scroll speed
SCROLL_HOLD_MS = 2500          # signage: pause before the text scrolls and after its last line reaches the top

settings = {"watched": list(DEFAULT_WATCHED), "tab": "watched", "tz": 9 * 60,
            "start": "sign", "story": 12}
State.load("changelog", settings)
# A damaged or hand-edited state file must not stop the app from starting.
if not isinstance(settings.get("watched"), list):
    settings["watched"] = list(DEFAULT_WATCHED)
settings["watched"] = [w for w in settings["watched"] if isinstance(w, str)]
if settings.get("tab") not in ("watched", "all"):
    settings["tab"] = "watched"
if not isinstance(settings.get("tz"), int) or not TZ_MIN <= settings["tz"] <= TZ_MAX:
    settings["tz"] = 9 * 60
if settings.get("start") not in ("sign", "list"):
    settings["start"] = "sign"
if settings.get("story") not in STORY_SECONDS:
    settings["story"] = 12

CACHE_EMPTY = {"at": 0, "items": []}
cache = dict(CACHE_EMPTY)
State.load("changelog_cache", cache)
if not isinstance(cache.get("items"), list):
    cache = dict(CACHE_EMPTY)
cache["items"] = [i for i in cache["items"]
                  if isinstance(i, dict) and isinstance(i.get("t"), str) and isinstance(i.get("u"), str)
                  and isinstance(i.get("c"), list) and isinstance(i.get("at"), int)]

# ---- app state ------------------------------------------------------------------------

mode = "story" if settings["start"] == "sign" else "list"   # "story", "list" or "menu"
auto = settings["start"] == "sign"   # the story screen runs as signage
order = []             # items on the current tab, top stories first
top_count = 0
counts = {"watched": 0, "all": 0}
selected = 0
first = 0
qr_image = None
qr_url = None
menu_index = 0
menu_first = 0
menu_rows = []
menu_return = "list"   # where closing the settings goes back to: "list", "story" or "auto"
story_elapsed = 0      # ms the story has run in automatic mode
story_offset = 0       # px its text is scrolled
story_overflow = 0     # px the text can scroll (until its last line reaches the top)
story_url = None       # the story those belong to
story_started = 0      # badge.ticks when it was shown (the headline runs from then)

job = None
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
    return settings["tz"] * 60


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

def need_more(items):
    """Fetch older pages until local yesterday is covered."""
    t = now()
    if t is None or not items:
        return False
    start_of_yesterday = (news.local_day(t, offset()) - 1) * news.DAY - offset()
    return news.oldest(items) > start_of_yesterday


def start_refresh(reason):
    global job, last_error
    print("[changelog] refresh (%s)" % reason)
    job = net.Refresh(badge.ticks, need_more)
    last_error = None


def finish_refresh():
    global job, last_error, last_detail, failures, next_auto
    done, job = job, None
    if done.error:
        last_error = done.error
        last_detail = done.detail
        failures += 1
        next_auto = badge.ticks + RETRY_MS[min(failures, len(RETRY_MS)) - 1]
        return
    failures = 0
    last_error = None
    items = sorted(done.items, key=lambda i: -i["at"])[:MAX_ITEMS]
    t = now()
    cache["at"] = t or 0
    cache["items"] = items
    State.save("changelog_cache", cache)
    next_auto = badge.ticks + REFRESH_EVERY_S * 1000
    rebuild()
    print("[changelog] %d stories, %d pages" % (len(items), done.page))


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
    global mode, auto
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
        selected = (selected + 1) % len(order)
        restart_story()


def handle_story():
    global story_offset
    if current() is None:
        open_list()
        return
    if badge.pressed(BUTTON_LEFT):
        set_auto(False)
        open_list()
        return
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


# ---- the story list -----------------------------------------------------------------------

def open_list():
    global mode, first
    mode = "list"
    first = list_first(selected, first, len(order), rows_visible())


def handle_list(select):
    global selected, first
    if not order:
        return
    if repeat(BUTTON_DOWN):
        selected = (selected + 1) % len(order)
    if repeat(BUTTON_UP):
        selected = (selected - 1) % len(order)
    first = list_first(selected, first, len(order), rows_visible())
    if select == "tap" or badge.pressed(BUTTON_RIGHT):
        open_story(False)


def handle_input():
    select = press_event(BUTTON_SELECT, SELECT_HOLD_MS)
    if select == "hold" and mode != "menu":
        open_menu()
        return
    if mode == "story":
        handle_story()
    elif mode == "list":
        handle_list(select)
    elif mode == "menu":
        handle_menu(select)


# ---- settings ----------------------------------------------------------------------------

def build_menu():
    global menu_rows
    rows = [("Refresh now", "Updating" if job else None, "action"),
            ("Screenshot", None, "action"),
            ("Stories", "Watched" if settings["tab"] == "watched" else "All", "value"),
            ("Start screen", "Signage" if settings["start"] == "sign" else "List", "value"),
            ("Story time", "%d s" % settings["story"], "value"),
            ("Time zone", news.fmt_offset(settings["tz"]), "value"),
            ("WATCHED LABELS", None, "heading")]
    known = news.labels(cache["items"])
    for label in settings["watched"]:
        if label not in known:
            known.append(label)
    for label in known:
        rows.append((label, label in settings["watched"], "check"))
    menu_rows = rows


def open_menu():
    global mode, menu_index, menu_first, menu_return
    menu_return = mode
    if auto:
        set_auto(False)
        menu_return = "auto"
    mode = "menu"
    menu_index = 0
    menu_first = 0
    build_menu()


def close_menu():
    global mode
    State.save("changelog", settings)
    rebuild()
    if menu_return in ("story", "auto") and current() is not None:
        mode = "story"
        set_auto(menu_return == "auto")
    else:
        open_list()


def handle_menu(select):
    """Up/Down move, Right or SELECT acts (steps a value forward), Left closes."""
    global menu_index, menu_first, shot_pending
    if badge.pressed(BUTTON_LEFT):
        close_menu()
        return
    step = 0
    if repeat(BUTTON_DOWN):
        step = 1
    if repeat(BUTTON_UP):
        step = -1
    if step:
        menu_index = (menu_index + step) % len(menu_rows)
        if menu_rows[menu_index][2] == "heading":
            menu_index = (menu_index + step) % len(menu_rows)
    label, value, kind = menu_rows[menu_index]
    act = select == "tap" or repeat(BUTTON_RIGHT)
    if act and kind == "value":
        if label == "Time zone":
            tz = settings["tz"] + TZ_STEP
            settings["tz"] = TZ_MIN if tz > TZ_MAX else tz
        elif label == "Stories":
            settings["tab"] = "all" if settings["tab"] == "watched" else "watched"
        elif label == "Start screen":
            settings["start"] = "list" if settings["start"] == "sign" else "sign"
        elif label == "Story time":
            i = STORY_SECONDS.index(settings["story"]) + 1
            settings["story"] = STORY_SECONDS[i % len(STORY_SECONDS)]
    elif act and kind == "action":
        if label == "Refresh now" and job is None:
            start_refresh("manual")
        elif label == "Screenshot":
            close_menu()
            shot_pending = True     # saved after the next frame is drawn
            return
    elif act and kind == "check":
        if label in settings["watched"]:
            settings["watched"].remove(label)
        else:
            settings["watched"].append(label)
    build_menu()
    visible = int((ui.LIST_BOTTOM - ui.HEADER_H - 18) // 20)
    menu_first = list_first(menu_index, menu_first, len(menu_rows), visible)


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
        "hint": "Hold SELECT: settings",
        "date": header_date(),
        "ago": lambda item: news.ago(item["at"], t, offset()),
        "digest": news.digest(order if settings["tab"] == "watched" else cache["items"], t, offset())
        if t else None,
        "status": status(),
    }
    if cache["at"] and t:
        view["updated"] = "Updated " + fmt_clock(cache["at"], t - cache["at"] > 20 * 3600)
    if not order:
        if job is not None:
            view["empty"], view["empty_hint"] = "Fetching the changelog...", ""
        elif cache["items"]:
            view["empty"] = "Nothing on this tab"
            view["empty_hint"] = "Hold SELECT to choose labels or show All"
        else:
            view["empty"] = "No stories yet"
            view["empty_hint"] = "Hold SELECT, then Refresh now (needs Wi-Fi)"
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
    elif mode == "list":
        ui.news_list(list_view())
    elif mode == "menu":
        ui.menu({"rows": menu_rows, "selected": menu_index, "first": menu_first,
                 "date": header_date()})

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
    if job is not None:
        job.cancel()
    State.save("changelog", settings)


# Cached stories show at once; a fresh copy is fetched at every launch (the
# clock is unknown until NTP answers, so the cache's age cannot be judged).
rebuild()
run(update)
