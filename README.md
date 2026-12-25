# GitHub Changelog for the GitHub Universe 2026 badge

A news reader and sign for the [GitHub Changelog](https://github.blog/changelog/)
on the [GitHub Universe 2026 badge](https://github.com/badger/home) (a custom
Pimoroni Tufty 2350). It shows one story at a time in type you can read from
about 40 cm, can scroll and move on by itself, lifts Copilot model news and
retirements to the top, labels each story like a GitHub issue, and shows a QR
code that opens the full post on your phone.

[日本語版 README](README.ja.md)

| Story in AUTO (signage) | A few seconds later |
| --- | --- |
| ![A model deprecation as the top story](docs/signage.png) | ![The same story with its text scrolled](docs/signage-scroll.png) |
| **Story, read by hand** | **Story list** |
| ![A story scrolled by hand](docs/story.png) | ![Story list with model news at the top](docs/list.png) |
| **QR code** | **Settings** |
| ![The story's QR code](docs/qr.png) | ![Settings: refresh, stories, labels, fetch, start screen, story time and time zone](docs/settings.png) |

<sub>Screenshots from a badge on 21 December 2026 (UTC+9).</sub>

## Features

- **Three screens.** The settings, the story list and a story (with its QR
  code one Select away), side by side
  and driven with Up, Down, Left, Right and Select only.
- **Automatic time zone** from the badge's public IP address (ipwho.is, with
  ipapi.co as a fallback), so "today" and "yesterday" are local.
- **Story and signage in one.** A story has a 25 px headline and the whole
  post in 16 px type across the full width. Up/Down scroll it; hold Up or
  Down and it runs as signage (AUTO, a play icon): the text scrolls until its
  last line reaches the top, then the next story follows. When a refresh
  brings new stories, the next one is the newest of them. Select shows the
  story's QR code, pausing AUTO until you go back.
- **Top stories.** Copilot model launches, changes and deprecations, then
  retirements, from today and yesterday come first. Model news is detected
  from the Copilot label plus model names in the title (Claude, GPT, Gemini
  and others) or a "Model" table in the post.
- **GitHub-style labels.** NEW (Release), IMPROVED (Improvement) and RETIRED
  (Retired) pills from the feed's changelog type, MODEL for model news, and the
  product label (Copilot, Actions, ...).
- **Watched or All.** Tick the labels you follow in Settings.
- **The last 7 days** of stories by default (2, 3, 7 or 14 days in
  Settings). The feed has 10 stories a page, so the app reads older pages
  until the days are covered: 7 days was 4 pages, about 25 s on the badge.
  Each refresh replaces the stories kept on the badge, so older ones are
  deleted rather than piling up.
- **Yesterday's digest** beside the tabs: new, retired, model and improved
  counts for local yesterday, as many as fit.
- **A button row at the bottom of every screen** shows what Left, Right and
  Select do, each above its button; the refresh status and the clock sit in
  the header. A story or the signage shows "Loading..." in the middle of the
  row during a refresh, as scrolling pauses while a request waits.
- **Stays responsive while fetching.** Parsing a story takes up to 0.3 s on
  the badge, so it runs in 12 ms slices between frames, and the stories are
  saved a few at a time. Only opening each connection (about 0.4 s a page)
  still pauses the screen.
- **Readable posts.** Lists are kept, and each table row becomes a card, so a
  deprecation notice shows "Kimi K3" with "Deprecation date: 2026-12-18" and
  "Suggested alternative: Kimi K3.1 Pro" under it.
- **QR code** for every post, made on the badge (`image.qr`) and shown
  large on its own screen.
- **Works offline** from the last download in `/state`, and stays responsive
  while downloading: the feed (about 40 KB a page, 6 s on the badge) is read
  in 512-byte pieces between frames and parsed as it arrives.

## Requirements

- A GitHub Universe 2026 badge with the October 2026 firmware or later
  (tested on the 2026-10-13 build, MicroPython 1.29.0-preview).
- Wi-Fi details on the badge (Settings app, or `secrets.py` over USB).
- Internet access to `blog.github.com`, an NTP server, and `ipwho.is` or
  `ipapi.co` for the automatic time zone (they see the badge's public IP
  address; choose a fixed time zone in Settings to turn this off).
- On your computer: `mpremote` (`python3 -m pip install mpremote`).

## Install

The badge's `/system` partition is read-only over the serial REPL, so install
through its USB mass-storage mode.

```bash
git clone https://github.com/torachi/badger-2026-changelog-app.git
cd badger-2026-changelog-app
python3 -m mpremote devs                    # find the badge, e.g. /dev/cu.usbmodemXXXX
PORT=/dev/cu.usbmodemXXXX               # use the path from "devs"
python3 -m mpremote connect "$PORT" exec "import powman; powman.reset_into_msc()"
```

The command ends with `Device not configured`: that is the badge rebooting into
mass-storage mode. When the `BADGER` volume appears (macOS: `/Volumes/BADGER`):

```bash
cp -R changelog /Volumes/BADGER/apps/
diskutil eject /Volumes/BADGER              # then reset the badge
```

Open **changelog** from the badge menu. On Linux the volume is usually under
`/media/$USER/BADGER`; on Windows it is a new drive letter.

**Menu icon (optional).** The stock October 2026 menu draws only its built-in
icons, so the app shows a generic one. badger/home ships a patched menu that
draws each app's `icon.png`; to use it, copy
[`badge/apps/menu/app.py`](https://github.com/badger/home/blob/main/badge/apps/menu/app.py)
from badger/home to `/Volumes/BADGER/apps/menu/app.py` during the same
mass-storage session. Back up the original first.

## Using it

See [`changelog/README.md`](changelog/README.md) for the buttons. In short:
the settings, the story list and a story sit side by side, and Left/Right
move between them. On the story list, Up/Down choose, Right opens the story
and Select switches between the Watched labels and All. On the list or a
story, holding Right (the middle button) reloads the feed. On a story, Up/Down
scroll, holding Up or Down starts the signage, Select shows the QR code (and
Select again comes back), and Left goes back. In the settings, Right or
Select opens a page of choices and Left goes back. Holding Select for a
second saves a screenshot from any screen.

How the screens connect:

```mermaid
stateDiagram-v2
    state "Settings" as Settings
    state "Settings: a page of choices" as Choices
    state "Story list" as List
    state "Story" as Story
    state "Story in AUTO (signage)" as Auto
    state "QR code" as QR

    [*] --> Auto: launch (Start screen = Signage)
    [*] --> List: launch (Start screen = List)

    List --> Settings: Left
    Settings --> List: Left
    Settings --> Choices: Right / Select
    Choices --> Settings: Left, or a choice made

    List --> List: Select (Watched / All)
    List --> Story: Right
    Story --> List: Left
    Auto --> List: Left

    Story --> Auto: hold Up / Down
    Auto --> Story: Up / Down
    Auto --> Auto: next story (time)

    Story --> QR: Select
    Auto --> QR: Select (AUTO pauses)
    QR --> Story: Select (opened from Story)
    QR --> Auto: Select (opened from AUTO)
    QR --> List: Left
```

## How it works

| File | Role |
| --- | --- |
| `changelog/__init__.py` | App state, input, refresh scheduling, settings and the view model |
| `changelog/net.py` | One refresh as a per-frame state machine: Wi-Fi, NTP, time zone, feed pages in 512-byte chunks |
| `changelog/feed.py` | Streaming RSS parser: items, labels, model detection, HTML to plain text |
| `changelog/news.py` | Top stories, tabs, yesterday's digest and age labels |
| `changelog/tz.py` | The UTC offset from an IP time-zone answer |
| `changelog/clock.py` | Calendar maths on Unix time; when the clock can be trusted |
| `changelog/ui.py` | Drawing (320x240, GitHub dark theme) |
| `tools/build_icon.py` | Draws `changelog/icon.png` |
| `tools/screenshot_to_png.py` | Converts a screenshot from the badge to PNG |

Things learned on the hardware:

- `str.title()` does not exist in the badge's MicroPython, so the parser
  avoids it; the desktop tests cannot catch this kind of gap.
- The feed lives at `blog.github.com`; `github.blog` answers with a redirect,
  so the app asks the final host directly.
- NTP sometimes fails on the badge. The app then sets its clock from the
  feed's `Date` header, so "today" and "yesterday" still work.

## Development

```bash
python3 -m unittest discover -s tests -v   # feed parsing, ordering, digest, calendar maths
python3 tools/build_icon.py                # redraw the menu icon
```

The tests use a captured feed page in `tests/fixtures/`. They use only the
standard library.

## License

[MIT](LICENSE). Feed content belongs to GitHub.
