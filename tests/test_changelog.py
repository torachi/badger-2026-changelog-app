"""Changelog app: feed parsing, story ordering, the digest and calendar maths.

tests/fixtures/feed_2026-12-20.xml is page 1 of https://github.blog/changelog/feed/
as served on 2026-12-20 (10 items, 18-17 December 2026).
"""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "changelog"
FIXTURE = Path(__file__).resolve().parent / "fixtures/feed_2026-12-20.xml"
sys.path.insert(0, str(APP))

import clock  # noqa: E402
import feed  # noqa: E402
import net  # noqa: E402
import news  # noqa: E402
import tz  # noqa: E402

JST = 9 * 3600


def parse_fixture(chunk=512):
    data = FIXTURE.read_bytes()
    parser = feed.Parser()
    for i in range(0, len(data), chunk):
        parser.feed(data[i:i + chunk])
    return parser.items


ITEMS = parse_fixture()
# 2026-12-19 10:00 JST, the morning after the fixture's newest story
NOW = clock.from_civil(2026, 12, 19, 1, 0)


def item(title="Something", at=NOW, kind="improved", labels=("Copilot",), model=False):
    return {"t": title, "u": "https://example.com/" + title, "at": at, "k": kind,
            "c": list(labels), "m": model, "s": "", "b": ""}


