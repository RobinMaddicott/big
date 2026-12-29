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
        if "googleapis" in url and "/search?" in url:
            assert headers == {"X-Goog-Api-Key": "yt-key"}
            channel = url.split("channelId=")[1].split("&")[0]
            reply = {"items": [{"id": {"videoId": f"{channel[-4:]}v{n}"}} for n in range(3)]}
        elif "googleapis" in url and "/videos?" in url:
            ids = url.split("id=")[1].split("&")[0].split("%2C")
            assert len(ids) <= 50
            # The second video has the most views. The third has even more, but belongs to another channel.
            reply = {"items": [{"id": v, "snippet": {"title": "Video " + v, "channelId": next(a["id"] for a in PEOPLE["youtube"] if a["id"].endswith(v[:4])) if v[-1] != "2" else "other",
                                                     "thumbnails": {"medium": {"url": "https://i.ytimg.com/vi/" + v + "/mqdefault.jpg"}}},
                                "statistics": {"viewCount": str(1000 * (int(v[-1]) + 1))}} for v in ids]}
        elif "googleapis" in url:
            assert headers == {"X-Goog-Api-Key": "yt-key"}
            reply = {"items": [{"id": a["id"], "snippet": {"title": a["name"]}, "statistics": {"subscriberCount": str(1000 + i), "viewCount": str(900000 + i), "hiddenSubscriberCount": False}} for i, a in enumerate(PEOPLE["youtube"]) if a["id"] in url]}
            assert len(reply["items"]) <= 50
        else:
            assert headers == {"X-API-Key": "sv-key"}
            path, value = url.split("/scrape/")[1].split("?")
            who = value.split("handle=")[-1].split("&")[0]
            if path in TOP_REPLIES:
                reply = TOP_REPLIES[path](who)
                for part, what in self.broken.items():
                    if part in url and callable(what):
                        what(reply)
                return 200, reply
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


# What the manuals say the answers look like. The second one has the most views; a third with even more is somebody else's.
TOP_REPLIES = {
    "tiktok/videos": lambda who: {"data": {"aweme_list": {str(n): {"aweme_id": "70" + str(n), "desc": "Dance  %d\n#fun" % n, "statistics": {"play_count": v}, "author": {"unique_id": w},
                                  "video": {"cover": {"url_list": {"0": "https://cdn.tiktok.example/a.heic", "1": "https://cdn.tiktok.example/a.jpeg"}}}}
                                  for n, (v, w) in enumerate([(10, who), (500, who.upper()), (900, "other")])}}},
    "twitter/user-tweets": lambda who: {"data": {"tweets": {str(n): {"rest_id": "90" + str(n), "views": {"count": str(v)}, "core": {"user_results": {"result": {"legacy": {"screen_name": w}}}},
                                        "legacy": {"full_text": "Hello world https://t.co/abc", "retweeted": shared, "entities": {"media": [{"media_url_https": "https://pbs.twimg.com/media/a.jpg"}]}}}
                                        for n, (v, w, shared) in enumerate([(10, who, False), (500, who, False), (900, "other", False), (950, who, True)])}}},
    "twitch/user/videos": lambda who: {"data": {"videos": [{"id": "80" + str(n), "title": "Stream %d" % n, "viewCount": v, "owner": {"login": w}, "previewThumbnailURL": "https://static-cdn.jtvnw.net/t.jpg"}
                                       for n, (v, w) in enumerate([(10, who), (500, who), (900, "other")])]}},
}


def run(data=None, service=None, now=NOW, everything=False, keys=KEYS, history=None, tops=None):
    service = service or Service()
    return big.update(data or {}, PEOPLE, keys, now, everything, service, lambda s: None, history, tops), service


def song(name, plays, code="4uLU6hMCjMI75M1A2tKUQC"):
    return {"track": {"name": name, "playcount": plays, "id": code, "albumOfTrack": {"coverArt": {"sources": [{"url": "https://i.scdn.co/image/" + name}]}}}}


