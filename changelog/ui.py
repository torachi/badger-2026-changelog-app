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
TABS_H = 22
FOOTER_H = 18
LIST_TOP = HEADER_H + TABS_H
LIST_BOTTOM = H - FOOTER_H
# Sizes are for reading at arm's length (about 40 cm).
ROW_H = 72
HEADLINE = 17       # MonaSans size for list headlines
HEADLINE_LH = 20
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
SIGN_QR = 92        # signage QR code, at most
TITLE_PX_S = 45     # story headline: sideways scroll speed
TITLE_HOLD_MS = 1500  # ...and how long it rests at the start
TITLE_GAP = 60      # ...and the gap before it repeats
PAD = 10

# Table-card markers in the article text (feed.ROW and feed.FIELD), plus the
# marker wrap() gives a card line's continuation lines.
ROW = "\x01"
FIELD = "\x02"
CONT = "\x03"
INDENT = {"": 0, ROW: 8, FIELD: 16, CONT: 16}

_fonts = {}
_wraps = {}
_title_widths = {}


def init(sans, small):
    _fonts["sans"] = sans
    _fonts["small"] = small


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
    screen.font = _fonts["small"]
    screen.pen = pen
    if align != "left":
        width, _ = screen.measure_text(text)
        x = x - width if align == "right" else x - width / 2
    screen.text(text, x, y)


def small_width(text):
    screen.font = _fonts["small"]
    return screen.measure_text(text)[0]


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


def fit_small(text, width):
    if small_width(text) <= width:
        return text
    while len(text) > 1 and small_width(text + "...") > width:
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

def _mark(x, y):
    """A small octocat-like mark: a white disc with a dark face."""
    screen.pen = WHITE
    screen.shape(shape.circle(x + 8, y + 8, 8))
    screen.pen = BG
    screen.shape(shape.circle(x + 8, y + 9, 4.5))
    screen.shape(shape.rectangle(x + 6, y + 12, 4, 4))


def header(view):
    rect_fill(0, 0, W, HEADER_H, PANEL)
    _mark(PAD, 5)
    sans("Changelog", PAD + 22, 5, 15, TEXT)
    if view.get("date"):
        small(view["date"], W - PAD, 10, MUTED, "right")
    rect_fill(0, HEADER_H - 1, W, 1, LINE)


def tabs(view):
    y = HEADER_H
    x = PAD
    for key, title, count in view["tabs"]:
        active = key == view["tab"]
        w = small_width(title) + 8 + small_width(str(count)) + 4
        small(title, x, y + 8, TEXT if active else MUTED)
        cw = small_width(str(count))
        tx = x + small_width(title) + 8
        box(tx - 4, y + 5, cw + 8, 13, SELECT if active else PANEL, 6)
        small(str(count), tx, y + 8, TEXT if active else MUTED)
        if active:
            rect_fill(x - 2, y + TABS_H - 3, w + 6, 2, TAB)
        x += w + 22
    small(view.get("hint", ""), W - PAD, y + 8, DIM, "right")
    rect_fill(0, y + TABS_H - 1, W, 1, LINE)