class FeedTests(unittest.TestCase):
    def test_all_items_parsed_in_order(self):
        self.assertEqual(len(ITEMS), 10)
        self.assertEqual(ITEMS[0]["t"], "GitHub Copilot models deprecated on December 18, 2026")
        self.assertEqual(ITEMS[-1]["t"], "Customize GitHub Copilot in the cloud with dotfiles")

    def test_chunk_size_does_not_matter(self):
        for size in (1, 7, 100, 4096, 1 << 20):
            self.assertEqual(parse_fixture(size), ITEMS, size)

    def test_kind_labels_and_link(self):
        first = ITEMS[0]
        self.assertEqual(first["k"], "retired")
        self.assertEqual(first["c"], ["Copilot"])
        self.assertTrue(first["u"].startswith("https://blog.github.com/changelog/2026-12-18-"))
        self.assertEqual(ITEMS[1]["k"], "new")
        self.assertEqual(ITEMS[1]["c"], ["Actions", "Ecosystem and Accessibility", "Application Security"])
        self.assertEqual(ITEMS[3]["k"], "improved")

    def test_date(self):
        self.assertEqual(clock.civil(ITEMS[0]["at"]), (2026, 12, 18, 19, 18, 4))
        self.assertEqual(feed.parse_date("Fri, 18 Dec 2026 19:18:01 +0000"), ITEMS[0]["at"])
        self.assertEqual(feed.parse_date("18 Dec 2026 21:18:01 +0200"), ITEMS[0]["at"])
        self.assertEqual(feed.parse_date("Fri, 18 Dec 2026 14:18:01 -0500"), ITEMS[0]["at"])
        self.assertEqual(feed.parse_date("garbage"), 0)
        self.assertEqual(feed.parse_date(""), 0)

    def test_model_news(self):
        models = [i["t"] for i in ITEMS if i["m"]]
        self.assertEqual(models, ["GitHub Copilot models deprecated on December 18, 2026",
                                  "Gemini Helium in GitHub Copilot"])

    def test_model_rules(self):
        def m(title, labels=("Copilot",), body=""):
            return feed.is_model({"t": title, "c": list(labels), "b": body})
        self.assertTrue(m("Claude Opus 5.5 is now available"))
        self.assertTrue(m("GPT-6 mini in public preview"))
        self.assertTrue(m("o3 is retired"))
        self.assertFalse(m("Claude Opus 5.5 is now available", labels=("Actions",)))
        self.assertFalse(m("Corrected VS Code agent counts in Copilot usage metrics"))
        self.assertFalse(m("Go3 support"))
        self.assertFalse(m("Separate policy for Copilot in GitHub Mobile"))

    def test_deprecation_table_becomes_cards(self):
        body = ITEMS[0]["b"]
        self.assertIn("\n\x01Kimi K3\n\x02Deprecation date: 2026-12-18\n"
                      "\x02Suggested alternative: Kimi K3.1 Pro\n\x01MAI-Code-1.1-Flash\n", body)
        self.assertNotIn("|", body)
        self.assertNotIn("<", body)
        self.assertNotIn("Share your feedback", body)

    def test_model_table_marks_model_news(self):
        def item_xml(title, labels, table_head):
            cats = "".join('<category domain="changelog-label"><![CDATA[%s]]></category>' % c for c in labels)
            return ("<title>%s</title><link>https://x/%s</link>%s<content:encoded><![CDATA["
                    "<table><tr><th>%s</th><th>Date</th></tr><tr><td>A</td><td>B</td></tr></table>"
                    "]]></content:encoded>" % (title, len(title), cats, table_head))
        self.assertTrue(feed.parse_item(item_xml("Upcoming deprecations", ["Copilot"], "Model"))["m"])
        self.assertFalse(feed.parse_item(item_xml("Upcoming deprecations", ["Actions"], "Model"))["m"])
        self.assertFalse(feed.parse_item(item_xml("Runner images", ["Copilot"], "Image"))["m"])

    def test_lists_and_summary(self):
        helium = ITEMS[2]
        self.assertIn("\n- Visual Studio Code\n", helium["b"])
        self.assertTrue(helium["s"].startswith("Google's Gemini Helium is now generally available"))
        self.assertTrue(helium["s"].endswith("..."))       # the feed's own ellipsis, folded
        self.assertNotIn("appeared first on", helium["s"])

    def test_text_is_ascii(self):
        for i in ITEMS:
            for key in ("t", "s", "b"):
                self.assertTrue(all(ord(ch) < 128 for ch in i[key]), (i["t"], key))
            self.assertLessEqual(len(i["b"]), feed.MAX_BODY + 3)

    def test_clean_and_entities(self):
        self.assertEqual(feed.clean("A &amp; B&#8217;s &lt;tag&gt; — ok…"), "A & B's <tag> - ok...")
        self.assertEqual(feed.clean("x &#x2019; y &bogus; z & w"), "x ' y &bogus; z & w")
        self.assertEqual(feed.clean("  many \n spaces ✨ "), "many spaces")

    def test_html_text(self):
        html = "<p>One <b>bold</b></p><ul><li>a</li><li>b</li></ul><table><tr><th>H1</th><th>H2</th></tr>" \
               "<tr><td>1</td><td>2</td></tr><tr><td>3</td><td></td></tr></table><script>x()</script><p>End</p>"
        tables = []
        self.assertEqual(feed.html_text(html, 500, tables),
                         "One bold\n- a\n- b\n\x011\n\x02H2: 2\n\x013\nEnd")
        self.assertEqual(tables, [["H1", "H2"]])
        # without a header row the cells are listed as they are
        self.assertEqual(feed.html_text("<table><tr><td>x</td><td>y</td></tr></table>", 500), "\x01x\n\x02y")
        self.assertEqual(feed.html_text("<p>" + "word " * 100 + "</p>", 20), "word word word word...")

    def test_bad_items_are_skipped(self):
        parser = feed.Parser()
        parser.feed(b"<item><title>No link</title></item><item><link>https://x/</link></item>"
                    b"<item><title>Ok</title><link>https://x/ok</link><pubDate>bad</pubDate></item>")
        self.assertEqual([i["t"] for i in parser.items], ["Ok"])
        self.assertEqual(parser.items[0]["at"], 0)
        self.assertEqual(parser.items[0]["k"], "other")

    def test_huge_item_is_dropped(self):
        parser = feed.Parser()
        parser.feed(b"<item>" + b"x" * (feed.MAX_ITEM_BYTES + 10))
        parser.feed(b"</item><item><title>Next</title><link>https://x/n</link></item>")
        self.assertEqual([i["t"] for i in parser.items], ["Next"])


