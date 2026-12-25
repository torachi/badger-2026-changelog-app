# Drawing for the Changelog app (HIRES, 320x240), in GitHub's dark theme.
# Everything here reads plain dicts built by __init__.py, so layout can change
# without touching the data or input logic.

W, H = 320, 240

BG = color.rgb(13, 17, 23)
PANEL = color.rgb(22, 27, 34)
SELECT = color.rgb(40, 48, 62)      # brightened: dark greys merge on the badge LCD
LINE = color.rgb(62, 70, 80)
TEXT = color.rgb(230, 237, 243)
MUTED = color.rgb(165, 173, 183)
DIM = color.rgb(125, 133, 143)
ACCENT = color.rgb(88, 166, 255)
TAB = color.rgb(247, 129, 102)      # GitHub's selected-tab underline
WARN = color.rgb(255, 166, 87)
WHITE = color.rgb(255, 255, 255)
SHADE = color.rgb(0, 0, 0, 170)

# kind -> (pill label, pill colour, text colour on dark)
KINDS = {
    "new": ("NEW", color.rgb(35, 134, 54), color.rgb(63, 185, 80)),
    "improved": ("IMPROVED", color.rgb(31, 111, 235), color.rgb(88, 166, 255)),
    "retired": ("RETIRED", color.rgb(218, 54, 51), color.rgb(248, 81, 73)),
    "other": ("UPDATE", color.rgb(110, 118, 129), color.rgb(165, 173, 183)),
}
MODEL = ("MODEL", color.rgb(137, 87, 229), color.rgb(163, 113, 247))

HEADER_H = 26
TABS_H = 24
NAV_H = 22          # the bottom row of every screen: what the buttons do
LIST_TOP = HEADER_H + TABS_H
LIST_BOTTOM = H - NAV_H
# Sizes are for reading at arm's length (about 40 cm). Every text is MonaSans.
ROW_H = 85          # two stories fill the list
HEADLINE = 18       # list headlines
HEADLINE_LH = 22
SMALL = 12          # tabs, counts, dates, settings values and the button row
META = 13           # labels and ages next to the pills
TITLE = 20          # article title
TITLE_LH = 24
BODY = 15           # article text
BODY_LH = 19
PILL = 12           # pill text
PILL_H = 18
SIGN_TITLE = 25     # signage headline
SIGN_TITLE_LH = 29
SIGN_BODY = 16      # signage summary
SIGN_BODY_LH = 20
QR_MAX = 196        # QR code screen: the code's size, at most
TITLE_PX_S = 45     # story headline: sideways scroll speed
TITLE_HOLD_MS = 1500  # ...and how long it rests at the start
TITLE_GAP = 60      # ...and the gap before it repeats
PAD = 10
TEXT_W = W - 2 * PAD - 8   # story text width

# Table-card markers in the article text (feed.ROW and feed.FIELD), plus the
# marker wrap() gives a card line's continuation lines.
ROW = "\x01"
FIELD = "\x02"
CONT = "\x03"
INDENT = {"": 0, ROW: 8, FIELD: 16, CONT: 16}

_fonts = {}
_wraps = {}
_title_widths = {}


def init(sans):
    _fonts["sans"] = sans


# ---- primitives ------------------------------------------------------------------

def sans(text, x, y, size, pen, align="left"):
    screen.font = _fonts["sans"]
    screen.pen = pen
    if align != "left":
        width, _ = screen.measure_text(text, size)
        x = x - width if align == "right" else x - width / 2
    screen.text(text, x, y, size)


def sans_width(text, size):
    screen.font = _fonts["sans"]
    return screen.measure_text(text, size)[0]


def small(text, x, y, pen, align="left"):
    sans(text, x, y, SMALL, pen, align)


def small_width(text):
    return sans_width(text, SMALL)


def box(x, y, w, h, pen, radius=4):
    screen.pen = pen
    screen.shape(shape.rounded_rectangle(x, y, w, h, radius, radius, radius, radius))


def rect_fill(x, y, w, h, pen):
    screen.pen = pen
    screen.rectangle(x, y, w, h)


