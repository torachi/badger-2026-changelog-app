# Streaming parser for the GitHub Changelog RSS feed.
#
# The badge reads the feed in small chunks between frames, so the parser takes
# bytes as they arrive and cuts out each complete <item>; the raw XML is never
# held in full. Turning an item into a dict takes up to 300 ms on the badge,
# far longer than a frame, so on the badge (lazy=True) that work is done in
# slices by work(), a little every frame. Only the standard string methods are
# used, so the same code runs in MicroPython and in the desktop tests.

import clock

# changelog-type category -> kind
KINDS = {"Release": "new", "Improvement": "improved", "Retired": "retired"}

# Title words that mark a Copilot model announcement. Prefixes match the start
# of a word ("claude" matches "Claude", "gpt" matches "GPT-5.5").
MODEL_PREFIXES = ("model", "gpt", "claude", "gemini", "opus", "sonnet", "haiku",
                  "fable", "grok", "kimi", "mai-", "llama", "mistral", "codex",
                  "deepseek", "qwen", "raptor")
MODEL_WORDS = ("o1", "o3", "o4-mini")

_MONTHS = tuple(m.lower() for m in clock.MONTHS)   # MicroPython str has no .title()

MAX_SUMMARY = 400
# Line markers in the article text for table cards (see html_text).
ROW = "\x01"
FIELD = "\x02"
MAX_BODY = 2000
MAX_ITEM_BYTES = 32 * 1024   # a real item is 3-5 KB; skip anything far larger
SLICE_TAGS = 4               # HTML tags converted between two checks of the time budget (a few ms)

# Characters outside ASCII that the badge fonts cannot draw.
_FOLD = {
    "‘": "'", "’": "'", "“": '"', "”": '"',
    "–": "-", "—": "-", "…": "...", " ": " ",
    "•": "-", "×": "x", "→": "->", "é": "e",
}
_ENTITIES = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'", "nbsp": " ",
             "hellip": "...", "rsquo": "'", "lsquo": "'", "rdquo": '"', "ldquo": '"',
             "ndash": "-", "mdash": "-"}

# block-level tags that start a new line in the article text
_BREAKS = ("p", "/p", "br", "br/", "li", "tr", "/tr", "h1", "h2", "h3", "h4",
           "/h1", "/h2", "/h3", "/h4", "ul", "/ul", "ol", "/ol", "table", "/table",
           "div", "/div", "blockquote", "/blockquote")


class Parser:
    """Feed it chunks of the RSS body; complete items appear in `items`.

    With lazy=True, feed() only cuts items out, and work() parses them.
    """

    def __init__(self, lazy=False):
        self.items = []
        self.lazy = lazy
        self._buf = b""
        self._waiting = []     # item texts not parsed yet
        self._job = None       # the generator parsing the current one

    def busy(self):
        return bool(self._waiting) or self._job is not None

    def work(self, over=None):
        """Parse waiting items until `over()` says the time is up; True when done."""
        while self.busy():
            if self._job is None:
                self._job = _item_steps(self._waiting.pop(0))
            try:
                next(self._job)
            except StopIteration as done:
                self._job = None
                if done.value is not None:
                    self.items.append(done.value)
            except (UnicodeError, ValueError):
                self._job = None
            if over is not None and over():
                return not self.busy()
        return True

    def feed(self, chunk):
        self._buf += chunk
        while True:
            start = self._buf.find(b"<item>")
            if start < 0:
                self._buf = self._buf[-6:]   # keep a split "<item" tail
                return
            end = self._buf.find(b"</item>", start)
            if end < 0:
                if start:
                    self._buf = self._buf[start:]
                if len(self._buf) > MAX_ITEM_BYTES:
                    self._buf = self._buf[6:]  # give up on this item
                return
            raw = self._buf[start + 6:end]
            self._buf = self._buf[end + 7:]
            try:
                self._waiting.append(raw.decode("utf-8"))
            except UnicodeError:
                continue
            if not self.lazy:
                self.work()


# ---- one item ---------------------------------------------------------------------