class NewsTests(unittest.TestCase):
    def test_arrange_lifts_recent_models_then_retirements(self):
        ordered, top = news.arrange(ITEMS, NOW, JST)
        self.assertEqual(top, 2)
        # both are model news, so the newer one leads
        self.assertEqual(ordered[0]["t"], "GitHub Copilot models deprecated on December 18, 2026")
        self.assertEqual(ordered[1]["t"], "Gemini Helium in GitHub Copilot")
        self.assertEqual(ordered[2]["t"], "GitHub Apps now trust Actions workflows as credentials")
        self.assertEqual(len(ordered), len(ITEMS))

    def test_model_outranks_retired(self):
        retired = item("old retired", NOW - 3600, "retired")
        model = item("model", NOW - 7200, "new", model=True)
        ordered, top = news.arrange([retired, model], NOW, JST)
        self.assertEqual([i["t"] for i in ordered], ["model", "old retired"])
        self.assertEqual(top, 2)

    def test_old_news_is_not_lifted(self):
        stale = item("stale model", NOW - 3 * 86400, "new", model=True)
        fresh = item("fresh", NOW - 60)
        ordered, top = news.arrange([stale, fresh], NOW, JST)
        self.assertEqual(top, 0)
        self.assertEqual([i["t"] for i in ordered], ["fresh", "stale model"])

    def test_unknown_clock_keeps_time_order(self):
        ordered, top = news.arrange(ITEMS, None, JST)
        self.assertEqual(top, 0)
        self.assertEqual(ordered, sorted(ITEMS, key=lambda i: -i["at"]))

    def test_top_is_capped(self):
        many = [item("m%d" % n, NOW - n * 60, "new", model=True) for n in range(10)]
        _, top = news.arrange(many, NOW, JST)
        self.assertEqual(top, news.TOP_MAX)

    def test_visible(self):
        watched = {"Actions"}
        self.assertEqual([i["t"] for i in news.visible(ITEMS, watched, "watched")],
                         ["GitHub Apps now trust Actions workflows as credentials"])
        self.assertEqual(len(news.visible(ITEMS, watched, "all")), 10)
        self.assertEqual(news.visible(ITEMS, set(), "watched"), [])

    def test_digest_counts_local_yesterday(self):
        # 2026-12-19 JST: yesterday is 18 December JST = 17 Dec 15:00 to 18 Dec 15:00 UTC
        d = news.digest(ITEMS, NOW, JST)
        self.assertEqual(d, {"new": 1, "improved": 6, "retired": 0, "model": 0})
        # in UTC the 18th holds the retirement and both model stories
        d = news.digest(ITEMS, clock.from_civil(2026, 12, 19, 12, 0), 0)
        self.assertEqual(d, {"new": 2, "improved": 4, "retired": 1, "model": 2})
        self.assertIsNone(news.digest(ITEMS, None, JST))

    def test_ago(self):
        self.assertEqual(news.ago(NOW - 30, NOW, JST), "1m")
        self.assertEqual(news.ago(NOW - 25 * 60, NOW, JST), "25m")
        self.assertEqual(news.ago(NOW - 5 * 3600, NOW, JST), "5h")
        self.assertEqual(news.ago(NOW - 20 * 3600, NOW, JST), "Yesterday")
        self.assertEqual(news.ago(NOW - 3 * 86400, NOW, JST), "Dec 16")
        self.assertEqual(news.ago(NOW - 3 * 86400, None, JST), "Dec 16")
        self.assertEqual(news.ago(0, NOW, JST), "")
        # a story stamped after the badge's "now" (its clock is behind)
        self.assertEqual(news.ago(NOW + 30, NOW, JST), "now")
        self.assertEqual(news.ago(NOW + 2 * 3600, NOW, JST), "now")

    def test_stamp_and_offset(self):
        self.assertEqual(news.stamp(ITEMS[0]["at"], JST), "Sat Dec 19, 04:18")
        self.assertEqual(news.stamp(ITEMS[0]["at"], 0), "Fri Dec 18, 19:18")
        self.assertEqual(news.fmt_offset(540), "UTC+9")
        self.assertEqual(news.fmt_offset(-570), "UTC-9:30")
        self.assertEqual(news.fmt_offset(0), "UTC+0")

    def test_labels_most_frequent_first(self):
        self.assertEqual(news.labels(ITEMS)[:2], ["Copilot", "Application Security"])


