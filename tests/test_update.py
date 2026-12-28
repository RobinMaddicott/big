"""Tests for update.py. No internet and no keys needed. Run: python tests/test_update.py (ends with ALL OK)"""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import update as big  # noqa: E402

NOW = datetime(2026, 12, 27, 5, 17, tzinfo=timezone.utc)
PEOPLE = json.loads((ROOT / "accounts.json").read_text(encoding="utf-8"))
YOUTUBE_CALLS = -(-len(PEOPLE["youtube"]) // 50)
KEYS = {"youtube": "yt-key", "sociavault": "sv-key"}


def put(path, value):
    for part in reversed(path.split(".")):
        value = {part: value}
    return value


def join(a, b):
    for k, v in b.items():
        a[k] = join(a[k], v) if isinstance(a.get(k), dict) and isinstance(v, dict) else v
    return a


class Service:
    """A pretend internet. broken: {part of the address: status or a function that changes the reply}."""

    def __init__(self, broken=None):
        self.broken, self.calls = broken or {}, []

    def __call__(self, url, headers=None):
        self.calls.append(url)
        for part, what in self.broken.items():
            if part in url and isinstance(what, int):
                return what, None
        if "googleapis" in url:
            assert headers == {"X-Goog-Api-Key": "yt-key"}
            reply = {"items": [{"id": a["id"], "snippet": {"title": a["name"]}, "statistics": {"subscriberCount": str(1000 + i), "viewCount": str(900000 + i), "hiddenSubscriberCount": False}} for i, a in enumerate(PEOPLE["youtube"]) if a["id"] in url]}
            assert len(reply["items"]) <= 50
        else:
            assert headers == {"X-API-Key": "sv-key"}
            path, value = url.split("/scrape/")[1].split("?")
            platform = next(p for p, s in big.SOCIAVAULT.items() if s[0] == path)
            _, _, _, count, name, proof = big.SOCIAVAULT[platform]
            who = value.split("=", 1)[1]
            reply = join({"success": True}, put(count, 5000 + len(self.calls)))
            if name:
                join(reply, put(name, "Name of " + who))
            if proof:
                join(reply, put(proof, who.upper()))
        for part, what in self.broken.items():
            if part in url and callable(what):
                what(reply)
        return 200, reply


def run(data=None, service=None, now=NOW, everything=False, keys=KEYS, history=None):
    service = service or Service()
    return big.update(data or {}, PEOPLE, keys, now, everything, service, lambda s: None, history), service


class Tests(unittest.TestCase):
    def test_all_good(self):
        data, service = run()
        for p in big.ORDER:
            self.assertEqual(len(data[p]["list"]), 100, p)
            counts = [a["count"] for a in data[p]["list"]]
            self.assertEqual(counts, sorted(counts, reverse=True))
            self.assertFalse(data[p]["failed"])
            self.assertEqual(data[p]["updated"], NOW.isoformat())
        self.assertEqual(len(service.calls), YOUTUBE_CALLS + sum(len(PEOPLE[p]) for p in big.SOCIAVAULT))

    def test_weekly_lists_cost_nothing_on_other_days(self):
        data, _ = run()
        for days in range(1, 6):
            _, service = run(data, now=NOW + timedelta(days=days))
            self.assertEqual(len(service.calls), YOUTUBE_CALLS)
        _, service = run(data, now=NOW + timedelta(days=7) - timedelta(minutes=30))
        self.assertGreater(len(service.calls), 100)
        _, service = run(data, now=NOW + timedelta(days=1), everything=True)
        self.assertGreater(len(service.calls), 100)

    def keeps_old(self, part, what, platform):
        old, _ = run()
        new, service = run(old, Service({part: what}), NOW + timedelta(days=8))
        self.assertEqual(new[platform]["list"], old[platform]["list"])
        self.assertEqual(new[platform]["updated"], NOW.isoformat())
        self.assertTrue(new[platform]["failed"])
        others = [p for p in big.ORDER if p != platform]
        return new, others, service

    def test_failures_keep_the_last_good_list(self):
        for status in (0, 400, 429, 500):
            new, others, _ = self.keeps_old("tiktok/", status, "tiktok")
            self.assertTrue(all(new[p]["updated"] != NOW.isoformat() for p in others))
        for status in (0, 403, 500):
            self.keeps_old("googleapis", status, "youtube")
        self.keeps_old("handle=mrbeast", 500, "tiktok")

    def test_half_an_answer_from_youtube_is_a_failure(self):
        last = PEOPLE["youtube"][-1]["id"]  # only in the second question
        self.keeps_old(last, 500, "youtube")
        self.keeps_old(last, lambda r: r.update(items=[]), "youtube")

    def test_strange_answers(self):
        def set_count(value):
            return lambda r: r["data"].update(followers=value)
        for value in (None, "4.9M", 0, -5, 1.5, True, [], 10):  # 10 is far less than before
            self.keeps_old("twitch/", set_count(value), "twitch")
        self.keeps_old("twitch/", lambda r: r["data"].update(handle="somebody_else"), "twitch")
        self.keeps_old("spotify/", lambda r: r.clear(), "spotify")
        self.keeps_old("googleapis", lambda r: r.update(items=[]), "youtube")
        self.keeps_old("googleapis", lambda r: r.update(items=["odd"]), "youtube")

    def test_deleted_accounts(self):
        data, _ = run(service=Service({"handle=ninja": 404}))
        self.assertFalse(data["twitch"]["failed"])
        self.assertNotIn("ninja", [a["id"] for a in data["twitch"]["list"]])
        self.keeps_old("twitch/", 404, "twitch")

    def test_no_credits_stops_quickly(self):
        for status in (401, 402):
            _, service = run(service=Service({"sociavault": status}))
            self.assertEqual(len(service.calls), YOUTUBE_CALLS + len(big.SOCIAVAULT))

    def test_failed_weekly_list_waits_before_trying_again(self):
        new, _, _ = self.keeps_old("tiktok/", 500, "tiktok")
        later = NOW + timedelta(days=9)
        self.assertFalse(big.due("tiktok", new["tiktok"], later, False))
        self.assertTrue(big.due("tiktok", new["tiktok"], later + timedelta(days=2), False))

    def test_no_keys(self):
        old, _ = run()
        new, service = run(old, keys={"youtube": "", "sociavault": ""}, now=NOW + timedelta(days=8))
        self.assertEqual((new, service.calls), (old, []))

    def test_youtube_is_not_kept_longer_than_30_days(self):
        old, _ = run()
        new, _ = run(old, Service({"googleapis": 500}), NOW + timedelta(days=31))
        self.assertEqual((new["youtube"]["list"], new["youtube"]["updated"]), ([], None))
        self.assertTrue(new["spotify"]["list"])

    def test_history(self):
        history, data = {}, {}
        first = PEOPLE["youtube"][0]["id"]
        for day in range(15):
            data, _ = run(data, now=NOW + timedelta(days=day), history=history)
            run(data, now=NOW + timedelta(days=day, hours=3), history=history)  # an extra update is not remembered
        self.assertEqual(history["youtube"][first][-1], [(NOW + timedelta(days=14)).isoformat(timespec="minutes"), 1000, 900000])
        self.assertEqual(len(history["youtube"][first]), 9)
        self.assertEqual({len(r) for r in history["spotify"].values()}, {3})
        self.assertEqual({len(one) for r in history["spotify"].values() for one in r}, {2})
        self.assertEqual(set(history["youtube"]), {a["id"] for a in PEOPLE["youtube"]})  # also those just below the top 100
        self.assertFalse(any("views" in a for a in data["youtube"]["list"]))

    def test_history_when_updates_fail(self):
        history = {}
        data, _ = run(history=history)
        before = json.dumps(history["tiktok"])
        run(data, Service({"tiktok/": 500, "googleapis": 500}), NOW + timedelta(days=8), history=history)
        self.assertEqual(json.dumps(history["tiktok"]), before)
        run(data, Service({"googleapis": 500, "sociavault": 500}), NOW + timedelta(days=10), history=history)
        self.assertEqual(history["youtube"], {})  # YouTube's numbers do not stay
        self.assertTrue(history["tiktok"])

    def test_history_file(self):
        history = {}
        run(history=history)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "history.js"
            self.assertEqual(big.read_history(path), {})
            for h in ({}, {"youtube": {}}, history):
                big.save_history(h, path)
                self.assertEqual(big.read_history(path), h)
        big.read_history(ROOT / "history.js")

    def test_pictures(self):
        good = "https://i.scdn.co/big"
        self.assertEqual(big.picture([{"height": 64, "url": "https://i.scdn.co/small"}, {"height": 640, "url": good}, "odd"]), {"pic": good})
        self.assertEqual(big.picture("https://pbs.twimg.com/profile_images/1/a_normal.jpg"), {"pic": "https://pbs.twimg.com/profile_images/1/a_400x400.jpg"})
        for value in (None, "", "http://a.b/c.jpg", "javascript:alert(1)", 5, [], [{"url": good}], {}):
            self.assertEqual(big.picture(value), {})
        data, _ = run(service=Service({"twitch/": lambda r: r["data"].update(profileImageURL="https://static-cdn.jtvnw.net/a.png")}))
        self.assertTrue(all(a["pic"] == "https://static-cdn.jtvnw.net/a.png" for a in data["twitch"]["list"]))
        self.assertTrue(all("pic" not in a for a in data["x"]["list"]))  # no picture is fine too

    def test_accounts_file(self):
        self.assertEqual(list(PEOPLE), big.ORDER)
        for p, people in PEOPLE.items():
            ids = [a["id"].lower() for a in people]
            self.assertEqual(len(ids), len(set(ids)), p)
            self.assertTrue(all(a["name"].strip() for a in people))


if __name__ == "__main__":
    ok = unittest.main(exit=False, buffer=True).result.wasSuccessful()
    print("ALL OK" if ok else "NOT OK")
    sys.exit(0 if ok else 1)
