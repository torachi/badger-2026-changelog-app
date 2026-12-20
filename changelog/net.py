# One refresh = Wi-Fi -> clock sync [-> time zone] -> feed page 1 [-> 2 -> ...].
# When NTP fails, the feed's Date header sets the clock instead.
#
# Adapted from torachi/badger-2026-weather-app (weather/net.py). The job
# advances one bounded step per frame so the screen keeps drawing and the
# buttons keep working. Reading a feed page is quick (about 40 KB in under a
# second); turning its items into stories is what takes time on the badge
# (about 2 s a page), so that runs in slices of SLICE_MS per frame. Older
# pages are fetched only while they are needed to cover the days chosen in
# Settings (7 days is about 4 pages).

import gc
import json
import time

import clock
import feed
import tz

FEED_URL = "https://blog.github.com/changelog/feed/"   # github.blog redirects here
CHUNK = 1024         # read per frame: a few ms on the badge
SLICE_MS = 12        # parsing per frame, so the screen and buttons keep up
REQUEST_TIMEOUT = 15
PAGE_BYTES = 40000   # typical page size, for the progress bar
# Responses are untrusted: MicroPython's requests does not verify TLS
# certificates. Cap their size so a huge body cannot exhaust memory.
MAX_PAGE_BYTES = 256 * 1024
MAX_PAGES = 12          # a safety stop: 7 days took 4 pages in December 2026
MAX_TZ_BYTES = 4 * 1024   # a time zone answer is under 1 KB
WIFI_TIMEOUT_MS = 30000

IDLE, WIFI, SYNC, TZ, CONNECT, READ, PARSE, DONE, FAILED = range(9)
LABELS = {
    WIFI: "Connecting Wi-Fi",
    SYNC: "Syncing clock",
    TZ: "Finding time zone",
    CONNECT: "Contacting GitHub",
    READ: "Downloading",
    PARSE: "Reading stories",
}

try:
    import wifi
    import requests
except ImportError:  # desktop tests
    wifi = None
    requests = None

_ntp_done = False


def _sync_clock():
    """Set the RTC from NTP once per session; True when the RTC can be trusted."""
    global _ntp_done
    if _ntp_done:
        return True
    try:
        import ntptime
        ntptime.settime()
        _ntp_done = True
        clock.mark_synced()
    except Exception as e:  # noqa: BLE001 - any failure just means no NTP
        print("[changelog] ntp failed:", e)
    return _ntp_done


def _ms():
    """A millisecond clock (ticks_ms on the badge; it wraps after days, not minutes)."""
    if hasattr(time, "ticks_ms"):
        return time.ticks_ms()
    return int(time.monotonic() * 1000)


def anchor_clock(headers, ticks):
    """When NTP has not set the clock, use the server's Date header instead.

    NTP sometimes fails on the badge; without a clock the app cannot tell today
    from yesterday. True when the header was used.
    """
    if clock.trusted() or not headers:
        return False
    date = headers.get("Date") or headers.get("date")
    epoch = feed.parse_date(date) if date else 0
    if not epoch:
        return False
    clock.anchor(epoch, ticks)
    print("[changelog] clock from Date header:", date)
    return True


def find_tz():
    """The UTC offset in minutes from the first source that answers, or None.

    A failure here never stops the refresh: the feed is still fetched.
    """
    for url, kind in tz.SOURCES:
        try:
            response = requests.get(url, headers={"User-Agent": "badger-changelog"},
                                    timeout=REQUEST_TIMEOUT)
            try:
                if response.status_code != 200:
                    raise OSError("HTTP %d" % response.status_code)
                body = response.content
                if len(body) > MAX_TZ_BYTES:
                    raise ValueError("response larger than %d bytes" % MAX_TZ_BYTES)
            finally:
                response.close()
            minutes = tz.parse(kind, json.loads(body))
            if minutes is not None:
                print("[changelog] time zone from %s: %+d min" % (kind, minutes))
                return minutes
            print("[changelog] time zone: no offset from", kind)
        except Exception as e:  # noqa: BLE001 - try the next source
            print("[changelog] time zone from %s failed: %s" % (kind, e))
    return None


def page_url(page):
    return FEED_URL if page == 1 else "%s?paged=%d" % (FEED_URL, page)


def short_error(e):
    """A footer-sized description of a refresh failure."""
    text = str(e)
    if text.startswith("HTTP "):
        return "Server error " + text[5:]
    if isinstance(e, ValueError):
        return "Too large" if "larger than" in text else "Bad response"
    if "timed out" in text.lower() or "ETIMEDOUT" in text or text == "110":
        return "Timed out"
    if isinstance(e, MemoryError):
        return "Out of memory"
    return "Network error"


