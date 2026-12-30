"""Updates first.js: the first video of each YouTube channel, the first release of each Spotify artist, and since when
somebody is on X or Twitch. For the Learn more button.

YouTube: the official API gives a channel's uploads, newest first, so we read to the end once. After that we only check now
and then that the video is still there. A channel with more than about 20,000 videos does not show its oldest ones: then we say nothing.
Spotify: the first single (or EP, or album) of an artist never changes. We checked each one on Wikipedia by hand: "first" in accounts.json.
How it started: what Wikidata knows about the person or company behind our checked page: since when they are active or exist, and
since when they are on YouTube, X, Twitch and TikTok. A first video also for people whose own channel is not in our YouTube list.
X and Twitch: the start date that Wikidata has for that exact account name.
All free. What we cannot find stays out: we never guess.

Run: python first.py
"""
import json
import os
import re
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

import about
from update import Problem, ask_google, dig, fetch, picture, when

HERE = Path(__file__).resolve().parent
START = "window.BIG_FIRST = "
PAGES = 2000                     # pages of videos we read in one run. YouTube allows 10,000 questions a day, and the list needs some too
MOST_VIDEOS = 19900              # YouTube shows at most 20,000 videos of a channel
JOINED = ("youtube", "x", "twitch", "tiktok")               # here Wikidata's start dates are good. Elsewhere they are often of a new name
MOMENTS = {"active": "P2031", "founded": "P571"}
AGAIN = timedelta(days=25)       # YouTube's rules: do not keep things longer than 30 days without looking again
KEEP = timedelta(days=29)
WEEK = timedelta(days=6, hours=12)


def oldest_upload(channel, key, room, get, wait):
    """Returns (video ID or None, pages used). None when YouTube does not show everything."""
    oldest, token, used = None, None, 0
    while True:
        if used >= room:
            raise Problem("enough pages for today")
        query = {"part": "contentDetails", "playlistId": "UU" + channel[2:], "maxResults": 50, **({"pageToken": token} if token else {})}
        reply = ask_google("playlistItems", query, key, get, wait)
        used += 1
        if (dig(reply, "pageInfo.totalResults") or 0) > MOST_VIDEOS:
            return None, used
        for item in reply.get("items", []):
            made, video = dig(item, "contentDetails.videoPublishedAt"), dig(item, "contentDetails.videoId")
            if when(made) and isinstance(video, str) and (not oldest or when(made) < when(oldest[0])):
                oldest = (made, video)
        token = reply.get("nextPageToken")
        if not token:
            return oldest[1] if oldest else None, used


def video_facts(ids, key, get, wait):
    facts = {}
    for start in range(0, len(ids), 50):
        reply = ask_google("videos", {"part": "snippet", "id": ",".join(ids[start:start + 50]), "maxResults": 50}, key, get, wait)
        facts.update({i.get("id"): i.get("snippet") or {} for i in reply.get("items", []) if isinstance(i, dict)})
    return facts


def youtube_firsts(mine, channels, key, now, get=fetch, wait=time.sleep):
    def write(channel, video, snippet):
        title, made = snippet.get("title"), when(snippet.get("publishedAt"))
        if not (isinstance(title, str) and title.strip() and made and snippet.get("channelId") == channel):
            return False
        mine[channel] = {"title": title.strip()[:120], "date": made.date().isoformat(), "url": "https://www.youtube.com/watch?v=" + urllib.parse.quote(video, safe=""),
                         **picture(dig(snippet, "thumbnails.medium.url")), "at": now.isoformat(timespec="minutes")}
        return True

    # What we know already: is it still there?
    old = {c: mine[c]["url"].split("v=")[1] for c in channels if "url" in mine.get(c, {}) and now - when(mine[c]["at"]) >= AGAIN}
    facts = video_facts(list(old.values()), key, get, wait)
    for channel, video in old.items():
        if not write(channel, video, facts.get(video, {})):
            del mine[channel]
    room, found = PAGES, {}
    try:
        for channel in channels:
            if channel in mine and ("url" in mine[channel] or now - when(mine[channel]["at"]) < AGAIN):
                continue
            try:
                video, used = oldest_upload(channel, key, room, get, wait)
            except Problem as problem:
                if not str(problem).endswith(" 404"):
                    raise
                video, used = None, 1  # this channel does not show its uploads. The others still get their turn
            room -= used
            if video:
                found[channel] = video
            else:
                mine[channel] = {"at": now.isoformat(timespec="minutes")}  # looked, but YouTube does not show it
    except Problem as problem:  # the rest comes with the next run
        print(f"first videos: stopped for now ({problem})")
    facts = video_facts(list(found.values()), key, get, wait)
    return sum(write(channel, video, facts.get(video, {})) for channel, video in found.items())