def footer(view):
    y = LIST_BOTTOM
    rect_fill(0, y, W, FOOTER_H, PANEL)
    rect_fill(0, y, W, 1, LINE)
    status = view.get("status")
    if status and status.get("busy"):
        small(status["text"], PAD, y + 6, ACCENT)
        progress = status.get("progress")
        bx = W - PAD - 90
        box(bx, y + 6, 90, 6, LINE, 3)
        if progress is not None:
            box(bx, y + 6, max(6, int(90 * progress)), 6, ACCENT, 3)
        else:
            # indeterminate: a block sliding back and forth
            phase = (badge.ticks // 15) % 140
            pos = phase if phase < 70 else 140 - phase
            box(bx + pos, y + 6, 20, 6, ACCENT, 3)
        return
    x = PAD
    if status and status.get("error"):
        small("! " + status["error"], x, y + 6, WARN)
        x += small_width("! " + status["error"]) + 10
    digest = view.get("digest")
    if digest is not None and not (status and status.get("error")):
        small("Yesterday", x, y + 6, MUTED)
        x += small_width("Yesterday") + 8
        # only the kinds that happened, short, so the line fits the width
        parts = [(digest[key] and "%d %s" % (digest[key], word), tone)
                 for key, word, tone in (("new", "new", KINDS["new"][2]),
                                         ("improved", "imp", KINDS["improved"][2]),
                                         ("retired", "ret", KINDS["retired"][2]),
                                         ("model", "model", MODEL[2]))]
        parts = [p for p in parts if p[0]] or [("no posts", DIM)]
        for text, tone in parts:
            small(text, x, y + 6, tone)
            x += small_width(text) + 8
    # the update time only where there is room for it
    updated = view.get("updated")
    if updated and x + small_width(updated) <= W - PAD:
        small(updated, W - PAD, y + 6, DIM, "right")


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
    footer(view)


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
        sans(line, PAD, y + 28 + i * HEADLINE_LH, HEADLINE, TEXT)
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


def _hints(*pairs):
    y = LIST_BOTTOM
    rect_fill(0, y, W, FOOTER_H, PANEL)
    rect_fill(0, y, W, 1, LINE)
    x = PAD
    for key, action in pairs:
        small(key, x, y + 6, TEXT)
        x += small_width(key) + 4
        small(action, x, y + 6, MUTED)
        x += small_width(action) + 14


# ---- a story (read by hand, or running as signage) ----------------------------------------------------------------------

SIGN_FOOT = 24       # footer: position, label and the time bar


def sign_text(item):
    """The story text under the headline: the whole post (it is also the detail view)."""
    return item["b"] or item["s"] or ""


def sign_layout(item):
    """(headline lines, text lines, text top y, visible text height).

    The headline is one line (it scrolls sideways when it is longer); the text
    beside the QR code fills the rest and scrolls up when it is longer.
    """
    title = [item["t"]]
    top = 34 + SIGN_TITLE_LH + 8
    text = wrap(sign_text(item), SIGN_BODY, W - 3 * PAD - SIGN_QR - 4)
    return title, text, top, H - SIGN_FOOT - 4 - top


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

    # pills and age
    x = pills(item, PAD + 4, 7, 14)
    age = view["age"]
    age_w = sans_width(age, 15)
    label = item["c"][0] if item["c"] else ""
    sans(fit(label, 15, W - PAD - age_w - 12 - x), x + 2, 8, 15, MUTED)
    sans(age, W - PAD, 8, 15, MUTED, "right")

    # headline: one line, running to the left when it is too long
    rect_fill(0, 34, 4, SIGN_TITLE_LH, bar)
    _marquee(item["t"], PAD + 4, 34, W - 2 * PAD - 4, view["title_ms"])

    # text, scrolled; clipped to its area
    previous = screen.clip
    screen.clip = rect(0, top, W - PAD - SIGN_QR - 6, visible)
    offset = view["offset"]
    first = int(offset // SIGN_BODY_LH)
    y = top - (offset - first * SIGN_BODY_LH)
    for line in text[first:first + visible // SIGN_BODY_LH + 2]:
        text_line(line, PAD + 4, y, SIGN_BODY, SIGN_BODY_LH, W - 3 * PAD - SIGN_QR - 8)
        y += SIGN_BODY_LH
    screen.clip = previous

    # QR code, bottom right
    code = view.get("qr")
    if code is not None:
        n = SIGN_QR // code.width
        size = n * code.width if n else SIGN_QR
        qx = W - PAD - size
        qy = H - SIGN_FOOT - 6 - size
        box(qx - 4, qy - 4, size + 8, size + 8, WHITE, 5)
        screen.blit(code, rect(0, 0, code.width, code.height), rect(qx, qy, size, size))

    # footer: position, status and time to the next story
    y = H - SIGN_FOOT
    rect_fill(0, y, W, SIGN_FOOT, PANEL)
    status = view.get("status")
    left = "%d / %d" % (view["index"] + 1, view["total"])
    if view.get("top"):
        left += "   TOP STORY"
    sans(left, PAD, y + 4, 13, MODEL[2] if view.get("top") else MUTED)
    if status and status.get("busy"):
        sans(status["text"], W - PAD, y + 4, 13, ACCENT, "right")
    elif status and status.get("error"):
        sans("! " + status["error"], W - PAD, y + 4, 13, WARN, "right")
    elif view["auto"]:
        sans("AUTO  " + view.get("clock", ""), W - PAD, y + 4, 13, DIM, "right")
    else:
        sans("Hold UP/DOWN: auto", W - PAD, y + 4, 13, DIM, "right")
    rect_fill(0, y, W, 2, LINE)
    if view["auto"]:
        rect_fill(0, y, int(W * min(1, view["progress"])), 2, bar)
    elif view["overflow"]:
        # manual: where the text is scrolled to
        rect_fill(0, y, int(W * min(1, view["offset"] / view["overflow"])), 2, LINE)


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
    _mark(W // 2 - 8, 70)
    sans("GitHub Changelog", W // 2, 96, 20, TEXT, "center")
    status = view.get("status")
    if status and status.get("busy"):
        sans(status["text"] + "...", W // 2, 130, 15, ACCENT, "center")
    elif status and status.get("error"):
        sans("! " + status["error"], W // 2, 130, 15, WARN, "center")
    else:
        sans(view.get("empty", "No stories yet"), W // 2, 130, 15, MUTED, "center")


# ---- settings ----------------------------------------------------------------------

def menu(view):
    """Settings: rows of (label, value, kind).

    kind "action" runs something, "sub" opens a page of choices, "radio" is one
    choice (value True when chosen) and "check" a label to watch.
    """
    rect_fill(0, 0, W, H, BG)
    header({"date": view.get("date")})
    y = HEADER_H + 4
    small(view.get("title", "SETTINGS"), PAD, y + 2, DIM)
    y += 14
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
                small("x", PAD + 3, y + 6, WHITE)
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
                small(("%s >" % value) if kind == "sub" else value, W - PAD, y + 7,
                      ACCENT if kind == "sub" else MUTED, "right")
        y += 20
    if len(rows) > visible:
        top = HEADER_H + 18
        track = visible * 20
        h = max(10, int(track * visible / len(rows)))
        bar_y = top + int((track - h) * first / max(1, len(rows) - visible))
        box(W - 4, bar_y, 3, h, LINE, 1)
    if view.get("main"):
        _hints(("SELECT/RIGHT", "Open"), ("LEFT", "Close"))
    elif rows and rows[0][2] == "check":
        _hints(("SELECT/RIGHT", "Toggle"), ("LEFT", "Back"))
    else:
        _hints(("SELECT/RIGHT", "Choose"), ("LEFT", "Back"))


def toast(title, detail, warn):
    w = max(sans_width(title, 13), small_width(detail)) + 24
    x = (W - w) // 2
    box(x, 96, w, 44, SHADE, 6)
    box(x, 96, w, 44, PANEL, 6)
    sans(title, W // 2, 102, 13, WARN if warn else TEXT, "center")
    small(detail, W // 2, 124, MUTED, "center")
