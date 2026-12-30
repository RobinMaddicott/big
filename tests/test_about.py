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
    """A pretend Wikipedia. match: {account ID: [titles]}. pages: {title: extra facts}. status: answers this instead.
    also: {title: (item, {platform: [account IDs]})}. shows: rows as Wikidata gives them, or a status when that question fails."""

    def __init__(self, match=None, pages=None, meta=None, status=200, pause=0, also=None, shows=None, facts=None):
        self.match, self.pages, self.status, self.pause, self.calls = match or {}, pages or {}, status, pause, []
        self.also, self.shows, self.facts = also or {}, shows or [], facts or {}
        self.meta = {"Artist": {"value": '<a href="x">Ann &amp; Bo</a>'}, "LicenseShortName": {"value": "CC BY 4.0"}, "LicenseUrl": {"value": "https://creativecommons.org/licenses/by/4.0"}} if meta is None else meta

    def __call__(self, url):
        self.calls.append(url)
        ask = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).items()}
        if self.status != 200:
            return self.status, None, self.pause
        if "wikidata" in url and "?platform" in ask["query"]:
            rows = []
            for title, (item, accounts) in self.also.items():
                if f'"{title}"@en' in ask["query"]:
                    here = {"name": {"value": title}, "item": {"value": "http://www.wikidata.org/entity/" + item}}
                    rows += [{**here, "platform": {"value": p}, "account": {"value": i}} for p, ids in accounts.items() for i in ids] or [here]
            return 200, {"results": {"bindings": rows}}, 0
        if "wikidata" in url and "?role" in ask["query"]:
            if isinstance(self.shows, int):
                return self.shows, None, 0
            return 200, {"results": {"bindings": [{k: {"value": v} for k, v in row.items()} for row in self.shows if "wd:" + row["item"] + " " in ask["query"] + " "]}}, 0
        if "wikidata" in url and "?fact" in ask["query"]:
            if isinstance(self.facts, int):
                return self.facts, None, 0
            return 200, {"results": {"bindings": [{"item": {"value": "http://www.wikidata.org/entity/" + i}, "fact": {"value": "http://www.wikidata.org/entity/" + f}} for i, fs in self.facts.items() for f in fs]}}, 0
        if "wikidata" in url:
            rows = [{"id": {"value": i}, "title": {"value": t}} for i, ts in self.match.items() if f'"{i}"' in ask["query"] for t in ts]
            return 200, {"results": {"bindings": rows}}, 0
        titles = ask["titles"].split("|")
        if ask["prop"] == "imageinfo":
            return 200, {"query": {"pages": [{"title": t, "imageinfo": [{"descriptionurl": "https://commons.wikimedia.org/wiki/" + t.replace(" ", "_"), "extmetadata": self.meta}]} for t in titles]}}, 0
        return 200, {"query": {"pages": [{"title": t, "extract": TEXT, "fullurl": "https://en.wikipedia.org/wiki/" + t, **self.pages[t]} if t in self.pages else {"title": t, "missing": True} for t in titles]}}, 0