class TimeZoneTests(unittest.TestCase):
    def test_ipwhois(self):
        # trimmed from a real answer
        answer = {"ip": "203.0.113.7", "timezone": {"id": "Asia/Tokyo", "abbr": "JST", "is_dst": False,
                                                    "offset": 32400, "utc": "+09:00"}}
        self.assertEqual(tz.parse("ipwhois", answer), 540)
        self.assertEqual(tz.parse("ipwhois", {"timezone": {"offset": -16200}}), -270)   # UTC-4:30
        self.assertEqual(tz.parse("ipwhois", {"timezone": {"offset": 20700}}), 345)     # Nepal, UTC+5:45

    def test_ipapi(self):
        self.assertEqual(tz.parse("ipapi", {"timezone": "Asia/Tokyo", "utc_offset": "+0900"}), 540)
        self.assertEqual(tz.parse("ipapi", {"utc_offset": "-0330"}), -210)
        self.assertEqual(tz.parse("ipapi", {"utc_offset": "+0000"}), 0)

    def test_bad_answers(self):
        for kind, answer in (("ipwhois", {}), ("ipwhois", {"timezone": "Asia/Tokyo"}),
                             ("ipwhois", {"timezone": {"offset": "x"}}),
                             ("ipwhois", {"timezone": {"offset": 99 * 3600}}),
                             ("ipwhois", {"timezone": {"offset": 600}}),            # not a quarter hour
                             ("ipapi", {"utc_offset": "0900"}), ("ipapi", {"utc_offset": "+09:00"}),
                             ("ipapi", {"error": True, "reason": "RateLimited"}),
                             ("ipapi", None), ("ipwhois", [1, 2])):
            self.assertIsNone(tz.parse(kind, answer), (kind, answer))


class ClockTests(unittest.TestCase):
    def test_from_civil_round_trips(self):
        for epoch in (0, 951782400, 1795268396, 4102444800, clock.from_civil(2026, 12, 31, 23, 59, 59)):
            y, m, d, hh, mm, _ = clock.civil(epoch)
            self.assertEqual(clock.from_civil(y, m, d, hh, mm, epoch % 60), epoch)
        self.assertEqual(clock.from_civil(2026, 12, 19), 1797638400)


class NetTests(unittest.TestCase):
    def test_page_urls(self):
        self.assertEqual(net.page_url(1), "https://blog.github.com/changelog/feed/")
        self.assertEqual(net.page_url(2), "https://blog.github.com/changelog/feed/?paged=2")

    def test_date_header_sets_an_unknown_clock(self):
        clock._synced = False
        clock._anchor_epoch = None
        try:
            self.assertFalse(net.anchor_clock(None, 0))
            self.assertFalse(net.anchor_clock({"Date": "garbage"}, 0))
            self.assertTrue(net.anchor_clock({"Date": "Sun, 20 Dec 2026 15:12:16 GMT"}, 5000))
            self.assertEqual(clock.now(65000), clock.from_civil(2026, 12, 20, 15, 13, 16))
            # once the clock is known, later headers are ignored
            self.assertFalse(net.anchor_clock({"Date": "Mon, 21 Dec 2026 15:12:16 GMT"}, 0))
        finally:
            clock._anchor_epoch = None

    def test_short_error(self):
        self.assertEqual(net.short_error(OSError("HTTP 503")), "Server error 503")
        self.assertEqual(net.short_error(ValueError("response larger than 5 bytes")), "Too large")
        self.assertEqual(net.short_error(OSError(110)), "Timed out")
        self.assertEqual(net.short_error(OSError("ECONNRESET")), "Network error")


if __name__ == "__main__":
    unittest.main()
