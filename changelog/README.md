# Changelog

Read the latest GitHub Changelog posts, or run them as a self-scrolling news sign, with Copilot model news and retirements up front.

## Requirements

- Wi-Fi details in `secrets.py` (set them in the Settings app or over USB).
- Internet access to `blog.github.com` (the changelog feed), an NTP server
  (the clock) and `ipwho.is` or `ipapi.co` (the time zone, from the badge's
  public IP address; turn it off by choosing a time zone in Settings).
- The October 2026 badge firmware or later.

## Using it

There are three screens: the **story list**, a **story** and the **settings**,
plus a story's **QR code**.
The bottom row of every screen shows what Left, Right and Select do, each
above its button; the header shows the refresh status, or else the date and
time. On a story, "Loading..." in the middle of the bottom row means a refresh
is running; scrolling pauses while a request waits for its answer.
Only Up, Down, Left, Right and Select are used; the Back and Menu touch pads
are not.

A story shows its headline and the whole post across the full width. Read it
by hand, or hold Up or Down to run it as **signage** (AUTO, shown by a play
icon): the text scrolls by itself until its last line reaches the top, then
the next story follows. A story stays at least the story time (Settings, 12 s
at first); the line on top of the button row shows the time left. When a
refresh brings new stories, AUTO finishes the current story and then goes on
from the newest of them.

Select on a story opens its **QR code** to read the full post on your phone.
AUTO pauses meanwhile; Select again goes back to the story and resumes it.

| Button | Story list | Story | QR code | Settings |
| --- | --- | --- | --- | --- |
| Up / Down (tap) | Move (hold to keep moving) | Scroll the text; while AUTO, stop where it is | - | Move |
| Up / Down (hold 0.8 s) | - | Start AUTO (signage) | - | - |
| Left | Settings | Back to the story list | Back to the story list | Back (closes the settings) |
| Right (tap) | Open the story | - | - | Open, choose or toggle |
| Right (hold 0.8 s) | Reload the feed | Reload the feed (AUTO keeps running) | - | - |
| Select (tap) | Switch Watched / All | QR code (pauses AUTO) | Back to the story (resumes AUTO) | Same as Right |
| Select (hold 1 s) | Screenshot | Screenshot | Screenshot | Screenshot |
| Home | Return to the badge menu | | | |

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

Holding Select for a second saves a screenshot on any screen.

The app starts on a story in AUTO mode, or on the story list (Settings > Start
screen).

A screenshot goes to `/changelog_screen.raw`; its path shows for 5 seconds.

Settings: **Refresh now** fetches the feed. Each of the others opens a page
of choices: **Stories** (the Watched labels, or All), **Watched labels** (tick
the ones to follow), **Fetch** (today and yesterday, or the last 3, 7 or 14
days; 7 at first), **Start screen** (signage or the story list),
**Story time** (the shortest time per story in AUTO: 8, 12, 20 or 30 s) and
**Time zone** (Auto, found from the badge's public IP address every 6 hours,
or a fixed UTC offset).

- **Top stories.** Copilot model news (launches, changes and deprecations) and
  retirements from today and yesterday are lifted to the top, marked with a
  coloured bar.
- **Labels.** Every story shows its type (NEW, IMPROVED, RETIRED) and, for
  Copilot model news, MODEL. **Watched** shows stories with the labels ticked
  in Settings (Copilot and Actions at first); **All** shows everything.
- **Yesterday.** Beside the tabs: yesterday's new, retired, model and improved posts
  in your time zone (Settings, UTC+9 at first).
- **Tables** in a post, such as the models in a deprecation notice, become
  one card per row.
- **Offline.** The last stories are kept in `/state/changelog_cache.json`.

The app fetches the feed at launch and every 30 minutes while it stays open
(10 stories and about 40 KB a page, read between frames). It reads older
pages until the Fetch days are covered: 7 days was 4 pages (40 stories, about
25 s) in December 2026. At most 12 pages and 120 stories are read. Each
refresh replaces the stories on the badge, so stories older than the Fetch
days are deleted; only when none is inside them, the newest page (10 stories)
stays. Text is shown in English; characters the badge fonts cannot draw are
replaced.