def songs(accounts, people):
    """The first songs that we checked ourselves, for the artists on the list. The cover comes from the Cover Art Archive."""
    found = {}
    for account in accounts:
        song = account.get("first")
        if song and account["id"] in people:
            found[account["id"]] = {"title": song["title"], "date": song["date"], "kind": song["kind"], "link": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(song["wiki"].replace(" ", "_")),
                                    **({"pic": f"https://coverartarchive.org/release-group/{song['cover']}/front-250"} if song.get("cover") else {})}
    return found


def since(platform, ids, get=about.fetch, wait=time.sleep):
    """{account: the day it started}, only when Wikidata has one exact day for it."""
    names = " ".join(sorted({json.dumps(w) for i in ids for w in (i, i.lower())}))
    code = about.PROPERTY[platform]
    query = f"""SELECT ?id ?day WHERE {{ VALUES ?id {{ {names} }} ?item p:{code} ?s . ?s ps:{code} ?id ; pqv:P580 [ wikibase:timeValue ?day ; wikibase:timePrecision 11 ] .
      FILTER NOT EXISTS {{ ?s wikibase:rank wikibase:DeprecatedRank }} FILTER NOT EXISTS {{ ?s pq:P582 ?end }} }}"""
    days = {}
    for row in about.ask(about.WIKIDATA + urllib.parse.urlencode({"query": query, "format": "json"}), get, wait)["results"]["bindings"]:
        days.setdefault(row["id"]["value"].lower(), set()).add(row["day"]["value"][:10])
    return {i: next(iter(days[i.lower()])) for i in ids if len(days.get(i.lower(), ())) == 1}


def began(pages, lists, get=about.fetch, wait=time.sleep):
    """{Wikipedia title: {"active": "2007", "founded": "1975-04-04", "x": "2009-06-02", ...}}. Two different answers means no answer."""
    titles = {}
    for title, page in pages.get("pages", {}).items():
        if "item" in page:
            titles.setdefault(page["item"], []).append(title)
    ours = {(p, i.lower()) for p in lists for i in lists[p]}
    items, accounts, moments = sorted(titles), {}, {}
    pairs = " ".join(f'(p:{about.PROPERTY[p]} ps:{about.PROPERTY[p]} "{p}")' for p in JOINED)
    ways = " ".join(f'(p:{code} psv:{code} "{word}")' for word, code in MOMENTS.items())
    for start in range(0, len(items), 100):
        ids = " ".join("wd:" + i for i in items[start:start + 100])
        ask = [f"""SELECT ?item ?word ?id ?day WHERE {{ VALUES ?item {{ {ids} }} VALUES (?claim ?value ?word) {{ {pairs} }} ?item ?claim ?s .
          ?s ?value ?id ; pqv:P580 [ wikibase:timeValue ?day ; wikibase:timePrecision 11 ] .
          FILTER NOT EXISTS {{ ?s wikibase:rank wikibase:DeprecatedRank }} FILTER NOT EXISTS {{ ?s pq:P582 ?end }} }}""",
               f"""SELECT ?item ?word ?day ?exact WHERE {{ VALUES ?item {{ {ids} }} VALUES (?claim ?value ?word) {{ {ways} }} ?item ?claim ?s .
          ?s ?value [ wikibase:timeValue ?day ; wikibase:timePrecision ?exact ] . FILTER NOT EXISTS {{ ?s wikibase:rank wikibase:DeprecatedRank }} }}"""]
        for query in ask:
            for row in about.ask(about.WIKIDATA + urllib.parse.urlencode({"query": query, "format": "json"}), get, wait)["results"]["bindings"]:
                item, word, day = row["item"]["value"].rsplit("/", 1)[-1], row["word"]["value"], row["day"]["value"][:10]
                if not re.fullmatch(r"[12]\d{3}-\d\d-\d\d", day):
                    continue
                if "id" in row:
                    accounts.setdefault((item, word), {})[row["id"]["value"].lower()] = day
                elif int(row["exact"]["value"]) >= 9:  # a year, a month or a day. "Some time in the 1990s" does not count
                    moments.setdefault((item, word), set()).add(day[:{9: 4, 10: 7}.get(int(row["exact"]["value"]), 10)])
    found = {}
    for (item, word), days in accounts.items():
        mine = [d for i, d in days.items() if (word, i) in ours]  # an account on our own list wins
        if mine or len(days) <= about.ALSO_MOST:
            found.setdefault(item, {})[word] = min(mine or days.values())
    for (item, word), days in moments.items():
        if len(days) == 1:
            found.setdefault(item, {})[word] = next(iter(days))
    return {title: found[item] for item in found for title in titles[item]}


