"""Tests for first.py. No internet needed. Run: python tests/test_first.py (ends with ALL OK)"""
import sys
import unittest
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import first  # noqa: E402
import update  # noqa: E402

NOW = datetime(2026, 12, 30, 5, 17, tzinfo=timezone.utc)
A, B = "UC" + "a" * 22, "UC" + "b" * 22


def quiet(seconds):
    pass


class YouTube:
    """A pretend YouTube. videos: {channel: [(ID, date)]}, newest first, two on a page."""

    def __init__(self, videos, gone=(), total=None):
        self.videos, self.gone, self.total, self.calls = videos, gone, total, []

    def __call__(self, url, headers=None):
        what, ask = urllib.parse.urlsplit(url).path.split("/")[-1], {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).items()}
        self.calls.append(what)
        if what == "playlistItems":
            mine, start = self.videos["UC" + ask["playlistId"][2:]], int(ask.get("pageToken", 0))
            reply = {"pageInfo": {"totalResults": self.total or len(mine)}, "items": [{"contentDetails": {"videoId": v, **({"videoPublishedAt": d} if d else {})}} for v, d in mine[start:start + 2]]}
            return 200, {**reply, **({"nextPageToken": str(start + 2)} if start + 2 < len(mine) else {})}
        owner = {v: (c, d) for c, l in self.videos.items() for v, d in l}
        return 200, {"items": [{"id": v, "snippet": {"title": "Video " + v, "channelId": owner[v][0], "publishedAt": owner[v][1], "thumbnails": {"medium": {"url": "https://i.ytimg.com/" + v}}}}
                               for v in ask["id"].split(",") if v not in self.gone]}


VIDEOS = {A: [("v4", "2024-01-01T00:00:00Z"), ("v3", None), ("v1", "2012-02-20T10:00:00Z"), ("v2", "2013-01-01T00:00:00Z"), ("hidden", None)], B: [("w1", "2020-05-05T00:00:00Z")]}


class Tests(unittest.TestCase):
    def test_first_video(self):
        mine, tube = {}, YouTube(VIDEOS)
        self.assertEqual(first.youtube_firsts(mine, [A, B], "k", NOW, tube, quiet), 2)
        self.assertEqual(mine[A], {"title": "Video v1", "date": "2012-02-20", "url": "https://www.youtube.com/watch?v=v1", "pic": "https://i.ytimg.com/v1", "at": "2026-12-30T05:17+00:00"})
        again = YouTube(VIDEOS)
        first.youtube_firsts(mine, [A, B], "k", NOW + timedelta(days=3), again, quiet)
        self.assertEqual(again.calls, [])
        first.youtube_firsts(mine, [A, B], "k", NOW + timedelta(days=26), again, quiet)
        self.assertEqual(again.calls, ["videos"])  # only looked if they are still there
        self.assertTrue(mine[A]["at"].startswith("2027-01-25"))

    def test_a_deleted_first_video_is_looked_up_again(self):
        mine = {}
        first.youtube_firsts(mine, [A], "k", NOW, YouTube(VIDEOS), quiet)
        less = {A: [v for v in VIDEOS[A] if v[0] != "v1"], B: []}
        tube = YouTube({**less, "x": [("v1", "2012-02-20T10:00:00Z")]}, gone=("v1",))
        first.youtube_firsts(mine, [A], "k", NOW + timedelta(days=26), tube, quiet)
        self.assertEqual(mine[A]["title"], "Video v2")

    def test_too_many_videos_means_no_answer(self):
        mine, tube = {}, YouTube(VIDEOS, total=20000)
        self.assertEqual(first.youtube_firsts(mine, [A], "k", NOW, tube, quiet), 0)
        self.assertEqual((sorted(mine[A]), tube.calls), (["at"], ["playlistItems"]))
        first.youtube_firsts(mine, [A], "k", NOW + timedelta(days=1), tube, quiet)
        self.assertEqual(len(tube.calls), 1)

    def test_not_too_many_pages(self):
        mine, pages = {}, first.PAGES
        first.PAGES = 2
        try:
            first.youtube_firsts(mine, [B, A], "k", NOW, YouTube(VIDEOS), quiet)
        finally:
            first.PAGES = pages
        self.assertEqual(list(mine), [B])  # the other one comes later

    def test_a_channel_without_uploads_does_not_stop_the_others(self):
        mine, tube = {}, YouTube(VIDEOS)
        first.youtube_firsts(mine, [A, B], "k", NOW, lambda url, headers=None: (404, None) if "UU" + A[2:] in url else tube(url), quiet)
        self.assertEqual((sorted(mine[A]), mine[B]["title"]), (["at"], "Video w1"))

    def test_songs(self):
        song = {"title": "One", "date": "2009", "kind": "Single", "wiki": "One (Ann song)"}
        found = first.songs([{"id": "a", "first": {**song, "cover": "123"}}, {"id": "b", "first": song}, {"id": "c"}, {"id": "gone", "first": song}], ["a", "b", "c"])
        self.assertEqual(found["a"], {"title": "One", "date": "2009", "kind": "Single", "link": "https://en.wikipedia.org/wiki/One_%28Ann_song%29", "pic": "https://coverartarchive.org/release-group/123/front-250"})
        self.assertEqual((sorted(found), "pic" in found["b"]), (["a", "b"], False))

    def test_start_dates(self):
        def get(url):
            rows = [("ann", "2010-12-01T00:00:00Z"), ("bob", "2011-01-01T00:00:00Z"), ("bob", "2012-01-01T00:00:00Z")]
            return 200, {"results": {"bindings": [{"id": {"value": i}, "day": {"value": d}} for i, d in rows]}}, 0
        self.assertEqual(first.since("x", ["Ann", "bob", "cat"], get, quiet), {"Ann": "2010-12-01"})

    def test_trouble_keeps_the_old_ones(self):
        old = {"youtube": {A: {"title": "T", "url": "https://www.youtube.com/watch?v=v1", "date": "2012-02-20", "at": NOW.isoformat()}}, "since": {"x": {"ann": "2010-12-01"}}}
        data = {"youtube": {"list": [{"id": A}, {"id": B}]}, "spotify": {"list": [{"id": "s"}]}, "x": {"list": [{"id": "ann"}]}}
        new = first.update(old, data, [], "k", NOW, lambda *a: (500, None), lambda u: (500, None, 0), quiet)
        self.assertEqual((list(new["youtube"]), new["spotify"], new["since"]), ([A], {}, {"x": {"ann": "2010-12-01"}}))
        self.assertNotIn("asked", new)

    def test_started(self):
        for value, day in (("2012-02-20T00:43:50Z", "2012-02-20"), (1550594547, "2019-02-19"), ("Wed Dec 01 19:13:23 +0000 2010", "2010-12-01"), ("November 25, 2022", "2022-11-25")):
            self.assertEqual(update.started(value), {"since": day})
        for value in (None, "", 0, True, "soon", {}, "2012", 99999999999999):
            self.assertEqual(update.started(value), {})


if __name__ == "__main__":
    ok = unittest.main(exit=False, buffer=True).result.wasSuccessful()
    print("ALL OK" if ok else "NOT OK")
    sys.exit(0 if ok else 1)
