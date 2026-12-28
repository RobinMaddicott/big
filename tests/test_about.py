"""Tests for about.py. No internet needed. Run: python tests/test_about.py (ends with ALL OK)"""
import sys
import unittest
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import about  # noqa: E402
from update import ORDER, Problem  # noqa: E402

NOW = datetime(2026, 12, 28, 5, 17, tzinfo=timezone.utc)
TEXT = "Somebody is a person who makes long videos about building things."


class Wiki:
    """A pretend Wikipedia. match: {account ID: [titles]}. pages: {title: extra facts}. status: answers this instead."""

    def __init__(self, match=None, pages=None, meta=None, status=200, pause=0):
        self.match, self.pages, self.status, self.pause, self.calls = match or {}, pages or {}, status, pause, []
        self.meta = {"Artist": {"value": '<a href="x">Ann &amp; Bo</a>'}, "LicenseShortName": {"value": "CC BY 4.0"}, "LicenseUrl": {"value": "https://creativecommons.org/licenses/by/4.0"}} if meta is None else meta

    def __call__(self, url):
        self.calls.append(url)
        ask = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).items()}
        if self.status != 200:
            return self.status, None, self.pause
        if "wikidata" in url:
            rows = [{"id": {"value": i}, "title": {"value": t}} for i, ts in self.match.items() if f'"{i}"' in ask["query"] for t in ts]
            return 200, {"results": {"bindings": rows}}, 0
        titles = ask["titles"].split("|")
        if ask["prop"] == "imageinfo":
            return 200, {"query": {"pages": [{"title": t, "imageinfo": [{"descriptionurl": "https://commons.wikimedia.org/wiki/" + t.replace(" ", "_"), "extmetadata": self.meta}]} for t in titles]}}, 0
        return 200, {"query": {"pages": [{"title": t, "extract": TEXT, "fullurl": "https://en.wikipedia.org/wiki/" + t, **self.pages[t]} if t in self.pages else {"title": t, "missing": True} for t in titles]}}, 0


def run(wiki, old=None, people=("one", "two"), by_hand=None):
    data = {p: {"list": [{"id": i} for i in people] if p == "twitch" else []} for p in ORDER}
    accounts = {p: [{"id": i, "wiki": t} for i, t in (by_hand or {}).items()] if p == "twitch" else [] for p in ORDER}
    return about.collect(old or {}, data, accounts, NOW, wiki, lambda s: None)


PICTURE = {"pageimage": "One_face.jpg", "thumbnail": {"source": "https://upload.wikimedia.org/a/One.jpg?utm_source=x"}}


class Tests(unittest.TestCase):
    def test_page_with_picture(self):
        new = run(Wiki({"one": ["One"]}, {"One": PICTURE}))
        self.assertEqual(new["accounts"]["twitch"], {"one": "One", "two": None})
        page = new["pages"]["One"]
        self.assertEqual((page["text"], page["img"], page["by"], page["license"]), (TEXT, "https://upload.wikimedia.org/a/One.jpg", "Ann & Bo", "CC BY 4.0"))
        self.assertEqual(page["file"], "https://commons.wikimedia.org/wiki/File:One_face.jpg")

    def test_picture_without_a_known_license_is_not_used(self):
        page = run(Wiki({"one": ["One"]}, {"One": PICTURE}, meta={}))["pages"]["One"]
        self.assertEqual(sorted(page), ["link", "text", "title"])

    def test_we_never_guess(self):
        pages = {"One": {}, "Other": {}, "Two": {"pageprops": {"disambiguation": ""}}}
        self.assertEqual(run(Wiki({"one": ["One", "Other"], "two": ["Two"]}, pages))["accounts"]["twitch"], {"one": None, "two": None})
        new = run(Wiki({"one": ["One", "Other"]}, pages), by_hand={"one": "Other"})
        self.assertEqual(new["accounts"]["twitch"]["one"], "Other")

    def test_trouble_keeps_the_old_ones(self):
        for status in (0, 429, 500):
            with self.assertRaises(Problem):
                run(Wiki(status=status))
        old = run(Wiki({"one": ["One"], "two": ["Two"]}, {"One": {}, "Two": {}}))
        with self.assertRaises(Problem):
            run(Wiki({}, {}), old)

    def test_waits_as_long_as_wikipedia_asks(self):
        waits = []
        with self.assertRaises(Problem):
            about.ask("https://en.wikipedia.org/", Wiki(status=429, pause=42), waits.append)
        self.assertEqual(waits, [42] * 4)

    def test_due(self):
        old = run(Wiki())
        data = {"twitch": {"list": [{"id": "one"}]}}
        self.assertFalse(about.due(old, data, NOW + timedelta(days=3)))
        self.assertTrue(about.due(old, data, NOW + timedelta(days=7)))
        self.assertTrue(about.due(old, {"twitch": {"list": [{"id": "new"}]}}, NOW))
        self.assertTrue(about.due({}, data, NOW))

    def test_shorten(self):
        for text, good in (
            ("Miley Cyrus ( MY-lee; born Destiny, 1992) is a singer.", "Miley Cyrus (born Destiny, 1992) is a singer."),
            ("Salman Khan (pronounced [xaːn] ; born 1965) is an actor.", "Salman Khan (born 1965) is an actor."),
            ("Akon ( AY-kawn), is a singer.", "Akon, is a singer."),
            ("Mariah ( ; born 1969) sings. She writes too.\nMore text.", "Mariah (born 1969) sings. She writes too."),
            ("The band (1994–1998) is a\nCanadian band.\nMore.", "The band (1994–1998) is a Canadian band."),
        ):
            self.assertEqual(about.shorten(text), good)
        long = about.shorten("James J. Jones Jr. is a man. " + "He makes videos every day. " * 40)
        self.assertTrue(long.endswith("day.") and len(long) <= about.LONGEST)
        self.assertTrue(about.shorten("word " * 300).endswith("word..."))


if __name__ == "__main__":
    ok = unittest.main(exit=False, buffer=True).result.wasSuccessful()
    print("ALL OK" if ok else "NOT OK")
    sys.exit(0 if ok else 1)