def other_channels(pages, listed):
    """The YouTube channel of people who are not on our YouTube list, when Wikidata knows exactly one."""
    known = {t for t in dig(pages, "accounts.youtube").values() if t} if dig(pages, "accounts.youtube") else set()
    found = []
    for title, page in sorted(pages.get("pages", {}).items()):
        ids = dig(page, "also.youtube") or []
        if title not in known and len(ids) == 1 and re.fullmatch(r"UC[\w-]{22}", ids[0]) and ids[0] not in listed + found:
            found.append(ids[0])
    return found


def update(first, data, accounts, key, now, get=fetch, calm=about.fetch, wait=time.sleep, pages=None):
    """Every part on its own: when one fails, the others and the old answers stay."""
    lists = {p: [a["id"] for a in dig(data, p + ".list") or []] for p in about.ORDER}
    videos, days = (first.setdefault(k, {}) for k in ("youtube", "since"))
    first["spotify"] = songs(accounts, lists["spotify"])
    pages = pages or {}
    channels = lists["youtube"] + other_channels(pages, lists["youtube"])  # our own list goes first
    parts = {}
    if key:
        parts["first videos"] = lambda: youtube_firsts(videos, channels, key, now, get, wait)
    asked = when(first.get("asked"))
    if not asked or now - asked >= WEEK or "people" not in first:
        def ask_days():
            new = {p: since(p, lists[p], calm, wait) for p in ("x", "twitch") if lists[p]}
            days.update({p: d for p, d in new.items() if d})
            people = began(pages, lists, calm, wait)
            if people or "people" not in first:
                first["people"] = people
            first["asked"] = now.isoformat(timespec="minutes")
            return sum(map(len, new.values())) + len(people)
        parts["start dates"] = ask_days
    for name, part in parts.items():
        try:
            print(f"{name}: {part()} new")
        except Exception as problem:
            print(f"::warning::{name}: stopped, the old ones stay. Reason: {problem if isinstance(problem, Problem) else type(problem).__name__}")
    first["youtube"] = {i: v for i, v in videos.items() if i in channels and now - when(v["at"]) < KEEP}
    return first


def main():
    path = HERE / "first.js"
    first = json.loads(path.read_text(encoding="utf-8").removeprefix(START).rstrip().rstrip(";")) if path.exists() else {}
    data = json.loads((HERE / "data.json").read_text(encoding="utf-8"))
    accounts = json.loads((HERE / "accounts.json").read_text(encoding="utf-8"))["spotify"]
    first = update(first, data, accounts, os.environ.get("YOUTUBE_API_KEY", "").strip(), datetime.now(timezone.utc), pages=about.load(HERE / "about.js"))
    path.write_text(START + json.dumps(first, ensure_ascii=False, indent=1).replace("<", "\\u003c") + ";\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