class Refresh:
    """A single refresh run. Call step(ticks) once per frame until done().

    `need_more(items)` is asked after each page: True fetches the next page.
    With `want_tz`, the UTC offset is looked up first and left in `tz`
    (minutes, or None when it could not be found).
    """

    def __init__(self, ticks, need_more=None, want_tz=False):
        self.state = WIFI
        self.need_more = need_more
        self.want_tz = want_tz
        self.tz = None
        self.started = ticks
        self.page = 1
        self.items = []
        self.error = None
        self.detail = None
        self.received = 0
        self._parser = None
        self._response = None
        self._raw = None
        self._ticks = ticks
        self._step_started = 0

    # -- status for the UI ------------------------------------------------------
    def done(self):
        return self.state in (DONE, FAILED)

    def label(self):
        text = LABELS.get(self.state, "")
        if self.state in (CONNECT, READ, PARSE) and self.page > 1:
            text += " (page %d)" % self.page
        return text

    def progress(self):
        if self.state == READ:
            return min(0.99, self.received / PAGE_BYTES)
        return None

    # -- the steps -------------------------------------------------------------
    def step(self, ticks):
        self._ticks = ticks
        self._step_started = _ms()
        try:
            if self.state == WIFI:
                self._step_wifi(ticks)
            elif self.state == SYNC:
                _sync_clock()
                self.state = TZ if self.want_tz else CONNECT
            elif self.state == TZ:
                self.tz = find_tz()
                self.state = CONNECT
            elif self.state == CONNECT:
                self._step_connect()
            elif self.state == READ:
                self._step_read()
            elif self.state == PARSE:
                if self._parser.work(self._over):
                    self._page_done()
        except Exception as e:  # noqa: BLE001 - reported on screen, retried later
            self._fail(short_error(e), "%s: %s" % (type(e).__name__, e))

    def _step_wifi(self, ticks):
        if wifi is None:
            raise OSError("no wifi module")
        if wifi.connect():
            self.state = SYNC
            return
        code, _ = wifi.status()
        if code is not None and code < 0 or ticks - self.started > WIFI_TIMEOUT_MS:
            self._fail("No Wi-Fi", "Wi-Fi did not connect: %s" % (wifi.status(),))

    def _step_connect(self):
        gc.collect()
        response = requests.get(page_url(self.page), headers={"User-Agent": "badger-changelog"},
                                timeout=REQUEST_TIMEOUT)
        if response.status_code != 200:
            response.close()
            raise OSError("HTTP %d" % response.status_code)
        anchor_clock(getattr(response, "headers", None), self._ticks)
        self._response = response
        self._parser = feed.Parser(lazy=True)
        self.received = 0
        self._raw = getattr(response, "raw", None)
        if self._raw is None or not hasattr(self._raw, "read"):
            body = response.content
            if len(body) > MAX_PAGE_BYTES:
                raise ValueError("response larger than %d bytes" % MAX_PAGE_BYTES)
            self._close()
            self._parser.feed(body)
            self.state = PARSE
        else:
            self.state = READ

    def _step_read(self):
        chunk = self._raw.read(CHUNK)
        if chunk:
            self.received += len(chunk)
            if self.received > MAX_PAGE_BYTES:
                raise ValueError("response larger than %d bytes" % MAX_PAGE_BYTES)
            self._parser.feed(chunk)
            self._parser.work(self._over)
            return
        self._close()
        self.state = PARSE          # finish the items still waiting

    def _page_done(self):
        self._close()
        got = self._parser.items
        self._parser = None
        if not got and self.page == 1:
            raise ValueError("no items")
        seen = set(i["u"] for i in self.items)
        self.items.extend(i for i in got if i["u"] not in seen)
        if got and self.page < MAX_PAGES and self.need_more and self.need_more(self.items):
            self.page += 1
            self.state = CONNECT
        else:
            self.state = DONE

    def _over(self):
        """True once this frame's parsing time is used up."""
        return _ms() - self._step_started > SLICE_MS

    def _fail(self, message, detail=None):
        self._close()
        self.error = message
        self.detail = detail or message
        self.state = FAILED
        print("[changelog] refresh failed:", self.detail)

    def _close(self):
        if self._response is not None:
            try:
                self._response.close()
            except Exception:  # noqa: BLE001
                pass
        self._response = None
        self._raw = None

    def cancel(self):
        self._close()
        self.state = FAILED
        self.error = "cancelled"