def parse_item(text):
    """The XML between <item> and </item> -> dict, or None without a title or link."""
    return _run(_item_steps(text))


def _run(steps):
    """Run a generator from the *_steps functions to the end; its return value."""
    try:
        while True:
            next(steps)
    except StopIteration as done:
        return done.value


def _item_steps(text):
    """parse_item as a generator that yields between slices of work.

    Keys are short because the items are saved to /state:
    t title, u link, at Unix time, k kind, c labels, m model news,
    s summary, b article text.
    """
    title = clean(_cdata(_tag(text, "title")))
    link = _cdata(_tag(text, "link")).strip()
    if not title or not link.startswith("https://"):
        return None
    kind = "other"
    labels = []
    for domain, value in _categories(text):
        if domain == "changelog-type":
            kind = KINDS.get(value, "other")
        elif value and value not in labels:
            labels.append(value)
    summary = yield from _html_steps(_first_paragraph(_cdata(_tag(text, "description"))), MAX_SUMMARY)
    body = _cdata(_tag(text, "content:encoded"))
    cut = body.find("share-your-feedback")
    if cut >= 0:
        body = body[:body.rfind("<", 0, cut)]
    tables = []
    body = yield from _html_steps(body, MAX_BODY, tables)
    item = {
        "t": title,
        "u": link,
        "at": parse_date(_tag(text, "pubDate")),
        "k": kind,
        "c": labels,
        "s": summary,
        "b": body,
    }
    # deprecation posts list the models in a table headed "Model"
    item["m"] = is_model(item) or any(t and t[0].lower() == "model" for t in tables) \
        and "Copilot" in labels
    return item


def is_model(item):
    """True for Copilot model launches, changes and deprecations."""
    if "Copilot" not in item["c"]:
        return False
    word = ""
    for ch in item["t"].lower() + " ":
        if ch.isalpha() or ch.isdigit() or ch in "-.":
            word += ch
            continue
        if word:
            word = word.strip("-.")
            if word in MODEL_WORDS:
                return True
            for prefix in MODEL_PREFIXES:
                if word.startswith(prefix):
                    return True
        word = ""
    return False


def parse_date(text):
    """RFC 822 date ("Fri, 18 Dec 2026 19:18:01 +0000") -> Unix seconds, 0 if unreadable."""
    parts = text.replace(",", " ").split()
    if len(parts) >= 5 and not parts[0][0].isdigit():
        parts = parts[1:]
    try:
        day = int(parts[0])
        month = _MONTHS.index(parts[1][:3].lower()) + 1
        year = int(parts[2])
        hh, mm, ss = (int(v) for v in (parts[3].split(":") + ["0"])[:3])
        offset = 0
        if len(parts) > 4 and parts[4][:1] in "+-" and len(parts[4]) == 5:
            sign = -1 if parts[4][0] == "-" else 1
            offset = sign * (int(parts[4][1:3]) * 3600 + int(parts[4][3:5]) * 60)
    except (IndexError, ValueError):
        return 0
    return clock.from_civil(year, month, day, hh, mm, ss) - offset


# ---- HTML to plain text ---------------------------------------------------------

def html_text(html, limit, tables=None):
    """Plain ASCII text with one paragraph per line; see _html_steps."""
    return _run(_html_steps(html, limit, tables))