def run(wiki, old=None, people=("one", "two"), by_hand=None, shows=None, rules=None):
    data = {p: {"list": [{"id": i} for i in people] if p == "twitch" else []} for p in ORDER}
    accounts = {p: [{"id": i, "wiki": t} for i, t in (by_hand or {}).items()] if p == "twitch" else [] for p in ORDER}
    accounts["twitch"] += [{"id": i, "shows": s} for i, s in (shows or {}).items()]
    return about.collect(old or {}, data, accounts, NOW, wiki, lambda s: None, rules)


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

    def test_other_accounts(self):
        also = {"One": ("Q1", {"instagram": ["one.pics", "one.more"], "x": ["a", "b", "c"]}), "Two": ("Q2", {})}
        new = run(Wiki({"one": ["One"], "two": ["Two"]}, {"One": {}, "Two": {}}, also=also))
        self.assertEqual((new["pages"]["One"]["item"], new["pages"]["One"]["also"]), ("Q1", {"instagram": ["one.more", "one.pics"]}))  # three on X: which one?
        self.assertEqual(sorted(new["pages"]["Two"]), ["item", "link", "text", "title"])

    def test_shows(self):
        def show(code, name, role="P371", **where):
            return {"item": "Q1", "show": code, "role": "http://www.wikidata.org/prop/direct/" + role, "name": name, **where}
        rows = [
            show("Q10", "Big Games", made="Q4740856", page="https://en.wikipedia.org/wiki/Big_Games"),
            show("Q11", "My Story", "P921", sent="Q907311", netflix="812"),
            show("Q12", "Cinema Film", "P921", sent="Q907311"), show("Q12", "Cinema Film", "P921", sent="Q999"),  # also from a film studio
            show("Q13", "On TV", made="Q888"),
            show("Q14", "Apple Show", made="Q62446736", netflix="not a number", page="https://evil.example/x"),
        ] + [show("Q2%d" % n, "Extra %d" % n, "P921", made="Q907311") for n in range(4)]
        wiki = Wiki({"one": ["One"]}, {"One": {}}, also={"One": ("Q1", {})}, shows=rows)
        page = run(wiki, shows={"one": [{"title": "By Hand", "on": "Netflix", "link": "https://www.netflix.com/title/1"}, {"title": "Wrong", "on": "Somewhere"}]})["pages"]["One"]
        self.assertEqual(page["shows"], [
            {"title": "By Hand", "on": "Netflix", "link": "https://www.netflix.com/title/1"},
            {"title": "Apple Show", "on": "Apple TV"},
            {"title": "Big Games", "on": "Prime Video", "link": "https://en.wikipedia.org/wiki/Big_Games"},
            {"title": "Extra 0", "on": "Netflix"}, {"title": "Extra 1", "on": "Netflix"}])
        self.assertEqual(page["moreShows"], 3)  # Extra 2, Extra 3 and My Story

    def test_shows_by_hand_without_a_page(self):
        new = run(Wiki(), shows={"two": [{"title": "By Hand", "on": "Netflix"}], "gone": [{"title": "X", "on": "Netflix"}]})
        self.assertEqual(new["shows"], {"twitch": {"two": [{"title": "By Hand", "on": "Netflix"}]}})

    def test_shows_trouble_keeps_the_old_shows(self):
        rows = [{"item": "Q1", "show": "Q10", "role": "P371", "name": "Big Games", "made": "Q4740856"}]
        old = run(Wiki({"one": ["One"]}, {"One": {}}, also={"One": ("Q1", {})}, shows=rows))
        new = run(Wiki({"one": ["One"]}, {"One": {}}, also={"One": ("Q1", {})}, shows=500), old)
        self.assertEqual(new["pages"]["One"]["shows"], [{"title": "Big Games", "on": "Prime Video"}])

    def test_tags(self):
        rules = {"music": {"Rock": ["Q1", "Q2"], "Pop": ["Q3", "Q4"], "A": ["Q5"], "B": ["Q5"], "C": ["Q5"]}, "other": {"Football": ["Q7"], "Films": ["Q8"]}, "pages": {"Two": ["Kids"]}}
        self.assertEqual(about.choose_tags({"Q3", "Q4", "Q1", "Q8"}, rules), ["Pop", "Rock"])  # most hits first, and no films for a singer
        self.assertEqual(about.choose_tags({"Q8", "Q7", "Q99"}, rules), ["Football", "Films"])
        self.assertEqual(about.choose_tags({"Q1", "Q3", "Q5"}, rules), ["Rock", "Pop", "A", "B"])
        self.assertEqual(about.choose_tags(set(), rules), [])
        also, match, pages = {"One": ("Q100", {}), "Two": ("Q200", {})}, {"one": ["One"], "two": ["Two"]}, {"One": {}, "Two": {}}
        new = run(Wiki(match, pages, also=also, facts={"Q100": ["Q7"], "Q200": ["Q8"]}), rules=rules)
        self.assertEqual((new["pages"]["One"]["tags"], new["pages"]["Two"]["tags"]), (["Football"], ["Kids"]))
        again = run(Wiki(match, pages, also=also, facts=500), new, rules=rules)  # Wikidata does not answer: the old tags stay
        self.assertEqual((again["pages"]["One"]["tags"], again["pages"]["Two"]["tags"]), (["Football"], ["Kids"]))
        self.assertNotIn("tags", run(Wiki(match, pages, also=also))["pages"]["One"])

    def test_due(self):
        old = run(Wiki())
        data = {"twitch": {"list": [{"id": "one"}]}}
        self.assertFalse(about.due(old, data, NOW + timedelta(days=3)))
        self.assertTrue(about.due(old, data, NOW + timedelta(days=7)))
        self.assertTrue(about.due(old, {"twitch": {"list": [{"id": "new"}]}}, NOW))
        self.assertTrue(about.due({}, data, NOW))
        self.assertTrue(about.due({k: v for k, v in old.items() if k != "shows"}, data, NOW + timedelta(days=3)))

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