class Tests(unittest.TestCase):
    def test_most_viewed_videos(self):
        tops = {}
        data, service = run(tops=tops)
        searches = [c for c in service.calls if "/search?" in c]
        self.assertEqual(len(searches), big.SEARCHES)
        self.assertTrue(all("order=viewCount" in c and "type=video" in c for c in searches))
        first = data["youtube"]["list"][0]["id"]
        video = first[-4:] + "v1"
        self.assertEqual(tops["youtube"][first], {"title": "Video " + video, "count": 2000, "url": "https://www.youtube.com/watch?v=" + video,
                                                  "pic": "https://i.ytimg.com/vi/" + video + "/mqdefault.jpg", "at": "2026-12-27T05:17+00:00"})
        # The next days do the rest, and after that nothing until a week has passed.
        for day in (1, 2):
            data, service = run(data, now=NOW + timedelta(days=day), tops=tops)
        self.assertEqual((len(tops["youtube"]), len([c for c in service.calls if "/search?" in c])), (100, 10))
        data, service = run(data, now=NOW + timedelta(days=3), tops=tops)
        self.assertEqual(len([c for c in service.calls if "/search?" in c]), 0)
        data, service = run(data, now=NOW + timedelta(days=7), tops=tops)
        self.assertEqual(len([c for c in service.calls if "/search?" in c]), big.SEARCHES)

    def test_most_viewed_trouble_never_hurts_the_list(self):
        for part in ("/search?", "/videos?"):
            tops = {"youtube": {}}
            data, service = run(service=Service({part: 403}), tops=tops)
            self.assertEqual((len(data["youtube"]["list"]), data["youtube"]["failed"], tops["youtube"]), (100, False, {}))
            self.assertLessEqual(len([c for c in service.calls if "/search?" in c]), 1 if part == "/search?" else big.SEARCHES)

    def test_old_tops_go(self):
        tops = {}
        data, _ = run(tops=tops)
        gone = {"title": "x", "count": 5, "url": "https://www.youtube.com/watch?v=x", "at": "2026-12-27T05:17+00:00"}
        tops["youtube"]["not-in-the-list"] = dict(gone)
        run(data, Service({"/search?": 403}), now=NOW + timedelta(days=27), tops=tops)
        self.assertEqual(len(tops["youtube"]), big.SEARCHES)
        run(data, Service({"/search?": 403}), now=NOW + timedelta(days=29), tops=tops)
        self.assertEqual(tops["youtube"], {})

    def test_most_played_song(self):
        many = {"data": {"discography": {"topTracks": [song("Small", 5), song("Big <b>", "900"), song("No number", "9.9M"), song("Bad code", 9999, "../x"), {"track": None}, 7]}}}
        self.assertEqual(big.top_song(many), {"title": "Big <b>", "count": 900, "url": "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC", "pic": "https://i.scdn.co/image/Big <b>"})
        for nothing in ({}, {"data": {"discography": {"topTracks": "none"}}}, {"data": {"discography": {"topTracks": []}}}):
            self.assertIsNone(big.top_song(nothing))
        tops = {}
        data, _ = run(service=Service({"spotify/artist": lambda reply: reply["data"].update(discography={"topTracks": [song("Hit", 12345)]})}), tops=tops)
        self.assertEqual(len(tops["spotify"]), 100)
        self.assertEqual(tops["spotify"][data["spotify"]["list"][0]["id"]]["title"], "Hit")
        self.assertTrue(all("top" not in a for a in data["spotify"]["list"]))

    def test_most_viewed_on_tiktok_x_and_twitch(self):
        tops = {}
        data, service = run(tops=tops)
        for platform, path in (("tiktok", "tiktok/videos"), ("x", "twitter/user-tweets"), ("twitch", "twitch/user/videos")):
            self.assertEqual(len([c for c in service.calls if path in c]), 100, platform)  # 1 credit per account in the list
            self.assertEqual(len(tops[platform]), 100, platform)
        who = data["tiktok"]["list"][0]["id"]
        self.assertEqual(tops["tiktok"][who], {"title": "Dance 1 #fun", "count": 500, "url": "https://www.tiktok.com/@" + who + "/video/701", "pic": "https://cdn.tiktok.example/a.jpeg", "at": "2026-12-27T05:17+00:00"})
        who = data["x"]["list"][0]["id"]
        self.assertEqual(tops["x"][who], {"title": "Hello world", "count": 500, "url": "https://x.com/" + who + "/status/901", "pic": "https://pbs.twimg.com/media/a.jpg", "at": "2026-12-27T05:17+00:00"})
        who = data["twitch"]["list"][0]["id"]
        self.assertEqual(tops["twitch"][who], {"title": "Stream 1", "count": 500, "url": "https://www.twitch.tv/videos/801", "pic": "https://static-cdn.jtvnw.net/t.jpg", "at": "2026-12-27T05:17+00:00"})
        self.assertIn("sort_by=popular", next(c for c in service.calls if "tiktok/videos" in c))
        self.assertIn("sort_by=VIEWS", next(c for c in service.calls if "twitch/user/videos" in c))
        # Not again within a week, and then once more.
        data, service = run(data, now=NOW + timedelta(days=3), tops=tops)
        self.assertEqual(len([c for c in service.calls if "tiktok/videos" in c or "user-tweets" in c or "user/videos" in c]), 0)
        data, service = run(data, now=NOW + timedelta(days=7), tops=tops)
        self.assertEqual(len([c for c in service.calls if "tiktok/videos" in c]), 100)

    def test_a_changed_answer_cannot_eat_the_credits(self):
        tops = {}
        strange = Service({"tiktok/videos": lambda reply: reply.update(data={"videos": []}), "user-tweets": 500, "twitch/user/videos": 402})
        data, service = run(service=strange, tops=tops)
        self.assertEqual(len([c for c in service.calls if "tiktok/videos" in c]), big.PROBE)
        self.assertEqual(len([c for c in service.calls if "twitch/user/videos" in c]), 1)
        self.assertLessEqual(len([c for c in service.calls if "user-tweets" in c]), big.PROBE * 2)
        self.assertEqual([len(tops.get(p, {})) for p in ("tiktok", "x", "twitch")], [0, 0, 0])
        self.assertEqual(len(data["tiktok"]["list"]), 100)
        # And it does not try again the next day.
        data, service = run(data, now=NOW + timedelta(days=1), tops=tops)
        self.assertEqual(len([c for c in service.calls if "tiktok/videos" in c or "user-tweets" in c or "user/videos" in c]), 0)
        self.assertEqual(big.shape({"data": {"list": [{"a": 1}], "secret": "words"}}), "{data: {list: [1 x {a: int}], secret: str}}")

    def test_tops_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "top.js"
            self.assertEqual(big.read_tops(path), {})
            tops = {"youtube": {"a": {"title": "</script> é", "count": 5}}}
            big.save_tops(tops, path)
            self.assertNotIn("</script>", path.read_text(encoding="utf-8"))
            self.assertEqual(big.read_tops(path), tops)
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