def pill(text, x, y, fill, size=PILL):
    """A GitHub-label style pill; returns its width."""
    h = size + 6
    w = sans_width(text, size) + size
    box(x, y, w, h, fill, h // 2)
    sans(text, x + size // 2, y + 2, size, WHITE)
    return w


def fit(text, size, width):
    """Shorten text with an ellipsis until it fits `width` at MonaSans `size`."""
    if sans_width(text, size) <= width:
        return text
    while len(text) > 1 and sans_width(text + "...", size) > width:
        text = text[:-1]
    return text.rstrip() + "..."


def wrap(text, size, width):
    """Word-wrap `text` (lines separated by \\n) at MonaSans `size`; cached."""
    key = (text, size, width)
    lines = _wraps.get(key)
    if lines is not None:
        return lines
    lines = []
    for para in text.split("\n"):
        # table cards (feed.ROW / feed.FIELD) are indented, so they wrap
        # narrower and every wrapped line keeps a marker
        mark = para[:1] if para[:1] in (ROW, FIELD) else ""
        if mark:
            para = para[1:]
        cont = CONT if mark else ""
        limit = width - INDENT[mark]
        start = len(lines)
        line = ""
        for word in para.split(" "):
            trial = word if not line else line + " " + word
            if line and sans_width(trial, size) > limit:
                lines.append(line)
                line = word
            else:
                line = trial
            # a single word wider than the line is cut, not overflowed
            while sans_width(line, size) > limit and len(line) > 1:
                cut = len(line) - 1
                while cut > 1 and sans_width(line[:cut], size) > limit:
                    cut -= 1
                lines.append(line[:cut])
                line = line[cut:]
        lines.append(line)
        if mark:
            lines[start] = mark + lines[start]
            for i in range(start + 1, len(lines)):
                lines[i] = cont + lines[i]
    if len(_wraps) > 80:
        _wraps.clear()
    _wraps[key] = lines
    return lines


def text_line(line, x, y, size, lh, width):
    """One wrapped line of article text; table cards get a panel and indents."""
    mark = line[:1]
    if mark not in (ROW, FIELD, CONT):
        sans(line, x + (4 if line.startswith("- ") else 0), y, size, TEXT)
        return
    line = line[1:]
    rect_fill(x - 2, y - 2, width + 4, lh, PANEL)
    if mark == ROW:
        rect_fill(x - 2, y - 2, 3, lh, ACCENT)
        sans(line, x + INDENT[ROW], y, size, TEXT)
        return
    x += INDENT[mark]
    colon = line.find(": ") if mark == FIELD else -1
    if colon > 0:
        head = line[:colon + 2]
        sans(head, x, y, size, MUTED)
        sans(line[colon + 2:], x + sans_width(head, size), y, size, TEXT)
    else:
        sans(line, x, y, size, TEXT)


def kind_style(item):
    return KINDS.get(item["k"], KINDS["other"])


def pills(item, x, y, size=PILL):
    """Kind pill, then MODEL when it applies; returns the x after them."""
    label, fill, _ = kind_style(item)
    x += pill(label, x, y, fill, size) + 5
    if item.get("m"):
        x += pill(MODEL[0], x, y, MODEL[1], size) + 5
    return x


# ---- shared chrome -----------------------------------------------------------------

def header(view):
    """"GitHub Changelog", then the refresh status, or else the date and time."""
    rect_fill(0, 0, W, HEADER_H, PANEL)
    sans("GitHub", PAD, 5, 15, TEXT)
    sans("Changelog", PAD + sans_width("GitHub ", 15), 5, 15, MUTED)
    status = view.get("status")
    if status and status.get("busy"):
        progress = status.get("progress")
        text = status["text"] + ("  %d%%" % int(progress * 100) if progress is not None else "...")
        small(text, W - PAD, 7, ACCENT, "right")
    elif status and status.get("error"):
        small("! " + status["error"], W - PAD, 7, WARN, "right")
    elif view.get("date"):
        small(view["date"], W - PAD, 7, MUTED, "right")
    rect_fill(0, HEADER_H - 1, W, 1, LINE)


def tabs(view):
    """Watched / All with their counts, then yesterday's digest where it fits."""
    y = HEADER_H
    x = PAD
    for key, title, count in view["tabs"]:
        active = key == view["tab"]
        tone = TEXT if active else MUTED
        small(title, x, y + 5, tone)
        cx = x + small_width(title) + 8
        cw = small_width(str(count))
        box(cx - 5, y + 4, cw + 10, 16, SELECT if active else PANEL, 8)
        small(str(count), cx, y + 5, tone)
        w = cx + cw + 5 - x
        if active:
            rect_fill(x - 2, y + TABS_H - 3, w + 4, 2, TAB)
        x += w + 16
    digest = view.get("digest")
    if digest is not None:
        # only the kinds that happened, as many as fit, right-aligned
        parts = [("%d %s" % (digest[key], word), tone)
                 for key, word, tone in (("new", "new", KINDS["new"][2]),
                                         ("retired", "ret", KINDS["retired"][2]),
                                         ("model", "model", MODEL[2]),
                                         ("improved", "imp", KINDS["improved"][2]))
                 if digest[key]] or [("none", DIM)]
        label = "Yesterday"
        room = W - PAD - x
        widths = [small_width(t) + 6 for t, _ in parts]
        while parts and small_width(label) + 6 + sum(widths) > room:
            parts.pop()
            widths.pop()
        if parts:
            rx = W - PAD - sum(widths) + 6
            small(label, rx - small_width(label) - 6, y + 5, DIM)
            for (text, tone), w in zip(parts, widths):
                small(text, rx, y + 5, tone)
                rx += w
    rect_fill(0, y + TABS_H - 1, W, 1, LINE)


def nav(left=None, right=None, select=None, progress=None, tone=None):
    """The button row at the bottom, laid out like the buttons under the screen:
    Left, Right and Select from left to right, each action above its button.
    An optional progress line runs along its top edge."""
    y = LIST_BOTTOM
    rect_fill(0, y, W, NAV_H, PANEL)
    rect_fill(0, y, W, 1, LINE)
    if progress is not None:
        rect_fill(0, y, int(W * min(1, max(0, progress))), 2, tone or ACCENT)
    third = W // 3
    for slot, (icon, action) in enumerate(((_icon_left, left), (_icon_right, right),
                                           (_icon_select, select))):
        if slot:
            rect_fill(slot * third, y + 5, 1, NAV_H - 10, LINE)
        if not action:
            continue
        w = 12 + small_width(action)
        x = slot * third + (third - w) // 2
        icon(x, y + 6, TEXT)
        small(action, x + 12, y + 5, MUTED)


def _icon_left(x, y, pen):
    sans("<", x, y - 1, SMALL, pen)


def _icon_right(x, y, pen):
    sans(">", x + 1, y - 1, SMALL, pen)


def _icon_select(x, y, pen):
    """The return arrow printed on the Select button."""
    screen.pen = pen
    screen.line(x + 8, y, x + 8, y + 6)
    screen.line(x + 8, y + 6, x + 1, y + 6)
    screen.line(x + 1, y + 6, x + 4, y + 3)
    screen.line(x + 1, y + 6, x + 4, y + 9)


# ---- the list ----------------------------------------------------------------------

def news_list(view):
    rect_fill(0, 0, W, H, BG)
    items = view["items"]
    if not items:
        _empty(view)
    else:
        first = view["first"]
        y = LIST_TOP
        for index in range(first, len(items)):
            if y >= LIST_BOTTOM:
                break
            _row(items[index], y, index == view["selected"], index < view["top"], view)
            y += ROW_H
        _scrollbar(len(items), first, (LIST_BOTTOM - LIST_TOP) / ROW_H)
    header(view)
    tabs(view)
    nav("Settings", "Open", "Show All" if view["tab"] == "watched" else "Show Watched")


def _row(item, y, selected, top, view):
    _, _, tone = kind_style(item)
    if selected:
        rect_fill(0, y, W, ROW_H, SELECT)
    elif top:
        rect_fill(0, y, W, ROW_H, PANEL)
    if top or selected:
        rect_fill(0, y + 3, 3, ROW_H - 6, MODEL[2] if item.get("m") else tone)
    x = pills(item, PAD, y + 6)
    age = view["ago"](item)
    age_w = sans_width(age, META)
    label = item["c"][0] if item["c"] else ""
    sans(fit(label, META, W - PAD - age_w - 12 - x), x + 2, y + 7, META, MUTED)
    sans(age, W - PAD - 4, y + 7, META, MUTED, "right")
    lines = wrap(item["t"], HEADLINE, W - 2 * PAD - 6)
    for i, line in enumerate(lines[:2]):
        if i == 1 and len(lines) > 2:
            line = fit(line + " " + lines[2], HEADLINE, W - 2 * PAD - 6)
        sans(line, PAD, y + 30 + i * HEADLINE_LH, HEADLINE, TEXT)
    rect_fill(PAD, y + ROW_H - 1, W - 2 * PAD, 1, PANEL if not selected else SELECT)


def _scrollbar(total, first, visible):
    if total <= visible:
        return
    track = LIST_BOTTOM - LIST_TOP - 4
    h = max(12, int(track * visible / total))
    y = LIST_TOP + 2 + int((track - h) * first / max(1, total - visible))
    box(W - 4, y, 3, h, LINE, 1)


def _empty(view):
    msg = view.get("empty") or "No stories yet"
    sans(msg, W / 2, 100, 15, MUTED, "center")
    small(view.get("empty_hint", ""), W / 2, 124, DIM, "center")


# ---- a story (read by hand, or running as signage) ----------------------------------------------------------------------

def sign_text(item):
    """The story text under the headline: the whole post (it is also the detail view)."""
    return item["b"] or item["s"] or ""


def sign_layout(item):
    """(headline lines, text lines, text top y, visible text height).

    The headline is one line (it scrolls sideways when it is longer); the text
    takes the full width below it and scrolls up when it is longer.
    """
    title = [item["t"]]
    top = 34 + SIGN_TITLE_LH + 8
    text = wrap(sign_text(item), SIGN_BODY, TEXT_W)
    return title, text, top, LIST_BOTTOM - 4 - top


def sign_overflow(item):
    """How far the text scrolls: until its last line reaches the top (0 when it all fits)."""
    _, text, _, visible = sign_layout(item)
    if len(text) * SIGN_BODY_LH <= visible:
        return 0
    return (len(text) - 1) * SIGN_BODY_LH


def sign(view):
    item = view["item"]
    rect_fill(0, 0, W, H, BG)
    _, _, tone = kind_style(item)
    bar = MODEL[2] if item.get("m") else tone
    title, text, top, visible = sign_layout(item)

    # pills and label; a play icon in AUTO, position and age on the right
    x = pills(item, PAD + 4, 7, 14)
    age = view["age"]
    where = "%d/%d" % (view["index"] + 1, view["total"])
    right = W - PAD - sans_width(age, 15)
    sans(age, W - PAD, 8, 15, MUTED, "right")
    right -= sans_width(where, 15) + 8
    sans(where, right, 8, 15, MODEL[2] if view.get("top") else DIM)
    if view["auto"]:
        right -= 16
        _icon_play(right, 10, ACCENT)
    label = item["c"][0] if item["c"] else ""
    sans(fit(label, 15, right - 10 - x), x + 2, 8, 15, MUTED)

    # headline: one line, running to the left when it is too long
    rect_fill(0, 34, 4, SIGN_TITLE_LH, bar)
    _marquee(item["t"], PAD + 4, 34, W - 2 * PAD - 4, view["title_ms"])

    # text, scrolled; clipped to its area
    previous = screen.clip
    screen.clip = rect(0, top, W - PAD, visible)
    offset = view["offset"]
    first = int(offset // SIGN_BODY_LH)
    y = top - (offset - first * SIGN_BODY_LH)
    for line in text[first:first + visible // SIGN_BODY_LH + 2]:
        text_line(line, PAD + 4, y, SIGN_BODY, SIGN_BODY_LH, TEXT_W)
        y += SIGN_BODY_LH
    screen.clip = previous

    status = view.get("status")
    busy = status and status.get("busy")
    reload = None if busy else "Hold: reload"
    # buttons; the line on top shows the time left (AUTO) or the scroll position
    if view["auto"]:
        nav("List", reload, "QR code", progress=view["progress"], tone=bar)
    else:
        nav("List", reload, "QR code",
            progress=view["offset"] / view["overflow"] if view["overflow"] else None, tone=LINE)
    if busy:
        _loading()


def _loading():
    """A pill in the middle slot of the button row while a refresh runs: the
    signage stands still whenever a request waits for its answer."""
    text = "Loading..."
    pill(text, (W - sans_width(text, PILL) - PILL) // 2, LIST_BOTTOM + 3, KINDS["improved"][1])


def _icon_play(x, y, pen):
    """AUTO: a play triangle."""
    screen.pen = pen
    screen.shape(shape.custom([vec2(x, y), vec2(x + 10, y + 6), vec2(x, y + 12)]))


def qr(view):
    """The story's QR code, large, with its headline beside it."""
    item = view["item"]
    rect_fill(0, 0, W, H, BG)
    code = view["qr"]
    size = 0
    area = LIST_BOTTOM - 16
    if code is not None:
        n = min(QR_MAX, area) // code.width
        size = n * code.width if n else min(QR_MAX, area)
        qy = (LIST_BOTTOM - size) // 2
        box(PAD - 4, qy - 4, size + 8, size + 8, WHITE, 6)
        screen.blit(code, rect(0, 0, code.width, code.height), rect(PAD, qy, size, size))
    x = PAD + size + 14
    width = W - x - PAD
    sans("Scan to read", x, 12, 15, TEXT)
    sans("on your phone", x, 30, 13, MUTED)
    pills(item, x, 54)
    y = 80
    for line in wrap(item["t"], 13, width)[:6]:
        sans(line, x, y, 13, TEXT)
        y += 17
    host = item["u"].split("/")[2] if item["u"].count("/") >= 2 else item["u"]
    small(fit(host, SMALL, width), x, LIST_BOTTOM - 20, DIM)
    if view.get("auto"):
        _icon_play(W - PAD - 10, 14, DIM)   # AUTO resumes on the way back
    nav("List", None, "Back")


def _marquee(text, x, y, width, ms):
    """One line of headline that scrolls left in a loop when it does not fit:
    still for TITLE_HOLD_MS, then TITLE_PX_S pixels a second."""
    w = _title_widths.get(text)
    if w is None:
        if len(_title_widths) > 40:
            _title_widths.clear()
        w = _title_widths[text] = sans_width(text, SIGN_TITLE)
    if w <= width:
        sans(text, x, y, SIGN_TITLE, TEXT)
        return
    span = w + TITLE_GAP
    shift = max(0, ms - TITLE_HOLD_MS) * TITLE_PX_S // 1000 % span
    previous = screen.clip
    screen.clip = rect(x, y - 2, width, SIGN_TITLE_LH + 4)
    sans(text, x - shift, y, SIGN_TITLE, TEXT)
    sans(text, x - shift + span, y, SIGN_TITLE, TEXT)
    screen.clip = previous


def sign_empty(view):
    rect_fill(0, 0, W, H, BG)
    sans("GitHub Changelog", W // 2, 90, 20, TEXT, "center")
    status = view.get("status")
    if status and status.get("busy"):
        sans(status["text"] + "...", W // 2, 130, 15, ACCENT, "center")
    elif status and status.get("error"):
        sans("! " + status["error"], W // 2, 130, 15, WARN, "center")
    else:
        sans(view.get("empty", "No stories yet"), W // 2, 130, 15, MUTED, "center")
    nav("List")


# ---- settings ----------------------------------------------------------------------

def menu(view):
    """Settings: rows of (label, value, kind).

    kind "action" runs something, "sub" opens a page of choices, "radio" is one
    choice (value True when chosen) and "check" a label to watch.
    """
    rect_fill(0, 0, W, H, BG)
    header({"date": view.get("date")})
    y = HEADER_H + 4
    small(view.get("title", "SETTINGS"), PAD, y, DIM)
    y += 16
    rows = view["rows"]
    first = view["first"]
    visible = int((LIST_BOTTOM - y) // 20)
    for index in range(first, min(len(rows), first + visible)):
        label, value, kind = rows[index]
        if index == view["selected"]:
            rect_fill(0, y, W, 20, SELECT)
            rect_fill(0, y + 2, 3, 16, TAB)
        if kind == "check":
            box(PAD, y + 4, 12, 12, ACCENT if value else LINE, 3)
            if value:
                screen.pen = WHITE
                screen.shape(shape.rounded_rectangle(PAD + 3, y + 7, 6, 6, 1, 1, 1, 1))
            sans(fit(label, 13, W - 3 * PAD - 16), PAD + 18, y + 3, 13, TEXT)
        elif kind == "radio":
            screen.pen = ACCENT if value else LINE
            screen.shape(shape.circle(PAD + 6, y + 10, 6))
            if value:
                screen.pen = WHITE
                screen.shape(shape.circle(PAD + 6, y + 10, 2.5))
            sans(fit(label, 13, W - 3 * PAD - 16), PAD + 18, y + 3, 13, TEXT)
        else:
            sans(label, PAD, y + 3, 13, TEXT)
            if value is not None:
                small(("%s >" % value) if kind == "sub" else value, W - PAD, y + 4,
                      ACCENT if kind == "sub" else MUTED, "right")
        y += 20
    if len(rows) > visible:
        top = HEADER_H + 20
        track = visible * 20
        h = max(10, int(track * visible / len(rows)))
        bar_y = top + int((track - h) * first / max(1, len(rows) - visible))
        box(W - 4, bar_y, 3, h, LINE, 1)
    if view.get("main"):
        nav("Close", "Open", "Open")
    elif rows and rows[0][2] == "check":
        nav("Back", "Toggle", "Toggle")
    else:
        nav("Back", "Choose", "Choose")


def toast(title, detail, warn):
    w = max(sans_width(title, 15), small_width(detail)) + 28
    x = (W - w) // 2
    box(x, 92, w, 52, PANEL, 8)
    box(x, 92, w, 2, LINE, 1)
    sans(title, W // 2, 99, 15, WARN if warn else TEXT, "center")
    small(detail, W // 2, 122, MUTED, "center")