def _html_steps(html, limit, tables=None):
    """Plain ASCII text with one paragraph per line, at most `limit` characters.

    List items start with "- ". Tables become one card per row, because the
    badge is too narrow for columns: a ROW line with the first cell, then a
    FIELD line "Header: value" for each other cell. The header rows of any
    tables are appended to `tables` when it is given.
    """
    out = []
    size = [0]          # a list, so emit() can update it without nonlocal
    pos = 0
    line = ""
    headers = None
    row = None          # cells of the table row being read, None outside a row
    header_row = False

    def emit(text):
        if text:
            out.append(text)
            size[0] += len(text) + 1

    tags = 0
    while pos < len(html) and size[0] < limit:
        tags += 1
        if tags % SLICE_TAGS == 0:
            yield
        lt = html.find("<", pos)
        if lt < 0:
            lt = len(html)
        if lt > pos:
            line += html[pos:lt]
        if lt >= len(html):
            break
        gt = html.find(">", lt)
        if gt < 0:
            break
        tag = html[lt + 1:gt].strip().lower()
        name = tag.split(" ", 1)[0]
        pos = gt + 1
        if name == "table":
            emit(clean(line))
            line = ""
            headers = None
        elif name == "tr":
            row = []
            header_row = True
            line = ""
        elif name in ("td", "th", "/td", "/th"):
            if row is not None:
                text = clean(line)
                if name[0] == "/":
                    row.append(text)
                elif text:              # text before an unclosed cell
                    row.append(text)
                if name in ("td", "/td"):
                    header_row = False
            line = ""
        elif name == "/tr":
            if row:
                if header_row and headers is None:
                    headers = row
                    if tables is not None:
                        tables.append(row)
                else:
                    emit(ROW + row[0])
                    for i in range(1, len(row)):
                        if row[i]:
                            head = headers[i] if headers and i < len(headers) else ""
                            emit(FIELD + (head + ": " if head else "") + row[i])
            row = None
            line = ""
        elif name in _BREAKS:
            if row is None:
                emit(clean(line))
                line = "- " if name == "li" else ""
        elif name in ("script", "style"):
            close = html.find("</" + name, pos)
            pos = len(html) if close < 0 else close
    if size[0] < limit:
        emit(clean(line))
    joined = "\n".join(t for t in out if t != "-")
    if len(joined) > limit:
        joined = joined[:limit].rstrip() + "..."
    return joined


def clean(text):
    """Decode entities, fold to ASCII and collapse whitespace.

    Written for MicroPython speed: the string methods run in C, and the slow
    per-character loop only runs for the rare text that is still not ASCII.
    """
    text = _entities(text)
    if len(text.encode()) != len(text):          # some character is not ASCII
        for ch, ascii in _FOLD.items():
            if ch in text:
                text = text.replace(ch, ascii)
        if len(text.encode()) != len(text):
            text = "".join(ch for ch in text if ch < "\x80")
    return " ".join(text.split())


def _entities(text):
    if "&" not in text:
        return text
    out = []
    pos = 0
    while True:
        amp = text.find("&", pos)
        if amp < 0:
            out.append(text[pos:])
            return "".join(out)
        semi = text.find(";", amp, amp + 10)
        out.append(text[pos:amp])
        if semi < 0:
            out.append("&")
            pos = amp + 1
            continue
        name = text[amp + 1:semi]
        if name.startswith("#"):
            try:
                code = int(name[2:], 16) if name[1:2] in ("x", "X") else int(name[1:])
                out.append(chr(code))
            except ValueError:
                out.append(text[amp:semi + 1])
        else:
            out.append(_ENTITIES.get(name, text[amp:semi + 1]))
        pos = semi + 1


# ---- XML helpers ------------------------------------------------------------------

def _tag(text, name):
    start = text.find("<" + name)
    if start < 0:
        return ""
    start = text.find(">", start)
    end = text.find("</" + name + ">", start)
    if start < 0 or end < 0:
        return ""
    return text[start + 1:end]


def _cdata(text):
    text = text.strip()
    if text.startswith("<![CDATA[") and text.endswith("]]>"):
        return text[9:-3]
    return _entities(text)


def _categories(text):
    pos = 0
    while True:
        start = text.find("<category", pos)
        if start < 0:
            return
        gt = text.find(">", start)
        end = text.find("</category>", gt)
        if gt < 0 or end < 0:
            return
        attrs = text[start:gt]
        domain = ""
        i = attrs.find('domain="')
        if i >= 0:
            domain = attrs[i + 8:attrs.find('"', i + 8)]
        yield domain, clean(_cdata(text[gt + 1:end]))
        pos = end + 11


def _first_paragraph(html):
    end = html.find("</p>")
    return html if end < 0 else html[:end]
